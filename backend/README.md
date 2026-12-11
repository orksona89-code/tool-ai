# Python API

Requires Python 3.10+ and FFmpeg/ffprobe installed on the host.

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Check `http://localhost:8000/health`.

Notes:
- Faster-Whisper downloads its model on first use; CPU transcription can be slow.
- PaddleOCR and PaddlePaddle are large dependencies and may need platform-specific installation.
- Argos Translate requires language packages installed before translation can run.
- The burn endpoint currently creates the output on the backend filesystem. Add authenticated download/storage handling before public use.
- Set CORS to the exact production website origin before exposing the API.
- Add upload size limits, authentication, rate limits, cleanup of generated files and safe FFmpeg path handling before public production.
