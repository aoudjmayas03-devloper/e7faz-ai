# Model environment check

Before installing optional AI runtimes or downloading model weights, inspect
whether the current Python environment has the required packages. From the repository root, run:

```bash
python -m backend.scripts.check_model_environment
```

The report checks Python version, package discoverability and distribution
versions for PaddlePaddle, PaddleOCR, faster-whisper, and Sentence Transformers.
Missing optional packages are reported separately by engine. The speech
check does not require a system-level FFmpeg executable: faster-whisper uses
PyAV, which bundles the FFmpeg libraries it needs.

For automation that should fail when any optional engine prerequisites are
missing, use:

```bash
python -m backend.scripts.check_model_environment --strict
```

The ordinary diagnostic command exits successfully even when optional engines
are absent, because that is a valid state for the base application. Strict
mode exits with status 1 when at least one engine's prerequisites are missing.

**Important:** this check does not download or inspect model weights, initialize
an engine, test GPU support, or perform inference. A detected package is not
proof that the model works. After installing an engine, run the matching
[local model smoke test](model-smoke-tests.md). The OCR, speech, and semantic
smoke tests are operational checks, not accuracy certification.
