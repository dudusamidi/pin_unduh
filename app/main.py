import asyncio
import re
import shutil
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yt_dlp
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="Pinterest Video Downloader", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

PINTEREST_HOST_RE = re.compile(
    r"^(?:[a-z0-9-]+\.)*pinterest\.[a-z.]+$|^pin\.it$",
    re.IGNORECASE,
)


class VideoInfoRequest(BaseModel):
    url: str


class VideoFormat(BaseModel):
    format_id: str
    resolution: str
    ext: str
    filesize_mb: float | None = None


class VideoInfoResponse(BaseModel):
    title: str
    thumbnail: str | None = None
    duration: float | None = None
    uploader: str | None = None
    webpage_url: str
    formats: list[VideoFormat]


def validate_pinterest_url(raw_url: str) -> str:
    """Validate that the provided string is an HTTP(S) Pinterest or pin.it URL."""
    url = raw_url.strip()
    if not url:
        raise HTTPException(status_code=400, detail="Link Pinterest tidak boleh kosong.")

    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise HTTPException(
            status_code=400,
            detail="Format link tidak valid. Gunakan link http:// atau https://.",
        )

    host = parsed.hostname or ""
    if not PINTEREST_HOST_RE.match(host):
        raise HTTPException(
            status_code=400,
            detail="Link harus berasal dari Pinterest (pinterest.com atau pin.it).",
        )

    return url


def sanitize_filename(name: str) -> str:
    """Return a filesystem-safe ASCII filename stem."""
    cleaned = re.sub(r"[^\w\s-]", "", name, flags=re.ASCII).strip()
    cleaned = re.sub(r"[-\s]+", "_", cleaned)
    return (cleaned[:80] or "pinterest_video")


def _extract_info_sync(url: str) -> dict[str, Any]:
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        if not info:
            raise ValueError("Tidak ada informasi video yang ditemukan.")
        return info


def _download_video_sync(url: str, output_dir: Path, format_id: str | None) -> Path:
    fmt = (
        f"{format_id}+bestaudio/{format_id}/bestvideo+bestaudio/best"
        if format_id and format_id != "best"
        else "bestvideo[ext=mp4]+bestaudio/bestvideo+bestaudio/best"
    )
    outtmpl = str(output_dir / "%(title).80s.%(ext)s")
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": fmt,
        "merge_output_format": "mp4",
        "outtmpl": outtmpl,
        "restrictfilenames": True,
        "postprocessor_args": {
            "merger": ["-c:v", "copy", "-c:a", "aac", "-movflags", "+faststart"],
        },
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if not info:
            raise ValueError("Gagal mengunduh video.")
        downloaded = Path(ydl.prepare_filename(info))
        mp4_candidate = downloaded.with_suffix(".mp4")
        if mp4_candidate.exists():
            return mp4_candidate
        if downloaded.exists():
            return downloaded

    files = list(output_dir.iterdir())
    if not files:
        raise FileNotFoundError("File video tidak ditemukan setelah proses download.")
    return files[0]


def _build_formats(info: dict[str, Any]) -> list[VideoFormat]:
    seen: set[str] = set()
    formats: list[VideoFormat] = []

    for f in info.get("formats") or []:
        vcodec = f.get("vcodec")
        if vcodec == "none":
            continue
        height = f.get("height")
        width = f.get("width")
        resolution = f"{width}x{height}" if width and height else (f"{height}p" if height else "Unknown")
        ext = f.get("ext") or "mp4"
        key = f"{resolution}-{ext}"
        if key in seen:
            continue
        seen.add(key)

        size_bytes = f.get("filesize") or f.get("filesize_approx")
        size_mb = round(size_bytes / (1024 * 1024), 2) if size_bytes else None
        formats.append(
            VideoFormat(
                format_id=str(f.get("format_id") or "best"),
                resolution=resolution,
                ext=ext,
                filesize_mb=size_mb,
            )
        )

    return formats


@app.get("/", response_class=HTMLResponse)
async def index() -> HTMLResponse:
    """Serve the web UI."""
    html_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


@app.get("/manifest.json")
async def manifest() -> FileResponse:
    """Serve PWA manifest from root scope."""
    return FileResponse(STATIC_DIR / "manifest.json", media_type="application/manifest+json")


@app.get("/sw.js")
async def service_worker() -> FileResponse:
    """Serve service worker from root scope."""
    return FileResponse(STATIC_DIR / "sw.js", media_type="application/javascript")


@app.get("/api/health")
async def health() -> dict[str, str]:
    """Health check endpoint."""
    return {"status": "ok"}


@app.post("/api/info", response_model=VideoInfoResponse)
async def get_video_info(payload: VideoInfoRequest) -> VideoInfoResponse:
    """Fetch metadata and available video formats for a Pinterest link."""
    url = validate_pinterest_url(payload.url)
    try:
        info = await asyncio.to_thread(_extract_info_sync, url)
    except yt_dlp.utils.DownloadError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Video tidak ditemukan atau pin hanya berisi gambar: {exc}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Gagal memproses link Pinterest: {exc}",
        ) from exc

    formats = _build_formats(info)
    if not formats and not info.get("url"):
        raise HTTPException(
            status_code=400,
            detail="Pin ini tidak memiliki stream video yang dapat diunduh.",
        )

    return VideoInfoResponse(
        title=info.get("title") or "Pinterest Video",
        thumbnail=info.get("thumbnail"),
        duration=info.get("duration"),
        uploader=info.get("uploader"),
        webpage_url=info.get("webpage_url") or url,
        formats=formats,
    )


@app.get("/api/download")
async def download_video(
    background_tasks: BackgroundTasks,
    url: str = Query(..., description="Pinterest video URL"),
    format_id: str | None = Query(default=None, description="Optional format ID"),
) -> FileResponse:
    """Download a Pinterest video and stream it as an MP4 attachment."""
    valid_url = validate_pinterest_url(url)
    temp_dir = Path(tempfile.mkdtemp(prefix="pin_dl_"))

    try:
        file_path = await asyncio.to_thread(_download_video_sync, valid_url, temp_dir, format_id)
    except yt_dlp.utils.DownloadError as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(
            status_code=400,
            detail=f"Gagal mengunduh video Pinterest: {exc}",
        ) from exc
    except Exception as exc:
        shutil.rmtree(temp_dir, ignore_errors=True)
        raise HTTPException(
            status_code=500,
            detail=f"Terjadi kesalahan saat mengunduh video: {exc}",
        ) from exc

    background_tasks.add_task(shutil.rmtree, temp_dir, True)
    safe_name = sanitize_filename(file_path.stem) + file_path.suffix
    return FileResponse(
        path=file_path,
        media_type="video/mp4",
        filename=safe_name,
    )
