# Cloudflare deployment

The static website is connected to the Cloudflare Pages project `ai-subtitle-studio`.

- Production site: https://ai-subtitle-studio-dxx.pages.dev
- Build command: `mkdir -p dist && cp index.html styles.css app.js dist/`
- Output directory: `dist`

After the Python API is hosted, edit the inline `window.SUBTITLE_API_URL` value in `index.html` to the public HTTPS API origin, then commit the change. Leave it empty only for local development where the API is available at `http://localhost:8000`.

The API backend is not deployed by Cloudflare Pages. It needs a separate Python + FFmpeg host.
