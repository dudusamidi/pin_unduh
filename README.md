# Pinterest Video Downloader (Docker Web App)

Aplikasi web berbasis FastAPI + `yt-dlp` + `ffmpeg` yang berjalan di dalam Docker untuk melihat preview dan mengunduh video dari link Pinterest (`pinterest.com/pin/...` atau `pin.it/...`) dalam format MP4.

## Menjalankan dengan Docker Compose

```bash
docker compose up -d --build
```

Setelah container berjalan, buka browser dan akses:

```
http://localhost:8080
```

Untuk menghentikan aplikasi:

```bash
docker compose down
```

## Menjalankan Test (Opsional)

```bash
pytest
```
