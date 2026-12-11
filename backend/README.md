# Python API

The API requires Python 3.11+, FFmpeg and ffprobe. A Docker image is provided for container hosts.

## Run locally

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

## Run with Docker

From the `backend/` folder:

```bash
docker build -t ai-subtitle-api .
docker run --rm -p 8000:8000 \
  -e CORS_ORIGINS=https://ai-subtitle-studio-dxx.pages.dev \
  -v subtitle-model-cache:/root/.cache \
  ai-subtitle-api
```

Check `http://localhost:8000/health`. Interactive API docs are at `/docs`.

## Runtime needs

- FFmpeg/ffprobe for video and subtitle operations.
- Faster-Whisper downloads its model on first transcription.
- Argos Translate downloads a language-pair model on first translation, if available.
- PaddleOCR downloads its OCR model on first OCR request.
- CPU-only processing works but can be slow. Large Whisper models and high-resolution videos need significant RAM, CPU and temporary disk space.

No paid API key is required by the current open-source stack. The host itself may have usage limits or require a paid plan for adequate compute.

## Production checklist

1. Set `CORS_ORIGINS` to the exact website origin.
2. Use a host with enough RAM, CPU, disk and long request timeouts.
3. Keep the model cache on persistent storage to avoid repeated downloads.
4. Add authentication, rate limits and upload limits before allowing public users.
5. The current output download token map is process-local; use one backend instance or replace it with shared storage when scaling.
