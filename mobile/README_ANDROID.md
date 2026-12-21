# Panduan Build Aplikasi Android (`.apk` & `.aab` Play Store)

Karena backend (`FastAPI` + `yt-dlp` + `ffmpeg`) membutuhkan server dengan **HTTPS**, langkahnya terbagi menjadi 3 tahap:

## Tahap 1 — Deploy Backend Docker ke Server HTTPS
Pilihan gratis/murah yang mendukung `Dockerfile`:
- **Render.com**: Hubungkan repo GitHub proyek ini, Render akan otomatis membaca `render.yaml` dan `Dockerfile` di root. Anda akan mendapat URL HTTPS seperti `https://pinterest-video-downloader.onrender.com`.
- **Railway.app** atau **Fly.io** atau **VPS sendiri** (dengan Nginx + Let's Encrypt).

Pastikan endpoint `https://<DOMAIN-ANDA>/api/health` mengembalikan `{"status":"ok"}`.

## Tahap 2 — Hubungkan Frontend Mobile ke Backend HTTPS
Tambahkan `<script>window.API_BASE_URL = "https://<DOMAIN-ANDA>";</script>` tepat sebelum `<script src="/static/app.js"></script>` di `mobile/www/index.html` setelah menjalankan `npm run sync:web`.

## Tahap 3 — Build `.apk` / `.aab` dengan Capacitor
Di komputer yang sudah terinstall **Node.js (v18+)** dan **Android Studio**:

```bash
cd mobile
npm install
npm run sync:web
npm run android:add
npm run android:sync
npm run android:open
```

Di dalam **Android Studio**:
1. Ganti `appId` di `mobile/capacitor.config.json` (misalnya `com.namakamu.pindl`) jika akan diunggah ke Play Store.
2. Untuk **install langsung di HP**: pilih **Build > Build Bundle(s) / APK(s) > Build APK(s)**.
3. Untuk **Google Play Store**: pilih **Build > Generate Signed Bundle / APK > Android App Bundle (`.aab`)**.

## Catatan PWA (Tanpa Play Store)
Setelah backend di-deploy dengan HTTPS, buka URL tersebut di Chrome HP lalu pilih **Tambahkan ke Layar Utama (Install App)**. Aplikasi akan terpasang langsung sebagai **PWA** tanpa perlu build `.apk`.
