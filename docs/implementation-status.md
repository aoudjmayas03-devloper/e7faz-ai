# E7FAZ implementation status

Last reviewed: 2026-12-24 (after French/English correlative-negation safeguards and CI verification)
Branch: `main`

This document separates repository implementation from work that still requires a real environment, model weights, human-reviewed data, or owner action. A green CI run does not mean the application is deployed or that optional AI models have been validated.

## Implemented in the repository

- React + TypeScript + Vite frontend with Arabic, French, and English interface text.
- FastAPI backend with versioned OCR, speech, literal-practice, semantic-review, and capability-status endpoints.
- Printed-image OCR adapter using optional PaddleOCR, with upload validation and safe unavailable responses.
- Speech adapter using optional faster-whisper, automatic spoken-language detection, bounded metadata, and temporary-file cleanup.
- Literal token-alignment evaluator with review markers for negations, numbers, dates, units, and science vocabulary; French elided negation is preserved across verb forms without misclassifying `n'importe`, and omission of the context-dependent Arabic marker `ما` French negating `non`, and the French/English correlative markers `ni` and `nor`, plus semantic-review safeguards for French `non` and Arabic `ما`, are flagged for manual review.
- Optional semantic similarity adapter whose result remains advisory; it never declares the learner's answer correct.
- Frontend flow for image selection, OCR text correction, microphone recording, transcript correction, and comparison.
- OCR prediction iterables are fully consumed before releasing the converted image buffer, including lazy iterator implementations.
- Speech temporary-file cleanup is tested for lazy segment iteration failures; speech API inference errors return bounded, non-sensitive messages.
- Whisper model initialization failures are normalized so raw local model-cache paths are not exposed.
- The speech capability check correctly does not require a system FFmpeg executable: faster-whisper uses PyAV, which bundles its FFmpeg libraries.
- OCR and semantic API inference failures are sanitized so unexpected internal exception details and filesystem paths are not returned to clients; endpoint tests cover this behavior.
- Smoke-test documentation distinguishes the local OCR CLI formats from the narrower JPEG/PNG/WEBP formats accepted by the web API.
- API-level and service-level tests with mocked optional engines.
- Evaluation CLI rejects an empty CSV with a clear command-line error; tests cover empty-dataset rejection and task/language metric aggregation.
- CI checks for backend compilation, the full backend test suite, and the frontend production build; runs `51457521297` (evaluation dataset tests), `51457569143` (smoke-test documentation), `51457784367` (latest pre-fix `main` commit), and `51458193270` (French elided-negation regression), `51458851921` (Arabic `ما` safeguard), and `51458857867` (Arabic `ما` regression test; backend and frontend) completed successfully.
- Documentation for model evaluation, manual QA, deployment, smoke tests, and release checks.

## Not finished — required before a public release

### 1. Real AI model validation

- [ ] Install the optional OCR, speech, and semantic dependencies in a controlled test environment.
- [ ] Download and verify the exact model weights and versions.
- [ ] Run OCR on human-checked printed lesson images in Arabic, French, and English.
- [ ] Run speech recognition on permissioned, human-checked recitation recordings in all three languages.
- [ ] Run the semantic model on a reviewed multilingual test set.
- [ ] Measure CER/WER, processing time, failure rates, and critical-fact preservation separately by language.
- [ ] Document model limitations and decide whether CPU latency and memory use are acceptable.

Current evidence: automated tests mock the optional engines. They verify contracts and error handling, not real OCR/ASR/semantic accuracy.

### 2. Full browser and device QA

- [ ] Run the complete image → corrected reference → microphone recording → transcript → evaluation journey against a running API.
- [ ] Test microphone permissions, HTTPS, track cleanup, and recording limits in supported desktop browsers.
- [ ] Test mobile browsers and narrow layouts.
- [ ] Test real Arabic RTL content, mixed numerals, French accents, and English content with actual lesson samples.
- [ ] Verify timeout, retry, unavailable-engine, and network-loss behavior in a browser.

Current evidence: code and automated tests cover portions of this flow; manual real-device QA is not recorded as complete.

### 3. Hosting and production configuration

- [ ] Create and configure the Render API service.
- [ ] Configure the frontend static site and its build-time `VITE_API_URL`.
- [ ] Set the exact production `E7FAZ_CORS_ORIGINS` value.
- [ ] Confirm HTTPS, health checks, startup, and frontend-to-API connectivity.
- [ ] Verify the deployed commit SHA and perform post-deployment smoke tests.
- [ ] Decide how optional model packages and weights will be hosted; confirm available memory, disk, CPU, startup time, and cost.
- [ ] Confirm persistence is not required for the current guest-mode MVP, or design and test it before adding accounts/history.

Current evidence: deployment configuration and instructions exist in the repository; no successful production deployment is recorded here.

### 4. Public API protection and privacy review

- [ ] Add provider-level or application-level rate limiting and request/concurrency limits before public exposure.
- [ ] Configure hosting usage alerts and spending limits.
- [ ] Test abuse-resistant upload handling under realistic load.
- [ ] Review retention, logs, error reporting, and temporary media cleanup in the deployed environment.
- [ ] Confirm privacy wording matches the actual hosting and model-processing path.

Current evidence: CORS and response security headers are configured, but CORS is not authentication and public rate limiting is not implemented.

### 5. Release evidence and product decisions

- [ ] Complete every applicable item in `docs/release-checklist.md`.
- [ ] Record exact dependency/model versions, hardware, sample counts, metrics, and known failures.
- [ ] Review Arabic OCR/ASR quality with particular care; do not infer equal quality across languages.
- [ ] Decide whether the MVP should remain guest-only or add accounts only after a privacy and security design.
- [ ] Complete an accessibility review and verify all visible interface text and error states in all three languages.

## Next recommended engineering sequence

1. Finish the real-model environment setup and model smoke tests.
2. Run a small, permissioned and human-verified multilingual pilot dataset.
3. Fix model/runtime issues revealed by the pilot and publish per-language metrics.
4. Complete browser and mobile manual QA.
5. Deploy to a restricted test environment.
6. Add and verify rate limits, usage alerts, and privacy checks.
7. Only then consider a public release.

## Status wording

Until the unfinished checks above are evidenced, describe E7FAZ as an implemented prototype / MVP under validation. Do not describe its AI as production-accurate, fully tested, or publicly deployed.
