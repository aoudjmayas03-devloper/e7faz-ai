# Local model smoke tests

The optional OCR, speech, and semantic adapters can be checked on a trusted
local machine before configuring a hosted deployment. These commands perform
real inference when the corresponding packages, runtime dependencies, and
model weights are available.

## Before testing

- Use non-sensitive sample material that you have permission to use.
- Do not use another student's personal lesson, name, voice, or identifying details.
- The first run may download model weights and require significant disk space,
  memory, CPU time, and internet access.
- OCR requires a compatible PaddlePaddle installation as described in
  [PaddlePaddle's official installation guide](https://www.paddlepaddle.org.cn/en/install/quick).
- Speech requires the optional faster-whisper package. Audio decoding uses PyAV, which bundles the FFmpeg libraries; a separate system FFmpeg executable is not required.
- Semantic review requires Sentence Transformers; its first run downloads the
  multilingual embedding model configured by E7FAZ.

Install the relevant optional dependencies from the repository root:

```bash
pip install -r backend/requirements-ocr.txt
```

Install a PaddlePaddle wheel compatible with your operating system, Python
version, and CPU/GPU using the official installation guide. For speech:

```bash
pip install -r backend/requirements-speech.txt
```

For semantic review:

```bash
pip install -r backend/requirements-semantic.txt
```

## Run one test

From the repository root:

```bash
python -m backend.scripts.smoke_test_models ocr --language ar --file ./sample.png
python -m backend.scripts.smoke_test_models speech --language fr --file ./sample.wav
python -m backend.scripts.smoke_test_models semantic --language en
```

Supported language codes are `ar`, `fr`, and `en`. Run OCR and speech
with a separate representative sample for each language. The local OCR smoke-test
CLI accepts PNG, JPEG, WebP, BMP, and TIFF files up to 5 MB; the web API is
intentionally narrower and accepts only JPEG, PNG, and WebP. Speech smoke tests
accept WAV, MP3, M4A, OGG, WebM, and MP4 files up to 20 MB. The CLI enforces
these file-size limits and rejects unsupported extensions before loading a model.

The semantic smoke test uses a short built-in sentence pair in the selected
language; it does not require a file and does not print either sentence. It
checks that the configured embedding model can load and produce an advisory
similarity result.

The command prints status, timing, OCR line count/confidence, detected speech
language, or semantic similarity and review flags. Its output uses a strict
field allowlist and intentionally omits recognized lesson text, transcripts,
semantic test sentences, raw model exceptions, and local file paths.

## Interpret the result

- `ok`: the selected engine completed one local inference. This is not an
  accuracy certification.
- `no_text_detected` / `no_speech_detected`: the engine ran but returned no
  content; check sample quality and language selection.
- `dependency_missing`: install the optional engine and compatible runtime.
- `failed`: inspect the error type/message and verify model downloads and
  system dependencies.

The semantic similarity value is advisory only. The smoke test must continue to
report `requires_manual_review: true` and `is_correct: null`; it does not
establish that a paraphrase is factually correct.

A smoke test is only an operational check. For accuracy, create a separate
consented, anonymized, human-verified evaluation set and follow
[model-evaluation-protocol.md](model-evaluation-protocol.md). Do not use a
smoke-test result as evidence that a model is accurate for all Arabic, French,
or English student materials.
