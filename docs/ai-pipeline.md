# E7FAZ AI pipeline

## What the AI does

E7FAZ is an AI-assisted lesson-recall workflow, not a general-purpose chatbot. It combines optional pretrained models with a transparent comparison engine.

```text
Printed lesson photo
  -> image validation
  -> OCR adapter (PaddleOCR, optional)
  -> learner reviews and corrects reference text
  -> browser microphone recording
  -> speech-to-text adapter (faster-whisper, optional)
  -> learner reviews and corrects transcript
  -> literal token alignment (built-in)
  -> optional multilingual semantic similarity (Sentence Transformers)
  -> explainable review feedback; learner checks the source lesson
```

## Components and responsibilities

| Component | Technology | Responsibility | Current status |
|---|---|---|---|
| Web interface | React, TypeScript, Vite | Upload, language selection, recording, editing, feedback | Implemented; CI build tested |
| Printed text recognition | PaddleOCR + compatible PaddlePaddle runtime | Extract printed text from one image | Adapter implemented; optional dependencies and real inference not validated |
| Speech recognition | faster-whisper + FFmpeg support | Convert temporary audio into text | Adapter implemented; optional dependencies and real inference not validated |
| Literal comparison | Python token normalization and sequence alignment | Find exact matches, omissions, substitutions, additions | Implemented and covered by unit/API tests |
| Critical fact checks | Rules + limited multilingual school-science lexicon | Highlight selected negations, numbers, dates, units and known science terms | Implemented; vocabulary is incomplete |
| Semantic similarity | Sentence Transformers, `paraphrase-multilingual-MiniLM-L12-v2` | Suggest whether wording may be a paraphrase or needs review | Optional adapter implemented; model not installed or benchmarked |

## How a practice session works

1. The browser sends one JPEG, PNG, or WEBP image to `POST /api/v1/ocr/extract`.
2. The API validates the upload. If the optional OCR runtime is installed, it extracts text. The learner must review and correct that text; OCR confidence is only a technical estimate.
3. The browser records audio and sends it to `POST /api/v1/speech/transcribe`. The API temporarily processes the audio and removes its temporary file.
4. The learner can edit the recognized transcript before evaluation. The speech adapter
also returns the model's language-detection probability when it is valid; the UI
shows a language-mismatch warning only when that probability is at least 0.60.
This threshold is a cautious interface rule, not a calibrated accuracy guarantee.
Missing or invalid probability metadata suppresses the mismatch warning while
the transcript remains available for manual review.
5. `POST /api/v1/practice/evaluate` performs normalized token alignment and returns matches, omissions, substitutions, additions, and a preliminary literal match percentage.
6. `POST /api/v1/practice/semantic-check` may compare multilingual sentence embeddings and selected critical markers. Its recommendation is advisory only.

## What the AI does not claim

- The literal percentage is not a school grade and does not prove comprehension.
- A semantic similarity percentage does not prove that a paraphrase preserves every fact.
- The critical-marker dictionary is limited; it cannot detect every scientific concept, named entity, or factual error.
- A detected package is not proof that model weights are installed, inference works, or accuracy is acceptable.
- CI tests use mocked OCR, speech, and semantic model boundaries where appropriate. Passing CI does not validate real-world model accuracy.
- Human review against the original lesson remains necessary.

## Why use a hybrid design?

Training OCR and multilingual speech models from zero would require large, diverse datasets, substantial computing resources, and extensive evaluation. The MVP therefore uses established pretrained model adapters where available, while E7FAZ owns the learning workflow, comparison rules, critical-marker safeguards, feedback, and evaluation protocol. Later, a curated and anonymized dataset can be used to evaluate model choices and improve the E7FAZ-specific components.

## Model setup

Install optional components only in the backend environment and follow the platform-specific installation requirements:

- OCR: `backend/requirements-ocr.txt` and the compatible PaddlePaddle runtime.
- Speech: `backend/requirements-speech.txt`, faster-whisper, and FFmpeg where required.
- Semantic review: `backend/requirements-semantic.txt`.

After installation, run the safe local smoke tests described in [model-smoke-tests.md](model-smoke-tests.md), then evaluate human-verified samples using [model-evaluation-protocol.md](model-evaluation-protocol.md). Do not expose public model endpoints until provider-level rate limits, request/concurrency limits, and usage alerts are configured.


OCR confidence handling: only finite confidence values in the inclusive range
0.0–1.0 are included in the displayed mean. Invalid, non-finite, or out-of-range
engine values are ignored; recognized text is retained for learner review.
The resulting confidence remains an engine signal, not a guarantee that the
recognized lesson text is correct.

The semantic review marker vocabulary includes French `non` and `ni`,
English `nor`, and Arabic `ما` as conservative review signals. Arabic
`ما` is context-dependent; its presence is not proof of negation. These
markers only prompt manual review and do not determine semantic correctness.
