from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import uuid
import zipfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

APP_VERSION = "0.2.0"
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_BYTES", str(500 * 1024 * 1024)))
OUTPUTS: dict[str, Path] = {}
TEMP_ROOT = Path(tempfile.gettempdir()) / "ai-subtitle-studio"
TEMP_ROOT.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AI Subtitle Studio API", version=APP_VERSION)

allowed_origins = [x.strip() for x in os.getenv("CORS_ORIGINS", "*").split(",") if x.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins or ["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

def require_binary(name: str) -> str:
    binary = shutil.which(name)
    if not binary:
        raise HTTPException(503, f"{name} is not installed on the backend host.")
    return binary

def safe_suffix(filename: str | None, fallback: str) -> str:
    suffix = Path(filename or "").suffix.lower()
    if not suffix or len(suffix) > 10 or not suffix[1:].isalnum():
        return fallback
    return suffix

async def save_upload(upload: UploadFile, job_dir: Path, fallback: str) -> Path:
    suffix = safe_suffix(upload.filename, fallback)
    target = job_dir / f"input{suffix}"
    size = 0
    try:
        with target.open("wb") as out:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > MAX_UPLOAD_BYTES:
                    raise HTTPException(413, f"File is too large. Maximum upload size is {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
                out.write(chunk)
    finally:
        await upload.close()
    if size == 0:
        target.unlink(missing_ok=True)
        raise HTTPException(400, "The uploaded file is empty.")
    return target

def new_job() -> Path:
    path = TEMP_ROOT / uuid.uuid4().hex
    path.mkdir(parents=True, exist_ok=False)
    return path

def cleanup_job(path: Path) -> None:
    shutil.rmtree(path, ignore_errors=True)

def register_output(path: Path) -> str:
    token = uuid.uuid4().hex
    OUTPUTS[token] = path
    return token

def srt_time(seconds: float) -> str:
    total_ms = max(0, int(seconds * 1000))
    hours, total_ms = divmod(total_ms, 3_600_000)
    minutes, total_ms = divmod(total_ms, 60_000)
    secs, millis = divmod(total_ms, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"

def run_process(args: list[str], error_message: str) -> subprocess.CompletedProcess:
    try:
        result = subprocess.run(args, capture_output=True, text=True, check=True)
        return result
    except FileNotFoundError as exc:
        raise HTTPException(503, "FFmpeg and ffprobe must be installed on the backend host.") from exc
    except subprocess.CalledProcessError as exc:
        detail = (exc.stderr or exc.stdout or error_message)[-1800:]
        raise HTTPException(400, detail or error_message) from exc

@app.get("/")
def root():
    return {"name": "AI Subtitle Studio API", "version": APP_VERSION, "docs": "/docs"}

@app.get("/health")
def health():
    return {"status": "ok", "service": "AI Subtitle Studio", "version": APP_VERSION}

@app.get("/api/download/{token}")
def download_output(token: str):
    path = OUTPUTS.pop(token, None)
    if not path or not path.is_file():
        raise HTTPException(404, "This output has expired or was already downloaded. Please run the task again.")
    return FileResponse(
        path,
        filename=path.name,
        media_type="application/octet-stream",
        background=BackgroundTask(cleanup_job, path.parent),
    )

@app.post("/api/reader/extract")
async def extract_subtitles(file: UploadFile = File(...), format: str = Form("srt")):
    job = new_job()
    try:
        video = await save_upload(file, job, ".mp4")
        ffprobe = require_binary("ffprobe")
        ffmpeg = require_binary("ffmpeg")
        probe = run_process(
            [ffprobe, "-v", "error", "-select_streams", "s",
             "-show_entries", "stream=index,codec_name:stream_tags=language",
             "-of", "json", str(video)],
            "Could not inspect subtitle streams.",
        )
        streams = json.loads(probe.stdout).get("streams", [])
        if not streams:
            raise HTTPException(404, "No embedded subtitle tracks were found in this video.")
        extension = "vtt" if format.lower() == "vtt" else "srt"
        extracted: list[dict[str, Any]] = []
        for local_index, stream in enumerate(streams):
            output = job / f"subtitle-track-{local_index + 1}.{extension}"
            run_process(
                [ffmpeg, "-y", "-i", str(video), "-map", f"0:s:{local_index}", str(output)],
                "Could not extract this subtitle track.",
            )
            extracted.append({
                "track": local_index + 1,
                "codec": stream.get("codec_name", "unknown"),
                "language": stream.get("tags", {}).get("language", "und"),
                "file": output,
            })
        if len(extracted) == 1:
            output_path = extracted[0]["file"]
        else:
            output_path = job / f"extracted-subtitles-{extension}.zip"
            with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
                for item in extracted:
                    archive.write(item["file"], item["file"].name)
        token = register_output(output_path)
        # Job folder is removed by download response after file is served.
        return {
            "message": f"Extracted {len(extracted)} subtitle track(s).",
            "tracks": [{k: v for k, v in item.items() if k != "file"} for item in extracted],
            "download_url": f"/api/download/{token}",
            "filename": output_path.name,
        }
    except Exception:
        if not any(p.parent == job for p in OUTPUTS.values()):
            cleanup_job(job)
        raise

@app.post("/api/generator")
async def generate_subtitles(
    file: UploadFile = File(...),
    language: str = Form("auto"),
    model: str = Form("small"),
):
    job = new_job()
    try:
        media = await save_upload(file, job, ".mp4")
        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise HTTPException(503, "Faster-Whisper is not installed. Install backend/requirements.txt.") from exc
        selected = model if model in {"tiny", "base", "small", "medium", "large-v3"} else "small"
        compute_type = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
        whisper = WhisperModel(selected, device=os.getenv("WHISPER_DEVICE", "cpu"), compute_type=compute_type)
        lang = None if language == "auto" else language
        segments, info = whisper.transcribe(str(media), language=lang, vad_filter=True, beam_size=5)
        rows = []
        for index, segment in enumerate(segments, 1):
            text = segment.text.strip()
            if text:
                rows.append(f"{index}\n{srt_time(segment.start)} --> {srt_time(segment.end)}\n{text}\n")
        if not rows:
            raise HTTPException(422, "No speech was detected in this media file.")
        output = job / "generated-subtitles.srt"
        output.write_text("\n".join(rows), encoding="utf-8-sig")
        token = register_output(output)
        return {
            "message": f"Transcription complete. Detected language: {info.language}.",
            "language": info.language,
            "segments": len(rows),
            "download_url": f"/api/download/{token}",
            "filename": output.name,
        }
    except Exception:
        if not any(p.parent == job for p in OUTPUTS.values()):
            cleanup_job(job)
        raise

def get_argos_translation(source_code: str, target_code: str):
    try:
        import argostranslate.package
        import argostranslate.translate
    except ImportError as exc:
        raise HTTPException(503, "Argos Translate is not installed. Install backend/requirements.txt.") from exc
    installed = argostranslate.translate.get_installed_languages()
    source = next((language for language in installed if language.code == source_code), None)
    target = next((language for language in installed if language.code == target_code), None)
    if source and target:
        try:
            return source.get_translation(target)
        except Exception:
            pass
    # Download and install a matching open-source language package automatically.
    try:
        argostranslate.package.update_package_index()
        available = argostranslate.package.get_available_packages()
        package = next((p for p in available if p.from_code == source_code and p.to_code == target_code), None)
        if package is None:
            raise HTTPException(400, f"No Argos language package is currently available for {source_code} → {target_code}.")
        package_path = package.download()
        argostranslate.package.install_from_path(package_path)
        installed = argostranslate.translate.get_installed_languages()
        source = next(language for language in installed if language.code == source_code)
        target = next(language for language in installed if language.code == target_code)
        return source.get_translation(target)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(503, f"Could not download the {source_code} → {target_code} translation model: {exc}") from exc

@app.post("/api/translate")
async def translate_subtitles(
    file: UploadFile = File(...),
    source_language: str = Form("en"),
    target_language: str = Form("km"),
):
    job = new_job()
    try:
        subtitle = await save_upload(file, job, ".srt")
        if source_language == target_language:
            raise HTTPException(400, "Source and target languages must be different.")
        translation = get_argos_translation(source_language, target_language)
        text = subtitle.read_text(encoding="utf-8-sig")
        translated_lines = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.isdigit() or "-->" in stripped or stripped.startswith(("WEBVTT", "NOTE")):
                translated_lines.append(line)
            else:
                translated_lines.append(translation.translate(line))
        extension = ".vtt" if subtitle.suffix.lower() == ".vtt" else ".srt"
        output = job / f"translated-subtitles{extension}"
        output.write_text("\n".join(translated_lines) + "\n", encoding="utf-8-sig")
        token = register_output(output)
        return {
            "message": f"Translation complete ({source_language} → {target_language}).",
            "download_url": f"/api/download/{token}",
            "filename": output.name,
        }
    except Exception:
        if not any(p.parent == job for p in OUTPUTS.values()):
            cleanup_job(job)
        raise

@app.post("/api/ocr")
async def video_ocr(file: UploadFile = File(...), interval: int = Form(2)):
    job = new_job()
    try:
        video = await save_upload(file, job, ".mp4")
        ffmpeg = require_binary("ffmpeg")
        try:
            from paddleocr import PaddleOCR
        except ImportError as exc:
            raise HTTPException(503, "PaddleOCR is not installed. Install backend/requirements.txt.") from exc
        every = max(1, min(int(interval), 10))
        frames_dir = job / "frames"
        frames_dir.mkdir()
        run_process(
            [ffmpeg, "-y", "-i", str(video), "-vf", f"fps=1/{every}", str(frames_dir / "frame-%05d.jpg")],
            "Could not extract video frames for OCR.",
        )
        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        entries: list[tuple[float, str]] = []
        for index, frame in enumerate(sorted(frames_dir.glob("*.jpg"))):
            timestamp = index * every
            results = ocr.ocr(str(frame), cls=True)
            frame_lines = []
            for group in results or []:
                for item in group or []:
                    if item and len(item) > 1 and item[1][0].strip():
                        frame_lines.append(item[1][0].strip())
            line = " ".join(frame_lines)
            if line and (not entries or entries[-1][1] != line):
                entries.append((float(timestamp), line))
        if not entries:
            raise HTTPException(422, "OCR could not detect readable text in the sampled video frames.")
        rows = []
        for index, (start, text) in enumerate(entries, 1):
            end = entries[index][0] if index < len(entries) else start + every
            rows.append(f"{index}\n{srt_time(start)} --> {srt_time(max(start + 0.5, end))}\n{text}\n")
        output = job / "ocr-subtitles.srt"
        output.write_text("\n".join(rows), encoding="utf-8-sig")
        token = register_output(output)
        return {
            "message": f"OCR detected {len(entries)} subtitle segment(s). Timing is estimated from sampled frames.",
            "segments": len(entries),
            "download_url": f"/api/download/{token}",
            "filename": output.name,
        }
    except Exception:
        if not any(p.parent == job for p in OUTPUTS.values()):
            cleanup_job(job)
        raise

@app.post("/api/burn")
async def burn_subtitles(
    file: UploadFile = File(...),
    subtitle_file: UploadFile = File(...),
    position: str = Form("bottom"),
):
    job = new_job()
    try:
        video = await save_upload(file, job, ".mp4")
        subtitle = await save_upload(subtitle_file, job, ".srt")
        ffmpeg = require_binary("ffmpeg")
        output = job / "video-with-subtitles.mp4"
        alignment = "6" if position == "top" else "2"
        # Keep the subtitle path generated by this server, not user input, and escape it for FFmpeg.
        escaped_subtitle = str(subtitle.resolve()).replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
        video_filter = f"subtitles='{escaped_subtitle}':force_style='Alignment={alignment},Outline=2,Shadow=1'"
        run_process(
            [ffmpeg, "-y", "-i", str(video), "-vf", video_filter, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "128k", str(output)],
            "FFmpeg could not burn subtitles into this video.",
        )
        token = register_output(output)
        return {
            "message": "Subtitle rendering completed. Download the new MP4 video.",
            "download_url": f"/api/download/{token}",
            "filename": output.name,
        }
    except Exception:
        if not any(p.parent == job for p in OUTPUTS.values()):
            cleanup_job(job)
        raise
