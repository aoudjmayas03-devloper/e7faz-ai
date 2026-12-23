# احفظ | E7FAZ

**An AI-powered multilingual memorization practice assistant.**

E7FAZ helps students practise recalling lessons. A student uploads images of printed lesson material, reviews extracted text, records a spoken recitation, and receives feedback comparing the reference with the spoken response.

## MVP scope

- Arabic, French, and English.
- Responsive web application.
- Guest-first; no account required for MVP.
- Printed text images only in the first version.
- OCR extraction with manual correction.
- Browser voice recording and speech-to-text.
- Literal and semantic comparison.
- Feedback for omissions, paraphrases, and meaning-critical changes.
- Temporary processing; recordings are not retained by default.

## Evaluation principle

A paraphrase may be correct even when its wording differs. Semantic similarity alone must never decide correctness. Numbers, dates, names, negations, scientific terms, units, and other meaning-critical facts need explicit checks. E7FAZ is a study aid, not an authority on the correctness of the source lesson.

## Technology

- Frontend: React, TypeScript, Vite.
- Backend: Python, FastAPI.
- OCR: benchmark PaddleOCR language/model options on Arabic, French, and English samples.
- Speech: benchmark faster-whisper locally before choosing deployment.
- Semantic layer: multilingual embeddings plus explicit fact and keyword checks.

## Repository structure

```text
frontend/              React + TypeScript + Vite
backend/               FastAPI application
docs/                  Product and architecture documentation
tests/                 Automated tests
.github/workflows/     Continuous integration
```

## Local development

Requirements: Node.js 20+, Python 3.11+, Git.

Frontend:
```bash
cd frontend
npm install
npm run dev
```

Backend (from repository root):
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Windows CMD: .\.venv\Scripts\activate.bat
# macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

## Privacy and security

- Process only files needed for the active practice session.
- Do not retain audio by default.
- Validate file type, size, and image count.
- Delete temporary files when the session expires or is deleted.
- Never log lesson contents, transcripts, recordings, or secrets.
- Use HTTPS in production and restrict CORS to the deployed frontend.
- Clearly explain that OCR, transcription, and scoring can make mistakes.

Never commit `.env`, API keys, credentials, student recordings, or lesson uploads.

## Development status

This repository is an initial scaffold. OCR, speech recognition, semantic evaluation, scoring, and production storage are not implemented yet. Do not present these features as operational until they are built and tested.

## Roadmap

1. Repository and documentation.
2. Frontend shell and multilingual UI.
3. Image upload and OCR.
4. Text review and correction.
5. Browser recording and speech-to-text.
6. Literal and semantic comparison.
7. Scoring, feedback, and tests.
8. Privacy review and deployment.

## License

MIT license placeholder. Review third-party dependency and model licenses before production use.
