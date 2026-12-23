# E7FAZ manual QA scenarios

These scenarios are a release-check guide for a real browser and real microphone.
They are not evidence that OCR or speech models have already been benchmarked.
Run them only after configuring the optional OCR and speech dependencies and
setting the frontend API URL and backend CORS origins for the test environment.

## Test preparation

- Use a private test environment and lesson text that contains no personal data.
- Prepare one clear printed lesson image per language (Arabic, French, English).
- Prepare a short reference paragraph and a matching spoken recitation for each language.
- Prepare a second recording that omits or changes one important negation.
- Confirm that the OCR and speech model weights are installed and available.
- Keep the browser network panel open to inspect API status codes and payloads.

## Scenario 1 — Printed lesson upload and OCR review

1. Select Arabic, French, or English.
2. Upload one supported image containing printed text.
3. Confirm the OCR request is sent to `POST /api/v1/ocr/extract`.
4. Check that extracted text appears in the editable reference field.
5. Correct any OCR mistakes manually before starting recitation.
6. Change the selected language and confirm stale OCR/practice results are cleared.
7. Repeat with the other two languages.

Expected: one image is processed per request; the extracted text remains editable.
OCR confidence is a signal for review, not a guarantee of correctness.

## Scenario 2 — Matching recitation

1. Use a reviewed reference paragraph.
2. Record a short recitation in the selected language.
3. Stop the recording and submit it for transcription.
4. Confirm the transcript is shown and can be edited.
5. Run the literal comparison.
6. Confirm a close match has a high literal token-match rate and no unexpected critical errors.

Expected: the displayed percentage is explicitly a literal token-match rate, not
a score of understanding or factual correctness.

## Scenario 3 — Recording duration and cleanup

1. Start a recording and stop it manually before the limit; confirm the recording is retained for transcription.
2. In a controlled QA session, allow a recording to reach the two-minute limit.
3. Confirm recording stops automatically, the stream is released, and the recording can still be submitted.
4. Discard a recording and confirm it is no longer available for submission.

Expected: browser recordings are capped at two minutes; the UI explains the automatic stop.
The limit reduces accidental long recordings but does not replace server-side upload limits.

## Scenario 4 — Critical negation changes

Run one case per language:

- Arabic: reference `النبات لا يحتاج الماء`; spoken version `النبات يحتاج الماء`.
- French: reference `La cellule n'est pas active`; spoken version `La cellule est pas active`.
- English: reference `Plants don't need water`; spoken version `Plants do need water`.

Expected: the omitted negative marker is reported as a critical fact mismatch,
not as a spelling suggestion. A human must verify the intended meaning.

## Scenario 5 — Critical values and scientific terms

1. Compare a reference containing a date, number, or unit with a transcript where that value changes.
2. Compare a reference containing a scientific term with a different scientific term in the transcript.
3. Inspect the error categories and the manual-review notice.

Expected: changed values and units are treated as critical mismatches. Different
scientific terms are flagged for review and are not silently accepted as synonyms.

## Scenario 6 — Semantic advisory

1. Submit a reference and a paraphrased transcript to the semantic-check endpoint.
2. Inspect the advisory and critical-marker results.
3. Confirm the response does not claim that semantic similarity proves correctness.

Expected: semantic similarity remains advisory and `is_correct` remains
undetermined; manual review is required.

## Scenario 7 — Unavailable optional engines

1. In a controlled test environment, make the OCR engine unavailable and submit an image.
2. Repeat for speech transcription with the speech engine unavailable.

Expected: the API returns a clear service-unavailable response (503); the frontend
shows a localized explanation instead of silently presenting a successful result.

## Scenario 8 — Privacy and cleanup

1. Record a short test recitation and discard it before transcription.
2. Inspect the browser network panel and backend logs; ensure lesson text and audio
   are not written to persistent application storage or printed in logs.
3. Confirm API responses carry no-store cache headers.
4. Repeat a successful practice and verify the product does not retain the audio
   as a saved recording.

Expected: audio is handled temporarily for processing and is not saved by default.
Do not use real student data during QA.

## Recording results

For each scenario, record: date, app commit, browser/device, language, result,
API status, observed error, and whether the test used a real model or a mock.
Do not record student names, lesson content, recordings, or other personal data.

A passing CI suite validates code-level tests and builds only. It does not replace
these real-model, real-browser, accessibility, privacy, or deployment checks.


## Scenario 9 — Browser microphone compatibility

1. Open the app over HTTPS in a current desktop browser and grant microphone permission.
2. Repeat after explicitly denying microphone permission; verify the UI gives a
   permission-specific message and offers no misleading success state.
3. Test with the site opened over plain HTTP on a non-localhost host; verify the UI
   explains that a secure context is required.
4. Test a browser without MediaRecorder or getUserMedia support, where available.
5. Confirm microphone tracks stop after manual stop, automatic two-minute stop,
   recorder error, and component unmount.

Expected: unsupported/insecure contexts and denied permissions produce distinct,
localized guidance in Arabic, French, and English. No microphone stream is retained
after a failed start or completed recording. Do not record other people.



## Scenario 10 — Audio format compatibility

The API accepts WebM, OGG, WAV, MP3, and M4A uploads. Browser-generated
container MIME values may include codec parameters (for example,
`audio/webm;codecs=opus`); the API normalizes the media type before validation.

Automated regression tests cover the supported aliases, codec-parameter values,
and rejection of unsupported types with HTTP 415. If testing a real browser,
inspect the recorded Blob MIME type and confirm it maps to an accepted API type.

Expected: supported MIME aliases reach the transcription adapter with the
correct temporary-file suffix; unsupported MIME types are rejected before
model inference.


## Scenario 11 — Rejected upload cleanup

1. Submit an unsupported audio content type and confirm the API returns HTTP 415.
2. Submit an audio file above the 20 MB limit and confirm HTTP 413.
3. Submit an unsupported image content type and confirm HTTP 415.
4. Submit an image above the 5 MB limit and confirm HTTP 413.
5. Submit an unsupported language and confirm HTTP 422.

Expected: upload streams are closed on both successful reads and validation
failures. Automated backend tests verify cleanup for rejected audio and image
uploads; this does not replace infrastructure-level request-size limits at the
hosting provider or reverse proxy.


## Scenario 12 — Image content and decompression safety

1. Upload a valid PNG while declaring it as JPEG; expect HTTP 415.
2. Upload a valid JPEG while declaring it as PNG; expect HTTP 415.
3. Upload a malformed image payload; expect HTTP 400.
4. Upload an image exceeding the configured pixel limit; expect HTTP 413.
5. Confirm the API does not invoke the OCR engine when image validation fails.

Expected: validation uses the decoded image format rather than trusting the
client-provided MIME type. Pillow decompression-bomb errors are converted to
a controlled HTTP 413 response. No image should reach OCR before validation.


OCR image safety limits are currently 5 MiB per upload and 25,000,000 decoded
pixels. The API rejects content whose decoded format does not match the
declared JPEG, PNG, or WEBP MIME type.


## Speech upload cleanup regression

- Submit an unsupported language, unsupported MIME type, empty audio body, and
  an upload larger than 20 MiB; confirm the documented 422, 415, 400, and 413
  responses respectively.
- Confirm the temporary upload object is closed after each rejected request.
- With a mocked transcription result, confirm the upload object is also closed
  after a successful request.
- Confirm transcription temporary files are removed after both successful and
  failed model execution.


## OCR confidence display safeguard

- Use a mocked OCR response containing recognized text with only invalid confidence
  values (NaN, infinity, negative, or above 1); confirm the recognized text remains
  visible and the confidence is shown as unavailable.
- Use a response with a mixture of valid and invalid confidence values; confirm only
  finite values in the inclusive range 0–1 contribute to the displayed average.
- Confirm no invalid numeric value is displayed as a confidence percentage.

Expected: confidence is advisory metadata only. Invalid scores never become a
misleading number, and filtering confidence values does not discard recognized text.


## Speech model temporary-file lifecycle

- With a mocked model, confirm the temporary audio file exists during inference
  and is removed after a successful transcription.
- Force model initialization to fail after the temporary file is written; confirm
  the file is still removed.
- Force the decoder/inference call to fail; confirm the temporary file is removed.
- Submit an unsupported language and confirm no temporary file is created.

Expected: temporary audio files are removed after success and every failure path.
The automated tests use a fake model and do not validate real speech recognition
accuracy or model installation.


## Empty speech-recognition result

- Submit a valid short recording with no clearly recognizable speech.
- Confirm the API can return an empty transcript without inventing words.
- Confirm the frontend displays its localized "no clear speech recognized" message
  and does not run literal or semantic evaluation on an empty transcript.
- Repeat with a transcript containing only whitespace from a mocked recognizer.

Expected: empty recognition is treated as an unavailable transcript, not as a
successful lesson evaluation. The learner can record again or correct the transcript.


## Speech metadata validation

- Confirm a normal model response reports a supported detected language and a
  finite, non-negative duration.
- Simulate missing, unsupported, or malformed detected-language metadata.
- Simulate NaN, infinite, negative, missing, and non-numeric duration values.

Expected: malformed metadata is returned as unavailable (null) without
 discarding the recognized transcript or exposing invalid numeric values.

## Automatic speech-language detection and mismatch warning

1. Select French as the lesson language and use a controlled test recording spoken in English.
2. Confirm the transcription adapter requests automatic language detection rather than forcing French.
3. Inspect the API response: `language` must remain `fr`, while `detected_language` should report `en` when the model identifies English.
4. Confirm the frontend shows a localized mismatch warning and keeps the transcript editable.
5. Repeat with matching lesson and spoken languages; no mismatch warning should appear.
6. Repeat with a short or unclear recording and verify the learner-facing note explains that automatic detection can be wrong.
7. Simulate valid detection probabilities below 0.60, at 0.60, and above 0.60; only
   the latter two should permit the mismatch warning.
8. Simulate missing, non-finite, and out-of-range probability metadata; confirm
   the mismatch warning is suppressed and the transcript remains editable.

Expected: detected language is advisory metadata only. A mismatch warning is shown
only when the probability is a valid number from 0.60 to 1.00. Missing or invalid
probability metadata suppresses that warning. This threshold is not a calibrated
confidence guarantee. The detected language must not silently change the selected
lesson language or be treated as proof that the transcript is accurate. This scenario requires a real model and a controlled multilingual recording; mocked CI tests validate the API contract but not detection accuracy.


## French elided-negation regression

- Compare a reference containing common and less frequent French elisions, including
  `n'est`, `n'existe`, `n'aurait`, and `n'ira`, with a transcript omitting
  the negative particle.
- Confirm the missing `ne` marker is classified as a critical fact mismatch.
- Check that `n'importe` is not expanded into a negation marker.
- Repeat with apostrophe and typographic apostrophe input where supported.

Expected: the evaluator preserves the explicit negative particle in French elided
forms without treating the lexical expression `n'importe` as a negation. This is
a conservative literal safeguard, not full French grammar or semantic analysis.

## Arabic `ما` marker — context-sensitive manual review

- Compare a reference containing `ما` with a transcript that omits it.
- Confirm the token is flagged as a potentially critical mismatch.
- Also inspect a sentence where `ما` has a non-negative grammatical function.
- Confirm the application presents the marker as requiring human verification,
  not as an automatic grammatical or semantic judgment.

Expected: `ما` is conservatively flagged because omission can change meaning,
but its grammatical role depends on context. The evaluator does not determine
whether every occurrence is a negation; the learner must verify it against the
lesson.

## French `non` negation marker

- Compare a reference such as `Cette solution est non saturée` with a transcript
  that omits `non`.
- Confirm the omitted marker is reported as a potentially critical mismatch.
- Verify the warning asks for manual review and does not claim to interpret the
  full sentence grammar.

Expected: the explicit token `non` is preserved as a critical lexical marker.
This does not provide complete French negation or semantic analysis.

## Correlative negation markers (French and English)

- Compare French `ni ... ni` and English `neither ... nor` examples with one
  conjunction omitted from the transcript.
- Confirm the omitted `ni` or `nor` token is highlighted for manual review.
- Verify the message does not claim full grammatical or semantic understanding.

Expected: omission of these explicit correlative-negation markers is treated as
potentially critical. Context and intended meaning still require human review.

## Semantic review: multilingual critical markers

- Use a French reference containing `non` or `ni`, and a transcript omitting that marker.
- Use an English reference containing `neither ... nor`, and a transcript omitting `nor`.
- Use an Arabic reference containing `ما`, and a transcript omitting it.
- Confirm each difference appears in the semantic review's missing critical markers and the appropriate review dimension.
- Confirm every result keeps `is_correct` unset and `requires_manual_review` enabled.
- For Arabic, also test a sentence where `ما` is not a negation and confirm the application does not claim to resolve its grammatical role.

Expected: these markers are conservative review signals. Similarity must never override a critical-marker mismatch or be presented as proof of correctness. Arabic `ما` requires context-sensitive human interpretation.
