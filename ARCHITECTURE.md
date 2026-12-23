# E7FAZ — Technical Architecture

## Principles

- Modular OCR, speech, semantic, and scoring components.
- User correction before evaluation; OCR is not ground truth.
- Explainable feedback.
- Guest sessions and short-lived data.
- Hybrid AI: existing models plus a project-owned evaluation pipeline.

## Current request flow

```text
Browser (React + TypeScript)
  └── Image upload + language selection
          | multipart/form-data
          v
FastAPI POST /api/v1/ocr/extract
  ├── Validate language
  ├── Validate content type and image signature
  ├── Enforce 5 MB limit
  └── OCR service adapter
          |
          v
PaddleOCR (optional local dependency)
          |
          v
Editable extracted text in browser
```

## Frontend

React, TypeScript, Vite. The current interface supports Arabic, French, and English labels, image selection, OCR submission, and editing extracted text. The browser sends the image directly to the API; it does not persist the image.

## Backend

Python and FastAPI. Current routes:
- `GET /health`
- `POST /api/v1/ocr/extract`

The OCR endpoint accepts one JPEG, PNG, or WEBP image up to 5 MB. It validates the decoded image format, processes bytes in memory, and returns extracted lines, text, line count, and average line confidence where available.

## OCR adapter

PaddleOCR is an optional dependency because PaddlePaddle installation differs by platform and hardware. Install a compatible PaddlePaddle runtime using its official installation selector, then install `backend/requirements-ocr.txt`. The adapter lazily initializes language-specific engines for Arabic (`ar`), French (`fr`), and English (`en`). These configurations must be validated against actual printed samples; do not assume equal quality across languages.

## Next AI stages

1. Build a representative, permission-safe printed-text test set for all three languages.
2. Measure OCR character/word error rate and fix orientation/layout issues.
3. Add browser recording and a speech-to-text adapter.
4. Align reference and transcript.
5. Use semantic similarity only to identify candidate paraphrases.
6. Check negations, numbers, dates, units, names, and scientific terms separately.
7. Generate explainable feedback and calibrated scoring.

## Security and privacy baseline

- Enforce upload limits and validate file signatures.
- Do not trust user-provided filenames or paths.
- Keep uploaded bytes in memory where practical.
- Do not log lesson contents.
- Restrict CORS to the production frontend origin.
- Use HTTPS in production.
- Add rate limits and request timeouts before public deployment.
- Implement session expiry and explicit deletion before retaining user content.

## Speech transcription and practice flow

The browser records audio with MediaRecorder and submits it to `POST /api/v1/speech/transcribe`. The optional faster-whisper adapter handles Arabic, French, and English, reuses one cached CPU/int8 model, and deletes its temporary audio file in a `finally` block. The returned transcript is passed to `POST /api/v1/practice/evaluate`.

Speech dependencies are separate in `backend/requirements-speech.txt`; OCR dependencies remain separately optional. The first model load may download weights and needs network access. Browser microphone access requires HTTPS or localhost.

No audio persistence or user history is implemented. Evaluation remains a transparent token-alignment baseline rather than semantic grading.
