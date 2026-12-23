# E7FAZ — Initial Technical Architecture

## 1. Principles

- Modular OCR, speech, semantic, and scoring components.
- User correction before evaluation; OCR is not ground truth.
- Explainable feedback for each flagged segment.
- Privacy by default: guest sessions, short-lived data, no audio retention by default.
- Hybrid AI: existing models plus a project-owned evaluation pipeline.

## 2. High-level design

```text
Browser (React + TypeScript)
  ├── Upload lesson images
  ├── Review/correct OCR text
  ├── Record audio (MediaRecorder)
  └── Display evaluation
          | HTTPS / JSON / multipart
          v
FastAPI backend
  ├── Session API
  ├── Document API
  ├── Practice API
  └── Evaluation API
          |
          v
Services
  ├── OCR adapter
  ├── Speech-to-text adapter
  ├── Text normalization and alignment
  ├── Multilingual semantic similarity
  ├── Critical-fact checks
  └── Scoring and feedback
          |
          v
Temporary session storage
```

## 3. Frontend

Stack: React, TypeScript, Vite.

MVP screens: Home, Upload, Text Review, Practice, Processing, Results.

Later: History, Settings, optional accounts.

Request microphone permission only after an explicit user action. Use MediaRecorder where supported, show recording state, and handle permission denial and unsupported formats. Never record in the background.

## 4. Backend

Stack: Python, FastAPI.

Initial API contract:

| Method | Route | Purpose |
|---|---|---|
| POST | /api/v1/sessions | Create temporary guest session |
| POST | /api/v1/documents/upload | Upload printed lesson images |
| POST | /api/v1/documents/extract | Run OCR |
| PATCH | /api/v1/documents/{document_id} | Save corrected reference text |
| POST | /api/v1/practice/start | Start practice attempt |
| POST | /api/v1/practice/submit | Submit recorded audio |
| GET | /api/v1/practice/{practice_id}/status | Check processing |
| GET | /api/v1/evaluations/{evaluation_id} | Get feedback in active session |
| DELETE | /api/v1/sessions/{session_id} | Delete session data |

## 5. AI pipeline

### OCR
Benchmark PaddleOCR models on representative printed Arabic, French, and English pages. Validate orientation, resolution, contrast, and text direction. Keep OCR behind an adapter.

### Speech
Evaluate faster-whisper or another suitable speech-to-text engine. Benchmark each language for accuracy, latency, memory, and cost. Do not promise cloud inference until hosting is tested.

### Evaluation
1. Normalize whitespace and harmless punctuation.
2. Preserve negations, numbers, dates, units, and scientific names.
3. Align reference and transcript.
4. Detect exact matches, substitutions, and omissions.
5. Use multilingual similarity to identify candidate paraphrases.
6. Run critical-fact checks independently.
7. Mark uncertain cases for review.
8. Produce explainable score and feedback.

Embeddings indicate similarity, not factual correctness. Semantic similarity must not override critical-fact checks.

## 6. Data lifecycle

- Generate random, unguessable session IDs.
- Scope images, audio, transcripts, and results to a session.
- Do not store audio after transcription by default.
- Delete temporary data on user request or inactivity expiry (initial target: 30 minutes).
- Keep uploads out of public static folders and backups.
- Never log user content.

## 7. Security baseline

- Validate MIME type and file signatures.
- Limit file size, image count, and recording duration.
- Generate server-side filenames; never trust supplied paths.
- Restrict CORS to the production frontend origin.
- Use HTTPS in production.
- Store secrets in environment variables or a secrets manager.
- Add rate limits and request timeouts before public deployment.
- Do not expose internal exception details.
- Test session isolation and deletion.

## 8. Deployment

Develop and benchmark locally first. A free host may not support continuous inference for large OCR or speech models. Keep model inference separable from the API so it can later run in a dedicated worker or service.
