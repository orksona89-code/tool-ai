from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pathlib import Path
import tempfile, os, subprocess

app = FastAPI(title="AI Subtitle Studio API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Restrict to your website domain before public production.
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
def health():
    return {"status": "ok", "service": "AI Subtitle Studio"}

def save_upload(upload: UploadFile, suffix: str):
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    try:
        tmp.write(upload.file.read())
        tmp.close()
        return Path(tmp.name)
    except Exception:
        tmp.close()
        Path(tmp.name).unlink(missing_ok=True)
        raise

def srt_time(seconds: float) -> str:
    ms = int(seconds * 1000)
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"

@app.post("/api/reader/extract")
async def extract_subtitles(file: UploadFile = File(...), format: str = Form("srt")):
    path = save_upload(file, Path(file.filename or "video.mp4").suffix or ".mp4")
    try:
        probe = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "s",
             "-show_entries", "stream=index,codec_name:stream_tags=language",
             "-of", "json", str(path)], capture_output=True, text=True, check=True
        )
        import json
        streams = json.loads(probe.stdout).get("streams", [])
        if not streams:
            return {"message": "No embedded subtitle tracks were found.", "subtitle": ""}
        output = []
        for i, stream in enumerate(streams):
            target = path.with_name(f"{path.stem}-track-{i}.{ 'vtt' if format == 'vtt' else 'srt'}")
            subprocess.run(["ffmpeg", "-y", "-i", str(path), "-map", f"0:s:{i}", str(target)],
                           capture_output=True, check=True)
            output.append({"track": i, "codec": stream.get("codec_name"), "language": stream.get("tags", {}).get("language"), "path": str(target)})
        return {"message": f"Found {len(output)} subtitle track(s).", "tracks": output, "subtitle": str(output)}
    except FileNotFoundError:
        raise HTTPException(500, "FFmpeg and ffprobe must be installed on the backend host.")
    except subprocess.CalledProcessError as exc:
        raise HTTPException(400, exc.stderr.decode(errors="ignore")[-1200:] if exc.stderr else "Could not extract subtitle tracks.")
    finally:
        path.unlink(missing_ok=True)

@app.post("/api/generator")
async def generate_subtitles(file: UploadFile = File(...), language: str = Form("auto"), model: str = Form("small")):
    path = save_upload(file, Path(file.filename or "media.mp4").suffix or ".mp4")
    try:
        from faster_whisper import WhisperModel
        selected = model if model in {"small", "medium", "large-v3"} else "small"
        whisper = WhisperModel(selected, device="cpu", compute_type="int8")
        lang = None if language == "auto" else language
        segments, info = whisper.transcribe(str(path), language=lang, vad_filter=True)
        rows = []
        for i, seg in enumerate(segments, 1):
            rows.append(f"{i}\n{srt_time(seg.start)} --> {srt_time(seg.end)}\n{seg.text.strip()}\n")
        return {"message": f"Transcribed language: {info.language}", "subtitle": "\n".join(rows), "filename": "generated-subtitles.srt"}
    except ImportError:
        raise HTTPException(500, "Install faster-whisper to enable AI transcription.")
    finally:
        path.unlink(missing_ok=True)

@app.post("/api/translate")
async def translate_subtitles(file: UploadFile = File(...), target_language: str = Form("km")):
    path = save_upload(file, Path(file.filename or "captions.srt").suffix or ".srt")
    try:
        from argostranslate import translate
        text = path.read_text(encoding="utf-8-sig")
        installed = translate.get_installed_languages()
        source_lang = next((x for x in installed if x.code == "en"), None)
        target_lang = next((x for x in installed if x.code == target_language), None)
        if not source_lang or not target_lang:
            raise HTTPException(400, f"Argos language package missing. Install English → {target_language} first.")
        translation = source_lang.get_translation(target_lang)
        # Translate only subtitle text lines, preserving sequence numbers and timecodes.
        result = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.isdigit() or "-->" in stripped or stripped.startswith(("WEBVTT", "NOTE")):
                result.append(line)
            else:
                result.append(translation.translate(line))
        return {"subtitle": "\n".join(result), "filename": f"translated-{path.stem}.srt", "message": "Translation complete."}
    finally:
        path.unlink(missing_ok=True)

@app.post("/api/ocr")
async def video_ocr(file: UploadFile = File(...), interval: int = Form(2)):
    path = save_upload(file, Path(file.filename or "video.mp4").suffix or ".mp4")
    frames_dir = Path(tempfile.mkdtemp(prefix="subtitle-ocr-"))
    try:
        from paddleocr import PaddleOCR
        every = max(1, min(int(interval), 10))
        subprocess.run(["ffmpeg", "-y", "-i", str(path), "-vf", f"fps=1/{every}", str(frames_dir / "frame-%05d.jpg")],
                       capture_output=True, check=True)
        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        found = []
        for frame in sorted(frames_dir.glob("*.jpg")):
            results = ocr.ocr(str(frame), cls=True)
            for group in results or []:
                for item in group or []:
                    if item and len(item) > 1:
                        found.append(item[1][0])
        unique = list(dict.fromkeys(found))
        return {"subtitle": "\n".join(unique), "message": f"Detected {len(unique)} unique text line(s).", "filename": "ocr-text.txt"}
    except FileNotFoundError:
        raise HTTPException(500, "FFmpeg must be installed on the backend host.")
    finally:
        path.unlink(missing_ok=True)
        for frame in frames_dir.glob("*"):
            frame.unlink(missing_ok=True)
        frames_dir.rmdir()

@app.post("/api/burn")
async def burn_subtitles(file: UploadFile = File(...), subtitle_file: UploadFile = File(...), position: str = Form("bottom")):
    video = save_upload(file, Path(file.filename or "video.mp4").suffix or ".mp4")
    subtitle = save_upload(subtitle_file, Path(subtitle_file.filename or "captions.srt").suffix or ".srt")
    output = video.with_name(video.stem + "-subtitled.mp4")
    try:
        safe_position = "top" if position == "top" else "bottom"
        force_style = "Alignment=6" if safe_position == "top" else "Alignment=2"
        subprocess.run(["ffmpeg", "-y", "-i", str(video), "-vf",
                        f"subtitles={subtitle.as_posix()}:force_style='{force_style}'",
                        "-c:a", "copy", str(output)], capture_output=True, check=True)
        # Return a path for a later download endpoint; production should stream or store this securely.
        return {"message": "Video created on the backend host.", "subtitle": f"Output saved at {output}", "filename": output.name}
    except FileNotFoundError:
        raise HTTPException(500, "FFmpeg must be installed on the backend host.")
    except subprocess.CalledProcessError as exc:
        raise HTTPException(400, exc.stderr.decode(errors="ignore")[-1200:] if exc.stderr else "FFmpeg could not burn subtitles.")
    finally:
        video.unlink(missing_ok=True)
        subtitle.unlink(missing_ok=True)
