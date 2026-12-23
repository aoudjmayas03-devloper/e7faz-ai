# احفظ | E7FAZ

**An AI-powered multilingual memorization practice assistant.**

E7FAZ helps students practise recalling lessons. A student uploads one image of printed lesson material per practice, reviews the extracted text, records a spoken recitation, and receives feedback comparing the reference with the spoken response.

## Current implementation

- Responsive React + TypeScript + Vite interface.
- Language selector for Arabic, French, and English.
- Image upload UI with a 5 MB limit.
- FastAPI OCR endpoint with image validation.
- Optional PaddleOCR 3.x adapter (install separately; model/runtime setup is platform-dependent).
- Editable OCR result text area.
- Editable speech transcript with a re-evaluation action, so learners can correct recognition mistakes without recording again.
- Explainable semantic review recommendations: critical-fact review, possible paraphrase, wording review, or low similarity.
- Semantic safeguards compare selected negation, number, date, unit, and a small multilingual school-science vocabulary; every semantic result remains advisory and requires human review.
- The semantic result groups safeguards into three review dimensions (negations, numeric facts, and recognized science terms), with missing and unexpected markers shown separately in the interface.
- Bounded frontend request waits with localized timeout feedback: 180 seconds for OCR/speech and 45 seconds for evaluation requests.
- GitHub Actions checks for backend tests and the frontend production build.
- Basic health endpoint at `/health`.

OCR is not ready until PaddleOCR and a compatible PaddlePaddle runtime are installed and tested in the target environment.

## How the AI works

See [docs/ai-pipeline.md](docs/ai-pipeline.md) for the end-to-end AI workflow, the role of each model, what is implemented, and what still needs real-world validation. E7FAZ currently uses a hybrid approach; it is not a newly trained foundation model.

## MVP scope

- Guest-first; no account required.
- Printed text images only.
- OCR extraction with manual correction.
- Browser voice recording (automatically capped at two minutes) and optional speech-to-text with faster-whisper.
- Literal and semantic comparison.
- Feedback for omissions, paraphrases, and meaning-critical changes.
- Temporary processing; recordings are not retained by default.

## Local development

Requirements: Node.js 20+, Python 3.11+, Git.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

### Backend

From repository root:

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Windows CMD: .\.venv\Scripts\activate.bat
# macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

### Optional OCR installation

Install PaddlePaddle using the official installation selector for your OS, Python version, and CPU/GPU:
https://www.paddlepaddle.org.cn/en/install/quick

Then install OCR extras:

```bash
pip install -r backend/requirements-ocr.txt
```

If your PaddleOCR installation uses a different supported model configuration, update the adapter in `backend/app/services/ocr.py` and test each target language with real printed samples.

## Production environment configuration

Set these values in your hosting provider before deploying:

- **Frontend build variable:** `VITE_API_URL` = the public backend base URL, for example `https://your-e7faz-api.example.com` (do not add a trailing slash). Vite embeds this value into the browser build, so rebuild the frontend after changing it.
- **Backend runtime variable:** `E7FAZ_CORS_ORIGINS` = the exact public frontend origin, for example `https://your-e7faz-site.example.com`. Use only the scheme and hostname; do not include a page path or trailing slash.
- For more than one trusted frontend, separate exact origins with commas. Do not use `*` for a public deployment.

The backend keeps localhost origins as its default for development. Production deployments should set `E7FAZ_CORS_ORIGINS` explicitly or browser requests from the deployed frontend will be blocked by the browser's CORS policy.

**Public API warning:** CORS is not authentication. Before making OCR or speech endpoints publicly accessible, configure provider-level rate limits, request/concurrency limits, and usage alerts. See [deployment abuse protection](docs/deployment.md#5-public-api-abuse-protection).

## OCR API

`POST /api/v1/ocr/extract` as multipart form data:
- `file`: JPEG, PNG, or WEBP image (max 5 MB).
- `language`: `ar`, `fr`, or `en`.

The image is processed in memory and is not written to disk by this endpoint. If the optional OCR engine is unavailable, the API returns HTTP 503 with an installation message.

## Privacy and security

- Process only files needed for the active session.
- Do not retain audio by default.
- Validate file type and size.
- Never log lesson contents, transcripts, recordings, or secrets.
- Use HTTPS in production and restrict CORS to the deployed frontend.
- Clearly explain that OCR, transcription, and scoring can make mistakes.

Never commit `.env`, API keys, credentials, student recordings, or lesson uploads.

## Evaluation principle

A paraphrase may be correct even when its wording differs. Semantic similarity alone must never decide correctness. Numbers, dates, names, negations, scientific terms, units, and other meaning-critical facts need explicit checks.

## Next milestones

1. Improve OCR language/model configuration and test corpus.
2. Validate the optional OCR and speech engines on real Arabic, French, and English lesson samples.
3. Measure accuracy with the anonymized evaluation protocol before any production-readiness claim.
4. Validate semantic review recommendations with a curated multilingual test set, including paraphrases and critical fact changes.
5. Complete privacy/security review, accessibility checks, and deployment preparation.

## Current MVP endpoints

- `GET /health` — API health check.
- `POST /api/v1/ocr/extract` — extracts printed lesson text from a JPEG, PNG, or WEBP image.
- `POST /api/v1/practice/evaluate` — literal token comparison.
- `POST /api/v1/practice/semantic-check` — optional semantic similarity and critical-marker review; requires the optional semantic model.

### Practice evaluation baseline

The first evaluator normalizes Unicode, removes Arabic vowel marks, aligns tokens, and reports matched words, omissions, substitutions, inserted words, and a preliminary severity breakdown (critical facts, omissions, terminology changes, and extra words). Its score is a **preliminary literal-alignment score**, not a final measure of understanding. It can flag valid synonyms or paraphrases, so the result includes a warning. Speech transcription is available through an optional faster-whisper dependency. An optional multilingual semantic endpoint is also available; it reports similarity, identifies selected numeric/date/unit/negation/scientific-term differences, and returns an explainable review recommendation (possible paraphrase, wording review, low similarity, or critical-fact review). It never decides correctness, and all results require human review.

### Run backend tests

From the repository root:

```bash
python -m pip install -r backend/requirements-dev.txt
python -m pytest -q backend/tests
```

The OCR engine remains optional. Follow the official PaddlePaddle installation matrix before installing the OCR extras for your operating system and Python version.

- `POST /api/v1/speech/transcribe` — temporarily transcribes WebM, OGG, WAV, MP3, or M4A audio (up to 20 MB) in Arabic, French, or English.

### Audio practice (optional dependency)

Install with `python -m pip install -r backend/requirements-speech.txt`. The first transcription downloads the configured faster-whisper model (default: `base`), so it needs network access initially and sufficient disk/RAM/CPU. Set `E7FAZ_WHISPER_MODEL` to adjust the model size. CPU/int8 is used by default.

Browser recording requires microphone permission and HTTPS or localhost. Audio is uploaded temporarily, written to a server temporary file, and deleted after processing. The MVP does not save recordings or transcripts as history.

The displayed score remains lexical and preliminary. The optional semantic endpoint uses `paraphrase-multilingual-MiniLM-L12-v2` and must be installed separately with `python -m pip install -r backend/requirements-semantic.txt`. It is advisory only: it does not decide correctness. Numeric/date/unit/negation checks and the small science-term lexicon are safeguards, not complete fact verification; unknown terms, synonyms, and context-dependent meanings still need human review. The semantic model download requires internet access and sufficient disk, RAM, and CPU.


**Scoring note:** The literal comparison percentage is an exact normalized-token match rate, not a correctness or understanding grade; changed wording and critical facts require review.


**Spelling review:** The literal evaluator now flags close, non-critical word substitutions as possible spelling/transcription slips separately from broader terminology changes. This is a conservative heuristic for human review; it never silently corrects a word or increases the literal match score.


## Release verification

Use [docs/release-checklist.md](docs/release-checklist.md) for the local API smoke tests, multilingual UI checks, privacy checks, and evidence required before a release.

Use [docs/manual-qa-scenarios.md](docs/manual-qa-scenarios.md) for end-to-end browser, microphone, multilingual negation, optional-model failure, and privacy checks. These manual checks are still required in addition to CI.

## Deployment

See [docs/deployment.md](docs/deployment.md) for the baseline frontend/API deployment procedure, required environment variables, verification steps, and optional-model limitations. Deployment is not complete until the actual hosted URLs and model checks have been verified.

## Model evaluation

The OCR and speech engines have not yet been benchmarked on a verified real-world dataset. Follow the [model evaluation protocol](docs/model-evaluation-protocol.md) and run `python -m backend.scripts.evaluate_dataset` on an anonymous, human-verified CSV before making accuracy or production-readiness claims. Unit tests validate software contracts; they do not measure real OCR/ASR quality.


## Optional model smoke tests

After installing the optional engine dependencies and model runtimes, run a real local inference check with a non-sensitive sample:

```bash
python -m backend.scripts.smoke_test_models ocr --language ar --file ./sample.png
python -m backend.scripts.smoke_test_models speech --language fr --file ./sample.wav
```

The smoke-test command reports operational metadata without printing recognized lesson text or transcripts. It does not certify accuracy. See [the local model smoke-test guide](docs/model-smoke-tests.md) for setup, privacy precautions, and result interpretation.

Before installing optional engines, inspect the local prerequisites with `python -m backend.scripts.check_model_environment` (add `--strict` for a non-zero exit when optional dependencies are missing). This check does not load models or verify inference; see [the environment-check guide](docs/model-environment-check.md).
