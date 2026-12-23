# E7FAZ — Technical Architecture

## Product principles

- Modular OCR, speech, literal comparison, and semantic review components.
- The learner can correct OCR and speech-to-text output before relying on it.
- Explanations are preferred over opaque grades.
- Guest-first operation; no account or long-term history in the current MVP.
- Semantic similarity is advisory only and never decides correctness.
- Support Arabic, French, and English, while measuring quality separately per language.

## Current request flow

```text
Browser (React + TypeScript + Vite)
  ├── Select one printed lesson image
  │      └── POST /api/v1/ocr/extract
  │              └── Validate MIME, image signature, dimensions, and 5 MB limit
  │                      └── Optional PaddleOCR adapter
  ├── Review/edit extracted reference text
  ├── Record recitation with browser MediaRecorder
  │      └── POST /api/v1/speech/transcribe
  │              └── Validate format and 20 MB limit
  │                      └── Optional faster-whisper adapter
  ├── Review/edit recognized transcript
  │      └── POST /api/v1/practice/evaluate
  │              └── Explainable literal token alignment
  └── POST /api/v1/practice/semantic-check
         └── Optional multilingual embedding similarity
             + explicit critical-marker comparison
             └── Human review always required
```

## Frontend

React 19, TypeScript, and Vite. The interface currently provides:
- Arabic (RTL), French, and English labels.
- One JPEG, PNG, or WEBP image per extraction request.
- Client-side image type and 5 MB size checks.
- Editable OCR reference text.
- Browser microphone recording with a 20 MB upload cap.
- Editable speech transcript and re-evaluation.
- Literal comparison breakdown and advisory semantic review.
- Stale-result clearing when the image or language changes.
- Explicit production API URL configuration via `VITE_API_URL`.

The frontend does not persist lesson images or audio in browser storage. A production build must set `VITE_API_URL`; local development uses the localhost API default.

## Backend API

FastAPI application: `backend.app.main:app`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | API process liveness only |
| POST | `/api/v1/ocr/extract` | Printed image OCR; JPEG/PNG/WEBP, max 5 MB |
| POST | `/api/v1/speech/transcribe` | Temporary audio transcription; max 20 MB |
| POST | `/api/v1/practice/evaluate` | Literal token comparison |
| POST | `/api/v1/practice/semantic-check` | Optional advisory semantic review |

CORS origins are configured with `E7FAZ_CORS_ORIGINS` as a comma-separated list of exact origins. Localhost origins are the development default; production must set its actual frontend origin.

## AI service adapters

### OCR

PaddleOCR is optional because PaddlePaddle installation differs by platform and hardware. Install a compatible PaddlePaddle runtime using the official installation selector, then install `backend/requirements-ocr.txt`. The adapter lazily initializes language-specific engines for Arabic (`ar`), French (`fr`), and English (`en`). It returns recognized lines and average confidence where available.

No real-world accuracy claim is made yet. The OCR model must be evaluated against human-verified printed samples per language.

### Speech-to-text

The optional faster-whisper adapter uses CPU/int8 by default and caches its model within the process. Install `backend/requirements-speech.txt`; the first model load downloads weights and needs adequate disk, RAM, CPU, and network access. FFmpeg may also be required by the host environment.

Audio is written to a temporary file for decoding and removed in a `finally` block. The application does not retain recordings as user history.

### Literal evaluation

The evaluator normalizes Unicode, removes Arabic vowel marks, tokenizes text, aligns words, and reports matched tokens, omissions, substitutions, insertions, and conservative spelling-review candidates.

The percentage is an exact normalized-token match rate. It is not a grade, proof of comprehension, or factual correctness score. Valid paraphrases may be flagged for manual review.

### Semantic review

The optional Sentence Transformers model is configured as `paraphrase-multilingual-MiniLM-L12-v2`. The adapter also checks selected negation, number, date, and unit markers, plus a deliberately limited multilingual school-science lexicon. Current examples include cell structures (membrane, cell wall, vacuole, ribosome, nucleus, cytoplasm), plant processes (photosynthesis, cellular respiration, fermentation), respiration/fermentation types, and selected related terms (chlorophyll, glucose, oxygen, carbon dioxide, diffusion, osmosis, bacteria, and yeast).

Every semantic result has `is_correct: null` and requires manual review. The marker vocabulary is incomplete and cannot verify all names, facts, or context-dependent meanings. Install `backend/requirements-semantic.txt` separately.

## Privacy and security baseline

- Validate file type, decoded image format, size, and dimensions.
- Process images in memory; do not log lesson contents.
- Limit audio uploads and delete temporary audio after processing.
- Do not log transcripts, recordings, or credentials.
- API responses send no-store cache directives and basic content/referrer security headers.
- Use HTTPS in production.
- Restrict CORS to exact frontend origin(s).
- Keep secrets out of frontend `VITE_*` variables and source control.
- Add rate limits, request timeouts, and production monitoring before public launch.
- Account/session expiry and persistent history are not implemented.

## Known gaps before public release

1. Real OCR and speech models have not yet been benchmarked on a human-verified multilingual holdout set.
2. Semantic model quality and the small science vocabulary need broader validation.
3. Multi-image lesson ingestion is not yet implemented; the current UI processes one image per request.
4. Production deployment and actual hosted URLs have not yet been verified.
5. Hosting capacity, rate limiting, timeout behavior, and model memory usage need testing.
6. Accessibility, mobile browser compatibility, and privacy controls need manual release checks.

See [docs/model-evaluation-protocol.md](docs/model-evaluation-protocol.md), [docs/deployment.md](docs/deployment.md), and [docs/release-checklist.md](docs/release-checklist.md).
