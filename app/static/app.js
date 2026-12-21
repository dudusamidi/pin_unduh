const API_BASE = (window.API_BASE_URL || "").replace(/\/$/, "");

const form = document.getElementById("url-form");
const urlInput = document.getElementById("pin-url");
const pasteBtn = document.getElementById("paste-btn");
const clearBtn = document.getElementById("clear-btn");
const fetchBtn = document.getElementById("fetch-btn");
const errorBox = document.getElementById("error-box");
const resultCard = document.getElementById("result-card");
const videoThumb = document.getElementById("video-thumb");
const videoPlayer = document.getElementById("video-player");
const videoTitle = document.getElementById("video-title");
const videoDetails = document.getElementById("video-details");
const formatSelect = document.getElementById("format-select");
const previewBtn = document.getElementById("preview-btn");
const downloadBtn = document.getElementById("download-btn");
const downloadStatus = document.getElementById("download-status");

let currentUrl = "";
let cachedKey = "";
let cachedBlobUrl = "";
let cachedFilename = "pinterest_video.mp4";

function setButtonLoading(button, isLoading, loadingText, defaultText) {
  const textEl = button.querySelector(".btn-text");
  const spinnerEl = button.querySelector(".spinner");
  button.disabled = isLoading;
  textEl.textContent = isLoading ? loadingText : defaultText;
  spinnerEl.classList.toggle("hidden", !isLoading);
}

function showError(message) {
  errorBox.textContent = message;
  errorBox.classList.remove("hidden");
}

function hideError() {
  errorBox.textContent = "";
  errorBox.classList.add("hidden");
}

function formatDuration(seconds) {
  if (!seconds && seconds !== 0) return null;
  const total = Math.round(seconds);
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${String(secs).padStart(2, "0")}`;
}

function resetPreviewCache() {
  videoPlayer.pause();
  videoPlayer.removeAttribute("src");
  videoPlayer.load();
  videoPlayer.classList.add("hidden");
  if (videoThumb.getAttribute("src")) {
    videoThumb.classList.remove("hidden");
  }
  if (cachedBlobUrl) {
    URL.revokeObjectURL(cachedBlobUrl);
    cachedBlobUrl = "";
  }
  cachedKey = "";
  cachedFilename = "pinterest_video.mp4";
}

function showVideoInPlayer(blobUrl) {
  videoThumb.classList.add("hidden");
  videoPlayer.src = blobUrl;
  videoPlayer.classList.remove("hidden");
  videoPlayer.play().catch(() => {
    // Autoplay may be blocked by browser policy; user can click play manually.
  });
}

async function fetchVideoBlob(url, formatId) {
  const key = `${url}::${formatId}`;
  if (cachedKey === key && cachedBlobUrl) {
    return { blobUrl: cachedBlobUrl, filename: cachedFilename };
  }

  const params = new URLSearchParams({
    url,
    format_id: formatId,
  });

  const response = await fetch(`${API_BASE}/api/download?${params.toString()}`);
  if (!response.ok) {
    let detail = "Gagal mengunduh video.";
    try {
      const errData = await response.json();
      detail = errData.detail || detail;
    } catch {
      // ignore JSON parse error
    }
    throw new Error(detail);
  }

  const blob = await response.blob();
  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="?([^";]+)"?/i);
  const filename = match ? match[1] : "pinterest_video.mp4";

  if (cachedBlobUrl) {
    URL.revokeObjectURL(cachedBlobUrl);
  }
  cachedKey = key;
  cachedBlobUrl = URL.createObjectURL(blob);
  cachedFilename = filename;

  return { blobUrl: cachedBlobUrl, filename: cachedFilename };
}

pasteBtn.addEventListener("click", async () => {
  try {
    const text = await navigator.clipboard.readText();
    if (text) {
      urlInput.value = text.trim();
      urlInput.focus();
    }
  } catch {
    showError("Izin clipboard ditolak browser. Silakan tempel link secara manual (Ctrl+V).");
  }
});

clearBtn.addEventListener("click", () => {
  urlInput.value = "";
  currentUrl = "";
  resetPreviewCache();
  hideError();
  resultCard.classList.add("hidden");
  downloadStatus.classList.add("hidden");
  urlInput.focus();
});

formatSelect.addEventListener("change", () => {
  resetPreviewCache();
  downloadStatus.classList.add("hidden");
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideError();
  downloadStatus.classList.add("hidden");
  resetPreviewCache();

  const url = urlInput.value.trim();
  if (!url) {
    showError("Masukkan link Pinterest terlebih dahulu.");
    return;
  }

  setButtonLoading(fetchBtn, true, "Memeriksa...", "Cek Video");
  resultCard.classList.add("hidden");

  try {
    const response = await fetch(`${API_BASE}/api/info`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Gagal mengambil informasi video.");
    }

    currentUrl = data.webpage_url || url;
    videoTitle.textContent = data.title || "Pinterest Video";
    videoThumb.src = data.thumbnail || "";
    videoThumb.classList.toggle("hidden", !data.thumbnail);

    const parts = [];
    if (data.uploader) parts.push(`Oleh: ${data.uploader}`);
    const dur = formatDuration(data.duration);
    if (dur) parts.push(`Durasi: ${dur}`);
    videoDetails.textContent = parts.join(" • ") || "Siap diunduh";

    formatSelect.innerHTML = "";
    const bestOption = document.createElement("option");
    bestOption.value = "best";
    bestOption.textContent = "Kualitas Terbaik (MP4 Otomatis)";
    formatSelect.appendChild(bestOption);

    for (const fmt of data.formats || []) {
      const opt = document.createElement("option");
      opt.value = fmt.format_id;
      const sizeText = fmt.filesize_mb ? ` (~${fmt.filesize_mb} MB)` : "";
      opt.textContent = `${fmt.resolution} (${fmt.ext.toUpperCase()})${sizeText}`;
      formatSelect.appendChild(opt);
    }

    resultCard.classList.remove("hidden");
  } catch (err) {
    showError(err.message || "Terjadi kesalahan saat memeriksa link.");
  } finally {
    setButtonLoading(fetchBtn, false, "Memeriksa...", "Cek Video");
  }
});

previewBtn.addEventListener("click", async () => {
  if (!currentUrl) return;
  hideError();
  downloadStatus.textContent = "Memuat preview video di browser...";
  downloadStatus.classList.remove("hidden");
  setButtonLoading(previewBtn, true, "Memuat...", "Putar Preview");
  downloadBtn.disabled = true;

  try {
    const formatId = formatSelect.value || "best";
    const { blobUrl } = await fetchVideoBlob(currentUrl, formatId);
    showVideoInPlayer(blobUrl);
    downloadStatus.textContent = "Preview siap diputar. Klik Download MP4 untuk menyimpan langsung.";
  } catch (err) {
    downloadStatus.classList.add("hidden");
    showError(err.message || "Gagal memuat preview video.");
  } finally {
    setButtonLoading(previewBtn, false, "Memuat...", "Putar Preview");
    downloadBtn.disabled = false;
  }
});

downloadBtn.addEventListener("click", async () => {
  if (!currentUrl) return;
  hideError();
  downloadStatus.textContent = "Sedang mengunduh dan memproses video di server...";
  downloadStatus.classList.remove("hidden");
  setButtonLoading(downloadBtn, true, "Mengunduh...", "Download MP4");
  previewBtn.disabled = true;

  try {
    const formatId = formatSelect.value || "best";
    const { blobUrl, filename } = await fetchVideoBlob(currentUrl, formatId);
    showVideoInPlayer(blobUrl);

    const link = document.createElement("a");
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();

    downloadStatus.textContent = `Download selesai: ${filename}`;
  } catch (err) {
    downloadStatus.classList.add("hidden");
    showError(err.message || "Gagal mengunduh video.");
  } finally {
    setButtonLoading(downloadBtn, false, "Mengunduh...", "Download MP4");
    previewBtn.disabled = false;
  }
});

if ("serviceWorker" in navigator && !window.Capacitor) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => {
      // Service worker registration failed silently
    });
  });
}
