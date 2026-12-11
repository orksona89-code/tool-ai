# AI Subtitle Studio

An open-source, web-based subtitle toolkit with five core workflows:

1. Subtitle Reader — inspect and extract subtitle tracks from video files.
2. AI Subtitle Generator — transcribe speech into SRT/VTT using Faster-Whisper.
3. Subtitle Translator — translate SRT/VTT while preserving timestamps.
4. OCR Subtitle — detect burned-in text from video frames using PaddleOCR.
5. Subtitle Burner — render subtitles into video with FFmpeg.

## Architecture

- `frontend/`: Next.js web interface, deployable as a static site on Cloudflare Pages.
- `backend/`: Python FastAPI service for media processing. It requires Python, FFmpeg, and model dependencies; it is not hosted inside Cloudflare Pages.

## Local development

Backend setup:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Frontend setup:

```bash
cd frontend
npm install
npm run dev
```

Set `NEXT_PUBLIC_API_URL` to the reachable FastAPI backend URL. For local development use `http://localhost:8000`.

## Deployment

The frontend can be deployed to Cloudflare Pages. The Python media-processing backend must run separately on a machine or host that supports FFmpeg and the required AI models. A public deployment also requires a publicly reachable backend URL and appropriate upload limits, CORS, and file cleanup policies.

## License

MIT (to be added with the project license file).
