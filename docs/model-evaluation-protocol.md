# E7FAZ Model Evaluation Protocol

This document defines how to evaluate OCR and speech-to-text before describing either engine as reliable. Passing unit tests does **not** establish real-world model accuracy.

## 1. Evaluation principles

- Keep OCR, speech recognition, literal comparison, and semantic review as separate measurements.
- Build a small, manually checked reference set before comparing models.
- Report results separately for Arabic, French, and English. Do not hide a weak language behind a combined average.
- Include clear and difficult examples, but record the conditions for each sample.
- Do not use student lesson photos, names, voices, or recordings without informed permission. Avoid collecting identifying information; delete temporary test media after evaluation.
- Do not use the model's own confidence score as proof that its output is correct.

## 2. Dataset design

Create a versioned manifest containing only anonymous sample IDs and non-identifying metadata:

| Field | Description |
|---|---|
| sample_id | Random identifier, not a person's name |
| language | ar, fr, or en |
| task | printed_ocr or recitation_asr |
| conditions | e.g. clean print, low light, background noise |
| reference_file | Local path in a private evaluation workspace |
| reference_checked | Whether a human verified the reference transcript |

For an initial pilot, aim for at least 30 samples per language and task. This is a smoke-test set, not enough to claim broad reliability. Expand it before making performance claims. Keep a separate holdout set that is not used to tune preprocessing or model settings.

Arabic samples should cover both Arabic-Indic and Western digits, punctuation, diacritics where relevant, and common school-science vocabulary. French and English samples should include accents, punctuation, numbers, dates, and units.
Negation cases should include common English contractions (for example, don't/isn't), French elided forms (for example, n'est), and inflected Arabic forms. Treat this as a testable starter list, not exhaustive grammatical coverage.

## 3. OCR measurements

For every image, compare OCR output with a manually verified transcription.

- **Character Error Rate (CER):** edit distance at character level divided by the number of reference characters.
- **Word Error Rate (WER):** substitutions + deletions + insertions divided by the number of reference words.
- Also record empty outputs, failed images, processing time, and whether numbers, units, negations, and scientific terms were preserved.

Do not silently normalize away meaningful differences in the reference. Document any normalization used for scoring and retain the raw OCR output.

## 4. Speech recognition measurements

For every recording, compare the recognized transcript with a manually verified transcript.

- Report WER and CER per language.
- Track substitutions, deletions, and insertions separately.
- Record duration, processing time, audio format, and broad acoustic condition (quiet / moderate noise / noisy).
- Check critical items separately: negations, numbers, dates, units, and scientific terms.

Use the same recordings and references when comparing candidate speech models. Do not treat a high model confidence value as a substitute for transcript review.

The API response keeps these two values separate: `language` is the learner's selected lesson language, while `detected_language` is Whisper's supported detected-language metadata (or `null` when unavailable). An integration test deliberately simulates a French lesson with English speech to prevent these fields from being accidentally conflated.

The speech adapter currently asks Whisper to detect the spoken language automatically rather than forcing the learner's selected lesson language. The selected language remains the expected lesson language. The adapter also returns Whisper's language probability only when it is finite and within 0–1. The UI displays a mismatch warning only when this probability is at least 0.60; absent or invalid probability suppresses the warning. This is a conservative presentation threshold, not a calibrated accuracy guarantee. Detection is advisory and must not silently change the lesson language or claim that the transcript is accurate.

## 5. Practice evaluator safety checks

The evaluator must continue to follow these rules:

1. Literal match rate is a word-alignment measure, not a grade or proof of understanding.
2. A possible paraphrase is a candidate for human review, never an automatic pass.
3. A changed negation, number, date, unit, or recognized scientific term must be highlighted for review. Numeric values joined to supported units (for example, `20 °C` / `20°C` or `12 km/h` / `12km/h`) should remain one comparison token; optional spacing alone should not create a mismatch, while a changed value or unit must remain visible.
4. A likely spelling slip may be labelled for review, but must not be auto-corrected or silently increase the score.
5. An empty transcript must not receive a numeric score.
6. Keep the reference text editable so the learner can correct OCR errors before practice.

## 6. Results report template

For each model/version, publish:

- Model name and exact version.
- Date and hardware used.
- Number of samples per language.
- CER and WER per language.
- Critical-fact preservation results.
- Failure rate and median processing time.
- Known limitations and examples of failure types.

Do not publish a single overall accuracy figure without the per-language breakdown and sample counts.

## 7. Reproducible metrics script

The repository includes `backend/scripts/evaluate_dataset.py` to calculate aggregate CER, WER, failure counts, and selected critical-marker mismatch counts without printing lesson text.

Prepare a **private, anonymous** CSV with these columns:

```csv
sample_id,task,language,reference,prediction
ocr-fr-001,printed_ocr,fr,"La cellule contient 20 °C.","La cellule contient 20 °C."
asr-en-001,recitation_asr,en,"Plants do not need 5 kg.","Plants need 6 kg."
```

Allowed tasks: `printed_ocr` and `recitation_asr`. Allowed languages: `ar`, `fr`, and `en`.

Run from the repository root:

```powershell
python -m backend.scripts.evaluate_dataset .\private-evaluation.csv --output .\private-report.json
```

The report is grouped separately by task and language. CER uses NFC Unicode text with collapsed whitespace while preserving case, punctuation, and diacritics; WER uses whitespace-separated words. Selected critical-marker mismatch counts are a review aid, not a complete factual verification system. Keep the CSV and report private; do not commit lesson text, transcripts, or recordings. The script rejects an empty CSV so an empty report cannot be mistaken for a completed evaluation.

## 8. Release gate

Do not label OCR or speech recognition as production-ready until:
- the holdout set has been evaluated,
- results are reviewed separately for all supported languages,
- critical facts are explicitly audited,
- privacy and temporary-file deletion have been checked,
- and limitations are visible in the user interface.
