# E7FAZ deployment guide (baseline)

This guide deploys the web interface and API separately. It does **not** claim that the optional OCR, speech, or semantic models are installed or production-ready.

A starter [Render Blueprint](../render.yaml) is included. You can create both services from the repository's Blueprint flow, or follow the manual steps below. Render prompts for the two `sync: false` values during the initial Blueprint creation. If you do not yet know the final service URLs, use temporary placeholders only for the first creation; once Render shows the actual domains, edit `E7FAZ_CORS_ORIGINS` on the API service and `VITE_API_URL` on the static site in the Render Dashboard, then redeploy both. Static-site variables are build-time values, so changing `VITE_API_URL` requires a new frontend build. Render only prompts for `sync: false` values on initial creation; later changes must be made in the Dashboard.


## 1. Deploy the API

Create a Python web service from the repository.

- Repository: `aoudjmayas03-devloper/e7faz-ai`
- Branch: `main`
- Root directory: repository root (leave blank)
- Build command: `pip install -r backend/requirements.txt`
- Start command: `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`

After deployment, open `https://YOUR-API-HOST/health`. It should return JSON with `"status": "ok"`.

Also open `https://YOUR-API-HOST/api/v1/status/capabilities` to see whether optional Python model packages are detected. This diagnostic does not load model weights or test inference; `runtime_tested` remains false for optional engines. Do not treat `dependencies_detected: true` as proof of model readiness or accuracy.

Add the environment variable:

- `E7FAZ_CORS_ORIGINS` = the exact frontend origin, such as `https://your-site.example`. Use only scheme + hostname, with no path or trailing slash.

Do not use a wildcard origin for a public deployment.

## 2. Deploy the frontend

Create a static site using the same repository.

- Root directory: `frontend`
- Build command: `npm install && npm run build`
- Publish directory: `dist`

Add this build-time environment variable:

- `VITE_API_URL` = the API base URL, such as `https://your-api.example`, with no trailing slash.

After changing this variable, trigger a new frontend build. Vite embeds it into the generated static files.

## 3. Connect and verify

1. Copy the final public frontend origin into the API's `E7FAZ_CORS_ORIGINS` value.
2. Redeploy the API after changing that value.
3. Open the frontend over HTTPS.
4. Check that the browser can reach `/health` on the API host.
5. Test the practice evaluation endpoint with non-sensitive sample text.
6. Only test image OCR and speech after installing and validating their optional engines.

## 4. Important engine limitations

The base backend requirements intentionally do not install large optional model runtimes:

- OCR requires a compatible PaddlePaddle runtime and PaddleOCR. Follow the official PaddlePaddle installation matrix for the chosen host OS, Python version, and CPU/GPU, then install `backend/requirements-ocr.txt`.
- Speech requires `backend/requirements-speech.txt`; faster-whisper uses PyAV for audio decoding (so a separate system FFmpeg executable is not required) and downloads model weights at first use.
- Semantic review requires `backend/requirements-semantic.txt`; its model weights must be downloaded and tested.

A successful `/health` response means the API process is alive. It does not prove that any optional model is installed, loaded, accurate, or ready for student use. If an optional engine is missing, its endpoint returns an unavailable response.

## 5. Public API abuse protection

The MVP API has no user authentication or built-in per-client rate limiter. Before exposing OCR or speech endpoints to the public internet:

- Configure provider-level rate limits for each API route, with stricter limits for OCR and speech.
- Set request-body and concurrent-request limits at the hosting proxy or edge.
- Configure usage alerts and spending limits where the host supports them.
- Keep the service private or restrict access until these controls are active.
- Recheck limits after changing model size or hosting resources.

CORS is a browser access policy, not authentication or abuse protection. A restricted CORS list does not stop scripts or direct HTTP clients from calling a public API.

## 6. Privacy and release checklist

- Use HTTPS for both services.
- Keep CORS restricted to the exact frontend origin(s).
- Never place private API keys in `VITE_*` frontend variables.
- Do not upload identifiable student lessons or voice recordings for testing without appropriate permission.
- Confirm temporary audio files are deleted after both successful and failed transcription.
- Run the multilingual evaluation protocol in [model-evaluation-protocol.md](model-evaluation-protocol.md).
- Publish known limitations; do not describe preliminary literal matching as a school grade or proof of comprehension.

## 7. Current deployment status

This document is a deployment procedure, not evidence that E7FAZ has already been deployed. Record the actual frontend URL, API URL, host configuration, model versions, and test results only after they have been verified.
