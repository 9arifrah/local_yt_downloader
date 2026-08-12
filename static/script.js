/* ---------- Elemen: sumber ---------- */
const sourceTabs = document.getElementById("source-tabs");
const youtubeSection = document.getElementById("youtube-section");
const uploadSection = document.getElementById("upload-section");
const urlInput = document.getElementById("url-input");
const fileDrop = document.getElementById("file-drop");
const fileInput = document.getElementById("file-input");
const fileDropText = document.getElementById("file-drop-text");
const fileInfoHint = document.getElementById("file-info-hint");

/* ---------- Elemen: mode & opsi ---------- */
const modeToggle = document.getElementById("mode-toggle");
const modeAudioLabel = document.getElementById("mode-audio-label");
const modeVideoLabel = document.getElementById("mode-video-label");
const qualityField = document.getElementById("quality-field");
const qualitySelect = document.getElementById("quality-select");
const compressSelect = document.getElementById("compress-select");
const estimateBox = document.getElementById("estimate-box");
const estimateValue = document.getElementById("estimate-value");
const captureBtn = document.getElementById("capture-btn");
const captureBtnLabel = document.getElementById("capture-btn-label");
const errorMsg = document.getElementById("error-msg");

/* ---------- Elemen: status & hasil ---------- */
const reelSvg = document.getElementById("reel-svg");
const reelTape = document.getElementById("reel-tape");
const stateVal = document.getElementById("state-val");
const percentVal = document.getElementById("percent-val");
const speedVal = document.getElementById("speed-val");
const etaVal = document.getElementById("eta-val");
const vuFill = document.getElementById("vu-fill");

const resultBox = document.getElementById("result");
const resultTitle = document.getElementById("result-title");
const resultSize = document.getElementById("result-size");
const resultDownload = document.getElementById("result-download");

const TAPE_CIRCUMFERENCE = 439.8;
const AUDIO_BITRATE_KBPS = { none: 192, light: 128, medium: 96, strong: 64 };
const VIDEO_REDUCTION_FACTOR = { none: 1.0, light: 0.65, medium: 0.40, strong: 0.20 };

let currentMode = "audio";
let currentSource = "youtube";
let selectedFile = null;
let pollTimer = null;
let estimateToken = 0;

/* ---------- Util ---------- */
function isYoutubeUrl(value) {
  return value.includes("youtube.com") || value.includes("youtu.be");
}

function debounce(fn, delay) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), delay);
  };
}

function humanSizeJS(bytes) {
  if (!bytes || bytes <= 0) return "—";
  const units = ["B", "KB", "MB", "GB"];
  let i = 0;
  while (bytes >= 1024 && i < units.length - 1) {
    bytes /= 1024;
    i++;
  }
  return `${bytes.toFixed(1)} ${units[i]}`;
}

function formatDurationJS(seconds) {
  if (!seconds) return "—";
  seconds = Math.round(seconds);
  const h = Math.floor(seconds / 3600);
  const m = Math.floor((seconds % 3600) / 60);
  const s = seconds % 60;
  if (h) return `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`;
  return `${m}:${String(s).padStart(2, "0")}`;
}

function getMediaDuration(file) {
  return new Promise((resolve) => {
    const isAudio = file.type.startsWith("audio");
    const mediaEl = document.createElement(isAudio ? "audio" : "video");
    const objectUrl = URL.createObjectURL(file);
    mediaEl.preload = "metadata";
    mediaEl.onloadedmetadata = () => {
      resolve(mediaEl.duration || 0);
      URL.revokeObjectURL(objectUrl);
    };
    mediaEl.onerror = () => {
      resolve(0);
      URL.revokeObjectURL(objectUrl);
    };
    mediaEl.src = objectUrl;
  });
}

function setError(msg) {
  if (!msg) {
    errorMsg.hidden = true;
    errorMsg.textContent = "";
    return;
  }
  errorMsg.hidden = false;
  errorMsg.textContent = msg;
}

function resetReadout() {
  stateVal.textContent = "standby";
  percentVal.textContent = "0%";
  speedVal.textContent = "—";
  etaVal.textContent = "—";
  vuFill.style.width = "0%";
  reelTape.style.strokeDashoffset = TAPE_CIRCUMFERENCE;
  reelSvg.classList.remove("spinning");
  resultBox.hidden = true;
  resultSize.hidden = true;
}

function updateReadout(job) {
  const stateLabels = {
    queued: "menunggu antrian",
    starting: "memulai",
    downloading: "mengunduh",
    processing: "memproses",
    compressing: "mengompres",
    done: "selesai",
    error: "gagal",
  };
  stateVal.textContent = stateLabels[job.state] || job.state || "—";

  const pct = typeof job.percent === "number" ? job.percent : 0;
  percentVal.textContent = `${pct.toFixed(1)}%`;
  vuFill.style.width = `${Math.min(pct, 100)}%`;
  reelTape.style.strokeDashoffset = TAPE_CIRCUMFERENCE * (1 - Math.min(pct, 100) / 100);

  speedVal.textContent = job.speed || "—";
  etaVal.textContent = job.eta || "—";

  if (["downloading", "starting", "processing", "compressing"].includes(job.state)) {
    reelSvg.classList.add("spinning");
  } else {
    reelSvg.classList.remove("spinning");
  }
}

function updateQualityFieldVisibility() {
  qualityField.classList.toggle("hidden-field", currentMode === "audio" || currentSource === "upload");
}

function updateModeLabels() {
  if (currentSource === "upload") {
    modeAudioLabel.textContent = "Audio (ekstrak/kompres)";
    modeVideoLabel.textContent = "Video (kompres)";
  } else {
    modeAudioLabel.textContent = "Audio saja";
    modeVideoLabel.textContent = "Video + Audio";
  }
}

/* ---------- Estimasi: YouTube ---------- */
async function fetchYoutubeEstimate() {
  const url = urlInput.value.trim();

  if (!url || !isYoutubeUrl(url)) {
    estimateBox.hidden = true;
    return;
  }

  const token = ++estimateToken;
  estimateBox.hidden = false;
  estimateValue.textContent = "menghitung...";
  estimateValue.classList.add("loading");

  try {
    const res = await fetch("/api/estimate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        mode: currentMode,
        quality: qualitySelect.value,
        compress: compressSelect.value,
      }),
    });
    const data = await res.json();

    if (token !== estimateToken) return;

    if (!res.ok) {
      estimateValue.textContent = "tidak bisa dihitung";
      return;
    }

    estimateValue.classList.remove("loading");
    estimateValue.textContent = `≈ ${data.estimated_size_h} (durasi ${data.duration_h})`;
  } catch (err) {
    if (token !== estimateToken) return;
    estimateValue.textContent = "tidak bisa dihitung";
  }
}

/* ---------- Estimasi: Upload ---------- */
async function updateUploadEstimate() {
  if (!selectedFile) {
    estimateBox.hidden = true;
    return;
  }

  const token = ++estimateToken;
  estimateBox.hidden = false;
  estimateValue.textContent = "menghitung...";
  estimateValue.classList.add("loading");

  const duration = await getMediaDuration(selectedFile);
  if (token !== estimateToken) return;

  let estimatedBytes;
  if (currentMode === "audio") {
    const kbps = AUDIO_BITRATE_KBPS[compressSelect.value] ?? 192;
    estimatedBytes = (kbps * 1000 / 8) * duration;
  } else {
    const originalKbps = duration > 0 ? (selectedFile.size * 8) / duration / 1000 : 2500;
    const factor = VIDEO_REDUCTION_FACTOR[compressSelect.value] ?? 1;
    estimatedBytes = (originalKbps * factor * 1000 / 8) * duration;
  }

  estimateValue.classList.remove("loading");
  estimateValue.textContent = duration > 0
    ? `≈ ${humanSizeJS(estimatedBytes)} (durasi ${formatDurationJS(duration)})`
    : `≈ ${humanSizeJS(estimatedBytes)}`;
}

function refreshEstimate() {
  if (currentSource === "youtube") {
    fetchYoutubeEstimate();
  } else {
    updateUploadEstimate();
  }
}

const scheduleUrlEstimate = debounce(fetchYoutubeEstimate, 700);

/* ---------- Event: sumber & input ---------- */
sourceTabs.addEventListener("click", (e) => {
  const btn = e.target.closest(".source-tab");
  if (!btn) return;
  currentSource = btn.dataset.source;

  [...sourceTabs.children].forEach((b) => b.classList.toggle("active", b === btn));
  youtubeSection.hidden = currentSource !== "youtube";
  uploadSection.hidden = currentSource !== "upload";
  captureBtnLabel.textContent = currentSource === "youtube" ? "MULAI REKAM" : "MULAI PROSES";

  updateModeLabels();
  updateQualityFieldVisibility();
  setError(null);
  refreshEstimate();
});

urlInput.addEventListener("input", scheduleUrlEstimate);

fileDrop.addEventListener("click", () => fileInput.click());
fileDrop.addEventListener("dragover", (e) => {
  e.preventDefault();
  fileDrop.classList.add("dragover");
});
fileDrop.addEventListener("dragleave", () => fileDrop.classList.remove("dragover"));
fileDrop.addEventListener("drop", (e) => {
  e.preventDefault();
  fileDrop.classList.remove("dragover");
  if (e.dataTransfer.files.length) {
    fileInput.files = e.dataTransfer.files;
    fileInput.dispatchEvent(new Event("change"));
  }
});

fileInput.addEventListener("change", () => {
  const file = fileInput.files[0];
  if (!file) {
    selectedFile = null;
    fileDropText.textContent = "Klik untuk pilih file, atau tarik file ke sini";
    fileInfoHint.textContent = "";
    estimateBox.hidden = true;
    return;
  }
  selectedFile = file;
  fileDropText.textContent = file.name;
  fileInfoHint.textContent = `Ukuran asli: ${humanSizeJS(file.size)}`;
  updateUploadEstimate();
});

qualitySelect.addEventListener("change", refreshEstimate);
compressSelect.addEventListener("change", refreshEstimate);

modeToggle.addEventListener("click", (e) => {
  const btn = e.target.closest(".mode-btn");
  if (!btn) return;
  currentMode = btn.dataset.mode;
  [...modeToggle.children].forEach((b) => b.classList.toggle("active", b === btn));
  updateQualityFieldVisibility();
  refreshEstimate();
});

/* ---------- Polling status job ---------- */
async function pollStatus(jobId) {
  try {
    const res = await fetch(`/api/status/${jobId}`);
    const job = await res.json();

    if (!res.ok) {
      setError(job.error || "Terjadi kesalahan saat memeriksa status.");
      stopPolling();
      captureBtn.disabled = false;
      return;
    }

    updateReadout(job);

    if (job.state === "done") {
      stopPolling();
      captureBtn.disabled = false;
      resultBox.hidden = false;
      resultTitle.textContent = job.title || job.filename;
      resultDownload.href = `/api/file/${jobId}`;
      resultDownload.setAttribute("download", job.filename || "");

      if (job.original_size_h && job.final_size_h) {
        const saved = job.original_size > 0
          ? Math.round((1 - job.final_size / job.original_size) * 100)
          : 0;
        resultSize.hidden = false;
        resultSize.textContent = saved > 0
          ? `${job.original_size_h} → ${job.final_size_h} (hemat ${saved}%)`
          : `Ukuran file: ${job.final_size_h}`;
      } else {
        resultSize.hidden = true;
      }
    } else if (job.state === "error") {
      stopPolling();
      captureBtn.disabled = false;
      setError(job.error || "Gagal memproses file.");
    }
  } catch (err) {
    setError("Tidak bisa terhubung ke server lokal.");
    stopPolling();
    captureBtn.disabled = false;
  }
}

function stopPolling() {
  if (pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

/* ---------- Mulai proses: YouTube ---------- */
async function startYoutubeJob() {
  const url = urlInput.value.trim();
  if (!url) {
    setError("Masukkan tautan YouTube terlebih dahulu.");
    return;
  }

  resetReadout();
  captureBtn.disabled = true;
  estimateBox.hidden = true;
  stateVal.textContent = "mengirim permintaan...";

  try {
    const res = await fetch("/api/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        url,
        mode: currentMode,
        quality: qualitySelect.value,
        compress: compressSelect.value,
      }),
    });
    const data = await res.json();

    if (!res.ok) {
      setError(data.error || "Gagal memulai proses download.");
      captureBtn.disabled = false;
      return;
    }

    pollTimer = setInterval(() => pollStatus(data.job_id), 800);
  } catch (err) {
    setError("Tidak bisa terhubung ke server lokal. Pastikan app.py sedang berjalan.");
    captureBtn.disabled = false;
  }
}

/* ---------- Mulai proses: Upload ---------- */
async function startUploadJob() {
  if (!selectedFile) {
    setError("Pilih file audio/video terlebih dahulu.");
    return;
  }

  resetReadout();
  captureBtn.disabled = true;
  estimateBox.hidden = true;
  stateVal.textContent = "mengunggah file...";

  const formData = new FormData();
  formData.append("file", selectedFile);
  formData.append("mode", currentMode);
  formData.append("compress", compressSelect.value);

  try {
    const res = await fetch("/api/upload", { method: "POST", body: formData });
    const data = await res.json();

    if (!res.ok) {
      setError(data.error || "Gagal memulai proses.");
      captureBtn.disabled = false;
      return;
    }

    pollTimer = setInterval(() => pollStatus(data.job_id), 800);
  } catch (err) {
    setError("Tidak bisa terhubung ke server lokal. Pastikan app.py sedang berjalan.");
    captureBtn.disabled = false;
  }
}

captureBtn.addEventListener("click", () => {
  setError(null);
  if (currentSource === "youtube") {
    startYoutubeJob();
  } else {
    startUploadJob();
  }
});

/* ---------- Inisialisasi tampilan awal ---------- */
updateQualityFieldVisibility();
updateModeLabels();
