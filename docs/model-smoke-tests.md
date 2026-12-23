# Local model smoke tests

The optional OCR and speech adapters can be checked on a trusted local machine
before configuring a hosted deployment. These commands perform real inference
when the corresponding packages, runtime dependencies, and model weights are
available.

## Before testing

- Use a non-sensitive sample image or recording that you have permission to use.
- Do not use another student's personal lesson, name, voice, or identifying details.
- The first run may download model weights and require significant disk space,
  memory, CPU time, and internet access.
- OCR requires a compatible PaddlePaddle installation as described in
  [PaddlePaddle's official installation guide](https://www.paddlepaddle.org.cn/en/install/quick).
- Speech requires the optional faster-whisper package and FFmpeg.

Install the relevant optional dependencies from the repository root:

```bash
pip install -r backend/requirements-ocr.txt
```

Install a PaddlePaddle wheel compatible with your operating system, Python
version, and CPU/GPU using the official installation guide. For speech:

```bash
pip install -r backend/requirements-speech.txt
```

## Run one test

From the repository root:

```bash
python -m backend.scripts.smoke_test_models ocr --language ar --file ./sample.png
python -m backend.scripts.smoke_test_models speech --language fr --file ./sample.wav
```

Supported language codes are `ar`, `fr`, and `en`. Run each language with
a separate representative sample. OCR accepts PNG, JPEG, WebP, BMP, and TIFF
files up to 5 MB. Speech accepts WAV, MP3, M4A, OGG, WebM, and MP4 files up
to 20 MB. The local smoke-test CLI enforces these same file-size limits and
rejects unsupported extensions before loading a model.

The command prints status, timing, OCR line count/confidence or detected speech
language, and model metadata. Its output uses a strict field allowlist and it
intentionally omits recognized lesson text, transcripts, raw model exceptions,
and local file paths.

## Interpret the result

- `ok`: the selected engine completed one local inference. This is not an
  accuracy certification.
- `no_text_detected` / `no_speech_detected`: the engine ran but returned no
  content; check sample quality and language selection.
- `dependency_missing`: install the optional engine and compatible runtime.
- `failed`: inspect the error type/message and verify model downloads and
  system dependencies.

A smoke test is only an operational check. For accuracy, create a separate
consented, anonymized, human-verified evaluation set and follow
[model-evaluation-protocol.md](model-evaluation-protocol.md). Do not use a
smoke-test result as evidence that the model is accurate for all Arabic,
French, or English student materials.
