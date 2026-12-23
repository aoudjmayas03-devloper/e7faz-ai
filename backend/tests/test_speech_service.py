"""Unit tests for temporary audio transcription lifecycle."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.app.services import speech


def test_transcribe_audio_deletes_temporary_file_after_success(monkeypatch):
    observed = {}

    class FakeModel:
        def transcribe(self, path, **kwargs):
            observed["path"] = Path(path)
            observed["exists_during_inference"] = Path(path).is_file()
            observed["kwargs"] = kwargs
            segments = [
                SimpleNamespace(text="  Bonjour "),
                SimpleNamespace(text=" le monde  "),
                SimpleNamespace(text="   "),
            ]
            info = SimpleNamespace(language="fr", language_probability=0.93, duration=2.345)
            return iter(segments), info

    monkeypatch.setattr(speech, "_load_model", lambda: FakeModel())
    monkeypatch.setenv("E7FAZ_WHISPER_MODEL", "tiny")

    result = speech.transcribe_audio(b"test audio bytes", "fr", ".webm")

    assert observed["exists_during_inference"] is True
    assert observed["kwargs"]["language"] is None  # Whisper auto-detects the spoken language.
    assert observed["kwargs"]["vad_filter"] is True
    assert result == {
        "text": "Bonjour le monde",
        "language": "fr",
        "detected_language": "fr",
        "detected_language_probability": 0.93,
        "duration_seconds": 2.35,
        "model": "tiny",
    }
    assert not observed["path"].exists()


def test_transcribe_audio_deletes_temporary_file_after_inference_failure(monkeypatch):
    observed = {}

    class FailingModel:
        def transcribe(self, path, **kwargs):
            observed["path"] = Path(path)
            assert observed["path"].is_file()
            raise ValueError("decoder details must not be exposed")

    monkeypatch.setattr(speech, "_load_model", lambda: FailingModel())

    with pytest.raises(ValueError, match="decoder details"):
        speech.transcribe_audio(b"test audio bytes", "en", ".wav")

    assert not observed["path"].exists()


def test_transcribe_audio_deletes_temporary_file_when_model_loading_fails(monkeypatch):
    observed = {}
    original = speech.tempfile.NamedTemporaryFile

    def tracked_tempfile(*args, **kwargs):
        temp = original(*args, **kwargs)
        observed["path"] = Path(temp.name)
        return temp

    def fail_loading():
        raise RuntimeError("model unavailable")

    monkeypatch.setattr(speech.tempfile, "NamedTemporaryFile", tracked_tempfile)
    monkeypatch.setattr(speech, "_load_model", fail_loading)

    with pytest.raises(RuntimeError, match="model unavailable"):
        speech.transcribe_audio(b"test audio bytes", "ar", ".ogg")

    assert observed["path"].exists() is False


def test_transcribe_audio_rejects_unsupported_language_before_creating_file(monkeypatch):
    def unexpected_tempfile(*args, **kwargs):
        raise AssertionError("Temporary audio file must not be created")

    monkeypatch.setattr(speech.tempfile, "NamedTemporaryFile", unexpected_tempfile)

    with pytest.raises(ValueError, match="Unsupported language"):
        speech.transcribe_audio(b"test audio bytes", "es", ".webm")


def test_transcribe_audio_returns_empty_text_when_no_speech_is_detected(monkeypatch):
    class SilentModel:
        def transcribe(self, path, **kwargs):
            return iter([]), SimpleNamespace(language="ar", duration=1.25)

    monkeypatch.setattr(speech, "_load_model", lambda: SilentModel())

    result = speech.transcribe_audio(b"silent audio", "ar", ".webm")

    assert result["text"] == ""
    assert result["language"] == "ar"
    assert result["detected_language"] == "ar"
    assert result["duration_seconds"] == 1.25


def test_transcribe_audio_ignores_whitespace_only_segments(monkeypatch):
    class WhitespaceModel:
        def transcribe(self, path, **kwargs):
            segments = [
                SimpleNamespace(text="   "),
                SimpleNamespace(text="\n\t"),
                SimpleNamespace(text=" كلمة "),
            ]
            return iter(segments), SimpleNamespace(language="ar", duration=3.0)

    monkeypatch.setattr(speech, "_load_model", lambda: WhitespaceModel())

    result = speech.transcribe_audio(b"audio with one word", "ar", ".ogg")

    assert result["text"] == "كلمة"


@pytest.mark.parametrize("duration", [float("nan"), float("inf"), -1, None, "invalid"])
def test_transcribe_audio_sanitizes_invalid_duration_metadata(monkeypatch, duration):
    class MetadataModel:
        def transcribe(self, path, **kwargs):
            return iter([SimpleNamespace(text="Recognized")]), SimpleNamespace(
                language="xx", duration=duration
            )

    monkeypatch.setattr(speech, "_load_model", lambda: MetadataModel())

    result = speech.transcribe_audio(b"audio bytes", "en", ".webm")

    assert result["text"] == "Recognized"
    assert result["detected_language"] is None
    assert result["detected_language_probability"] is None
    assert result["duration_seconds"] is None


@pytest.mark.parametrize(
    "probability",
    [float("nan"), float("inf"), -0.01, 1.01, None, "invalid", True],
)
def test_transcribe_audio_sanitizes_invalid_language_probability(monkeypatch, probability):
    class ProbabilityModel:
        def transcribe(self, path, **kwargs):
            return iter([SimpleNamespace(text="Recognized")]), SimpleNamespace(
                language="en", language_probability=probability, duration=1.0
            )

    monkeypatch.setattr(speech, "_load_model", lambda: ProbabilityModel())

    result = speech.transcribe_audio(b"audio bytes", "en", ".webm")

    assert result["text"] == "Recognized"
    assert result["detected_language"] == "en"
    assert result["detected_language_probability"] is None


def test_transcribe_audio_omits_probability_when_detected_language_is_unsupported(monkeypatch):
    class UnsupportedLanguageModel:
        def transcribe(self, path, **kwargs):
            return iter([SimpleNamespace(text="Recognized")]), SimpleNamespace(
                language="es", language_probability=0.99, duration=1.0
            )

    monkeypatch.setattr(speech, "_load_model", lambda: UnsupportedLanguageModel())

    result = speech.transcribe_audio(b"audio bytes", "en", ".webm")

    assert result["detected_language"] is None
    assert result["detected_language_probability"] is None


def test_transcribe_audio_ignores_malformed_segment_text(monkeypatch):
    class MalformedSegmentsModel:
        def transcribe(self, path, **kwargs):
            segments = [
                SimpleNamespace(text=None),
                SimpleNamespace(),
                SimpleNamespace(text=123),
                SimpleNamespace(text="  Valid words  "),
            ]
            return iter(segments), SimpleNamespace(language="en", duration=2.0)

    monkeypatch.setattr(speech, "_load_model", lambda: MalformedSegmentsModel())

    result = speech.transcribe_audio(b"audio bytes", "en", ".webm")

    assert result["text"] == "Valid words"

def test_transcribe_audio_deletes_temporary_file_when_segment_iteration_fails(monkeypatch):
    observed = {}

    class IterationFailureModel:
        def transcribe(self, path, **kwargs):
            observed["path"] = Path(path)
            assert observed["path"].is_file()

            def broken_segments():
                yield SimpleNamespace(text="Partial")
                raise RuntimeError("simulated decoder iteration failure")

            return broken_segments(), SimpleNamespace(
                language="en", language_probability=0.9, duration=1.0
            )

    monkeypatch.setattr(speech, "_load_model", lambda: IterationFailureModel())

    with pytest.raises(RuntimeError, match="decoder iteration failure"):
        speech.transcribe_audio(b"test audio bytes", "en", ".webm")

    assert observed["path"].exists() is False

def test_transcribe_audio_reports_temporary_file_cleanup_failure(monkeypatch):
    original_unlink = Path.unlink
    observed = {}

    class FakeModel:
        def transcribe(self, path, **kwargs):
            observed["path"] = Path(path)
            return iter([SimpleNamespace(text="Recognized")]), SimpleNamespace(
                language="en", duration=1.0
            )

    def fail_unlink(self, *args, **kwargs):
        if str(self) == str(observed.get("path")):
            raise OSError("simulated cleanup failure")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(speech, "_load_model", lambda: FakeModel())
    monkeypatch.setattr(Path, "unlink", fail_unlink)

    with pytest.raises(RuntimeError, match="Temporary audio file could not be removed"):
        speech.transcribe_audio(b"audio bytes", "en", ".webm")

    # Remove the deliberately retained test file after restoring the real unlink.
    monkeypatch.undo()
    original_unlink(observed["path"])


def test_transcribe_audio_preserves_inference_error_if_cleanup_also_fails(monkeypatch):
    original_unlink = Path.unlink
    observed = {}

    class FailingModel:
        def transcribe(self, path, **kwargs):
            observed["path"] = Path(path)
            raise ValueError("original inference failure")

    def fail_unlink(self, *args, **kwargs):
        if str(self) == str(observed.get("path")):
            raise OSError("simulated cleanup failure")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(speech, "_load_model", lambda: FailingModel())
    monkeypatch.setattr(Path, "unlink", fail_unlink)

    with pytest.raises(ValueError, match="original inference failure") as error:
        speech.transcribe_audio(b"audio bytes", "en", ".webm")

    assert any("could not remove a temporary audio file" in note for note in getattr(error.value, "__notes__", []))
    monkeypatch.undo()
    original_unlink(observed["path"])



def test_load_model_normalizes_runtime_initialization_errors(monkeypatch):
    import sys
    from types import SimpleNamespace

    def fail_initialization(*_args, **_kwargs):
        raise OSError("private model cache path")

    monkeypatch.setitem(
        sys.modules,
        "faster_whisper",
        SimpleNamespace(WhisperModel=fail_initialization),
    )
    speech._load_model.cache_clear()
    try:
        with pytest.raises(RuntimeError, match="Speech model could not be initialized") as error:
            speech._load_model()
        assert "private model cache path" not in str(error.value)
    finally:
        speech._load_model.cache_clear()
