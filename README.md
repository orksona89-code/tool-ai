# AI Subtitle Studio

A web-based, open-source subtitle toolkit with five workflows:

1. **Subtitle Reader** — inspect and extract embedded subtitle tracks from video.
2. **AI Subtitle Generator** — create timed SRT subtitles with Faster-Whisper.
3. **Subtitle Translator** — translate subtitle text with Argos Translate while preserving timestamps.
4. **Video OCR** — detect visible text from sampled frames with PaddleOCR and generate approximate SRT timing.
5. **Subtitle Burner** — permanently render subtitle files into MP4 with FFmpeg.

## Live website

Cloudflare Pages project: https://ai-subtitle-studio-dxx.pages.dev

## Architecture

- Root files `index.html`, `styles.css`, `app.js`: static frontend deployed on Cloudflare Pages.
- `backend/`: Python FastAPI media API. This must run on a separate Python host with FFmpeg and the AI models installed.

Cloudflare Pages hosts the website, not the Python AI workloads. The API URL is configured in `index.html` as `window.SUBTITLE_API_URL`. Default personal mode points to `http://localhost:8000`. This means the website is public, but each person must run their own backend on their own computer to use AI/media features. To serve multiple users publicly, deploy the Python API to a separate host and change the value to that public HTTPS origin.

## Free personal mode (Windows)

The website is hosted publicly, but the AI/media API can run on your own Windows PC at no hosting cost. Download/install Python 3.11 and FFmpeg, then run `backend\\setup_windows.bat` once. After setup, run `backend\\start_windows.bat` whenever you want to use the website. Keep the terminal window open while processing. The API runs on your own computer; other website visitors cannot use your local API.

## Local backend setup

Requires Python 3.10+ and FFmpeg/ffprobe.

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

API health check: `http://localhost:8000/health`  
Interactive API docs: `http://localhost:8000/docs`

For local frontend testing, set `window.SUBTITLE_API_URL = "http://localhost:8000"` in `index.html`.

## API keys and model setup

The current stack uses open-source local models and does **not** require paid API keys:
- Faster-Whisper downloads its speech model the first time it is selected.
- Argos Translate automatically downloads a matching translation package on first use when available. The source/target pair must exist in the Argos package index.
- PaddleOCR downloads its OCR model on first use.
- FFmpeg/ffprobe must be installed on the backend host.

Initial model downloads and CPU inference can take time. The first run may be slower than later runs.

## Backend environment

- `CORS_ORIGINS`: comma-separated allowed website origins. Set to the exact Cloudflare Pages URL before production.
- `MAX_UPLOAD_BYTES`: maximum upload size (default 500 MB).
- `WHISPER_DEVICE`: defaults to `cpu`.
- `WHISPER_COMPUTE_TYPE`: defaults to `int8`.

## Important deployment notes

A public API host is still required. A static Cloudflare Pages deployment cannot execute Python, Whisper, PaddleOCR, or FFmpeg. Do not expose a local `localhost` API as the production API. Use a trusted Python container host with adequate RAM, CPU, disk space and request timeouts.

The current download tokens are held in process memory and output files are temporary. Use one backend instance or shared storage if scaling to multiple instances. Add authentication, rate limiting, malware scanning, and stricter upload controls before accepting public uploads.

## License

MIT
