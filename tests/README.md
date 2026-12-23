# Test strategy

Automated checks are run by GitHub Actions on pushes and pull requests to `main`.

## Current automated coverage

- Text normalization, alignment, omissions, substitutions, insertions, and spelling-review heuristics.
- Arabic, French, and English critical-marker checks for negations, numeric values, dates, units, and selected school-science terms.
- OCR response parsing, image validation, pixel/size limits, and API behavior using mocked OCR output.
- Speech upload format, language, size limits, mocked transcription, and temporary-file cleanup after success or failure.
- API health, practice endpoint validation, and allowed/rejected CORS origins.
- End-to-end API integration: mocked OCR upload → mocked speech transcription → real literal evaluation, including critical negation preservation in Arabic, French, and English.
- Semantic API advisory contract and clear 503 behavior when the optional model is unavailable.
- API no-store/security response headers across the integrated practice flow.
- Frontend TypeScript checks and production build.

## Manual end-to-end checks

Follow [the multilingual manual QA scenarios](../docs/manual-qa-scenarios.md) and [the release checklist](../docs/release-checklist.md) for real browser, microphone, optional-model, privacy, and deployment checks. Automated integration tests mock OCR and speech engines by design.

## Important limits

- OCR tests mock the OCR engine; they do not test PaddleOCR model accuracy.
- Speech-flow tests validate the evaluator contract; they do not benchmark faster-whisper on real recordings.
- Semantic tests use deterministic fake embedding models for safety contracts; they do not measure semantic model quality.
- CI passing does not prove that optional model dependencies are installed or that a hosted deployment works.
- The local evaluation script computes aggregate CER/WER and selected critical-marker mismatch counts from an anonymous CSV; it does not run OCR or ASR models itself.

## Remaining test priorities

1. Build a consented, anonymous, human-verified OCR and speech test corpus for Arabic, French, and English.
2. Measure CER/WER and critical-fact preservation separately per language.
3. Test model loading, timeout, memory, and concurrency behavior on the intended host.
4. Test temporary audio cleanup after successful and failed processing.
5. Add rate limiting and abuse-resistance tests before public launch.
6. Test session expiry/deletion if session storage or history is introduced.
7. Run mobile, keyboard-only, and assistive-technology checks.
