# Product Requirements Document — E7FAZ

- Product: احفظ | E7FAZ
- Status: MVP implementation in progress; optional model engines, model quality, and production deployment remain unverified
- Platform: Responsive web application
- Languages: Arabic, French, English

## Current implementation note

The current web interface processes **one printed lesson image per extraction request**. Multi-image lesson ingestion remains a product requirement to implement later. OCR, speech-to-text, and semantic models are optional dependencies; their real-world quality has not yet been benchmarked. The current comparison percentage is a literal token-match measure, not a school grade or proof of comprehension. See [ARCHITECTURE.md](ARCHITECTURE.md) for implemented routes and known gaps.

## 1. Problem

Students often revise by rereading lessons, but may not have someone available to listen to their recitation from memory and identify omissions or changed facts. E7FAZ provides an AI-assisted practice partner.

## 2. Goals

- Make independent recall practice easier.
- Support Arabic, French, and English.
- Explain omissions and wording differences.
- Accept valid paraphrases without overlooking factual changes.
- Keep the first version simple, privacy-conscious, and free-first.

## 3. MVP non-goals

- Handwriting recognition.
- Native iOS or Android apps.
- Mandatory accounts or social features.
- Long-term recording storage.
- Replacing teachers or official assessment.
- Guaranteeing perfect OCR, transcription, or grading.

## 4. Target users

School and university students practising recall of printed lesson material on mobile or desktop browsers.

## 5. Main user journey

1. Open home page.
2. Upload clear image(s) of printed lesson pages.
3. Extract text with OCR.
4. Review and correct extracted text.
5. Select lesson language.
6. Record spoken recitation in browser.
7. Convert speech to text.
8. Compare transcript with corrected reference.
9. Review score, omissions, possible errors, and corrections.
10. Repeat practice if desired.

## 6. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| FR-01 | Upload image(s) of printed lesson material. | Must |
| FR-02 | Extract text using OCR. | Must |
| FR-03 | Review and edit extracted text. | Must |
| FR-04 | Record speech in a supported browser. | Must |
| FR-05 | Transcribe speech in selected language. | Must |
| FR-06 | Compare reference and transcript literally. | Must |
| FR-07 | Compare meaning and allow valid paraphrases. | Must |
| FR-08 | Produce an explainable practice score. | Must |
| FR-09 | Highlight omissions and likely changes with corrections. | Must |
| FR-10 | Allow repeat attempts. | Must |
| FR-11 | Temporary session history. | Should |
| FR-12 | Optional accounts and durable history. | Later |
| FR-13 | Printed Arabic, French, and English support. | Must |
| FR-14 | Automatic deletion of temporary files. | Must |
| FR-15 | Modular OCR, speech, semantic, and scoring services. | Must |
| FR-16 | Prefer free/open-source tools and disclose usage limits. | Must |

## 7. Evaluation rules

The evaluator must not rely on one similarity score.

- Normalize harmless whitespace and punctuation while preserving meaningful tokens.
- Align reference and transcript to detect matches, substitutions, and omissions.
- Use multilingual semantic similarity to identify candidate paraphrases.
- Independently check numbers, dates, names, negations, units, scientific terms, and other critical facts.
- Mark uncertain cases as “needs review”.
- Explain why a segment was flagged.
- Never imply that a high score proves mastery.

A semantically similar sentence can still be wrong if it changes a fact or reverses a negation. A valid paraphrase should not be penalized merely for different wording.

## 8. Non-functional requirements

- Responsive and accessible UI.
- Arabic right-to-left support.
- Upload limits and validation.
- HTTPS in production.
- No secrets in source control.
- Minimize collection and retention of personal data.
- Communicate AI uncertainty.
- Graceful handling of unsupported browsers and denied microphone permission.

## 9. Privacy requirements

- Guest use by default.
- Do not retain audio after transcription by default.
- Temporary data expiry target: 30 minutes of inactivity, to be implemented and tested.
- Provide a delete-session action.
- Never log uploaded content, transcripts, recordings, or credentials.
- Collect no student identity details unless essential to a later feature.

## 10. MVP acceptance criteria

- Full upload-to-feedback flow works on supported mobile and desktop browsers.
- OCR text can be corrected before evaluation.
- Speech transcription is tested for all three languages.
- Evaluation tests distinguish paraphrase from omission and critical factual changes.
- Temporary deletion is tested.
- Uncertain results are clearly identified.

## 11. Open decisions

- OCR model quality on representative printed pages in each language.
- Speech model latency and resource requirements.
- Safe upload and recording limits for chosen hosting.
- Evaluation thresholds calibrated against a reviewed multilingual test set.
