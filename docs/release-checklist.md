# E7FAZ manual release verification

Use synthetic or public-domain lesson samples. Do not use identifiable student data or voice recordings without appropriate permission.

## A. Automated checks

- [ ] Latest GitHub Actions run for the exact `main` commit is green.
- [ ] `/api/v1/status/capabilities` is reviewed; package detection is not treated as model readiness.
- [ ] Frontend production build completes.
- [ ] Backend unit/API tests pass.
- [ ] Python compile check passes.

## B. Local API smoke tests

Start the API from the repository root:

```powershell
python -m pip install -r backend/requirements-dev.txt
uvicorn backend.app.main:app --reload
```

In another PowerShell window:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

Expected: status is `ok` and service is `e7faz-api`.

Check the practice endpoint:

```powershell
$body = @{
  reference_text = "La cellule contient un noyau."
  transcript = "La cellule contient un noyau."
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/v1/practice/evaluate -ContentType "application/json" -Body $body
```

Expected: a 100% **literal token match rate** for this exact sample. This is not a grade or proof of understanding.

## C. Frontend manual checks

- [ ] Switch between Arabic, French, and English. Layout direction and labels update.
- [ ] Confirm the document language and direction metadata update with the selected language (RTL for Arabic, LTR for French/English).
- [ ] Select a valid JPEG, PNG, and WEBP sample.
- [ ] Simulate an API request that takes longer than its configured timeout and confirm the UI reports a localized timeout message.
- [ ] Confirm OCR and speech requests use a 180-second limit and evaluation/semantic requests use a 45-second limit.
- [ ] Confirm a timeout does not leave the busy state active and the user can retry.
- [ ] Confirm an image over 5 MB is rejected before upload.
- [ ] Confirm unsupported file formats are rejected.
- [ ] Extract text after the OCR engine has been installed; correct OCR mistakes manually.
- [ ] Confirm changing the selected image clears stale OCR, audio, and evaluation results.
- [ ] Record a short test sentence after granting microphone permission.
- [ ] Stop recording manually and confirm the browser releases the microphone.
- [ ] Verify a recording stops automatically at two minutes, remains available for transcription, and shows a localized notice.
- [ ] Discard an unsubmitted recording and confirm its audio/transcript state is cleared.
- [ ] Confirm audio is cleared from page state after a successful literal evaluation.
- [ ] Transcribe in each supported language after the speech engine is installed.
- [ ] Verify Whisper language mismatch warnings only appear when valid detected-language probability is at least 0.60.
- [ ] Verify missing, invalid, or below-threshold probability metadata does not show a mismatch warning.
- [ ] Confirm the warning does not change the learner's selected lesson language.
- [ ] Edit the recognized transcript and re-evaluate it.
- [ ] Confirm changed negations, numbers, units, dates, and recognized science terms are highlighted for review.
- [ ] Confirm the UI never labels semantic similarity as a correctness decision.
- [ ] Test on a narrow mobile viewport and with keyboard-only navigation.
- [ ] Verify microphone permission-denied and unsupported-browser messages in Arabic, French, and English.
- [ ] Verify microphone recording is served over HTTPS (except localhost development) and tracks stop on all exit paths.

## D. Negative and privacy checks

- [ ] Missing OCR dependency returns a clear unavailable response, not a fake result.
- [ ] Missing speech dependency returns a clear unavailable response.
- [ ] Missing semantic dependency leaves literal evaluation usable.
- [ ] Invalid and oversized uploads are rejected.
- [ ] Audio temporary files are removed after successful and failed processing.
- [ ] No lesson content, transcript, audio, or credentials appear in logs.
- [ ] Public API rate limits and concurrent-request limits are active before public access; CORS is not treated as authentication.
- [ ] Hosting usage alerts/spending limits are configured where available.
- [ ] CORS allows only the configured frontend origin(s) in production.
- [ ] HTTPS is enabled for both frontend and API.

## E. Evidence required before release

Record these facts rather than estimating them:

- Frontend URL and date verified.
- API URL and date verified.
- Git commit SHA deployed.
- Python, PaddleOCR/PaddlePaddle, faster-whisper, and semantic model versions actually installed.
- OCR CER/WER for Arabic, French, and English on a human-checked holdout set.
- ASR CER/WER for Arabic, French, and English on a human-checked holdout set.
- Critical-fact preservation results and known failure cases.
- Confirmation that temporary media cleanup and CORS restrictions were tested.

A green CI run is necessary but does not replace these real-model and deployment checks.
