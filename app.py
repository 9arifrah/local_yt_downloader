#!/usr/bin/env python3
"""
REEL — YouTube Downloader (Web)
================================
Backend Flask yang membungkus yt-dlp untuk download audio (MP3)
atau video+audio (MP4) dari YouTube, dengan progres real-time
yang ditampilkan di antarmuka web.

Cara menjalankan:
    pip install -r requirements.txt
    python app.py
Lalu buka: http://127.0.0.1:5000
"""

import os
import re
import uuid
import shutil
import subprocess
import threading
from flask import Flask, render_template, request, jsonify, send_from_directory

try:
    import yt_dlp
except ImportError:
    raise SystemExit(
        "Library 'yt-dlp' belum terinstal.\nJalankan: pip install -r requirements.txt"
    )

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
os.makedirs(DOWNLOAD_DIR, exist_ok=True)

# Level kompresi -> parameter ffmpeg
AUDIO_BITRATE = {
    "none": "192",
    "light": "128",
    "medium": "96",
    "strong": "64",
}
VIDEO_CRF = {
    "light": "23",
    "medium": "28",
    "strong": "32",
}
# Untuk kompresi "strong", turunkan juga resolusi maksimal agar hasil lebih kecil
VIDEO_SCALE = {
    "strong": "1280:-2",
}

# Perkiraan seberapa besar bitrate video menyusut relatif terhadap sumber asli
# untuk tiap level kompresi (angka kasar dari pengalaman encoding x264 veryfast).
VIDEO_REDUCTION_FACTOR = {
    "none": 1.0,
    "light": 0.65,
    "medium": 0.40,
    "strong": 0.20,
}


def human_size(num_bytes):
    if not num_bytes:
        return "—"
    for unit in ["B", "KB", "MB", "GB"]:
        if num_bytes < 1024:
            return f"{num_bytes:.1f} {unit}"
        num_bytes /= 1024
    return f"{num_bytes:.1f} TB"


def ffmpeg_available():
    return shutil.which("ffmpeg") is not None


def compress_video(input_path, output_path, level):
    """Kompres ulang file video pakai libx264 dengan CRF sesuai level."""
    crf = VIDEO_CRF.get(level, "28")
    cmd = [
        "ffmpeg", "-y",
        "-i", input_path,
        "-c:v", "libx264",
        "-crf", crf,
        "-preset", "veryfast",
        "-c:a", "aac",
        "-b:a", "128k",
    ]
    scale = VIDEO_SCALE.get(level)
    if scale:
        cmd += ["-vf", f"scale={scale}"]
    cmd.append(output_path)

    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg gagal mengompres video: {result.stderr[-500:]}")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024 * 1024  # batas upload 2 GB

ALLOWED_UPLOAD_EXT = {
    ".mp4", ".mkv", ".mov", ".avi", ".webm", ".flv",
    ".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg",
}

# Menyimpan status tiap job download di memori (cukup untuk pemakaian lokal/personal)
JOBS = {}
JOBS_LOCK = threading.Lock()


def set_job(job_id, **kwargs):
    with JOBS_LOCK:
        JOBS.setdefault(job_id, {}).update(kwargs)


def get_job(job_id):
    with JOBS_LOCK:
        return dict(JOBS.get(job_id, {}))


def sanitize_percent(raw):
    """Ubah string seperti '  45.2%' jadi float 45.2"""
    if not raw:
        return None
    match = re.search(r"([\d.]+)%", raw)
    return float(match.group(1)) if match else None


def make_progress_hook(job_id):
    def hook(d):
        status = d.get("status")
        if status == "downloading":
            percent = sanitize_percent(d.get("_percent_str"))
            set_job(
                job_id,
                state="downloading",
                percent=percent if percent is not None else get_job(job_id).get("percent", 0),
                speed=(d.get("_speed_str") or "").strip(),
                eta=(d.get("_eta_str") or "").strip(),
            )
        elif status == "finished":
            set_job(job_id, state="processing", percent=100)
    return hook


def format_duration(seconds):
    if not seconds:
        return "—"
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def estimate_size(url, mode, quality, compress):
    """Ambil metadata video (tanpa download) lalu perkirakan ukuran hasil akhir."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "skip_download": True,
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)

    duration = info.get("duration") or 0
    formats = info.get("formats") or []

    if mode == "audio":
        target_kbps = int(AUDIO_BITRATE.get(compress, "192"))
        estimated_bytes = target_kbps * 1000 / 8 * duration
    else:
        target_height = None if quality == "best" else int(quality)
        candidates = [f for f in formats if f.get("vcodec") not in (None, "none") and f.get("height")]

        source_kbps = 2500  # fallback kasar kalau data bitrate tidak tersedia
        if candidates:
            if target_height:
                candidates.sort(key=lambda f: abs((f.get("height") or 0) - target_height))
            else:
                candidates.sort(key=lambda f: -(f.get("height") or 0))
            best_match = candidates[0]
            source_kbps = (
                best_match.get("tbr")
                or ((best_match.get("vbr") or 0) + (best_match.get("abr") or 0))
                or source_kbps
            )

        factor = VIDEO_REDUCTION_FACTOR.get(compress, 1.0)
        estimated_kbps = source_kbps * factor
        estimated_bytes = estimated_kbps * 1000 / 8 * duration

    return {
        "duration": duration,
        "duration_h": format_duration(duration),
        "estimated_size": int(estimated_bytes),
        "estimated_size_h": human_size(estimated_bytes),
        "title": info.get("title", ""),
    }


def run_download(job_id, url, mode, quality, compress):
    out_dir = os.path.join(DOWNLOAD_DIR, job_id)
    os.makedirs(out_dir, exist_ok=True)

    compress = compress if compress in ("none", "light", "medium", "strong") else "none"

    if compress != "none" and not ffmpeg_available():
        set_job(
            job_id,
            state="error",
            error="ffmpeg tidak ditemukan di sistem, jadi kompresi tidak bisa dijalankan. "
                  "Install ffmpeg terlebih dahulu.",
        )
        return

    common_opts = {
        "outtmpl": os.path.join(out_dir, "%(title)s.%(ext)s"),
        "progress_hooks": [make_progress_hook(job_id)],
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }

    try:
        if mode == "audio":
            preferred_quality = AUDIO_BITRATE.get(compress, "192")
            opts = {
                **common_opts,
                "format": "bestaudio/best",
                "postprocessors": [
                    {
                        "key": "FFmpegExtractAudio",
                        "preferredcodec": "mp3",
                        "preferredquality": preferred_quality,
                    }
                ],
            }
        else:
            if quality and quality != "best":
                fmt = (
                    f"bestvideo[height<={quality}][ext=mp4]+bestaudio[ext=m4a]"
                    f"/best[height<={quality}][ext=mp4]/best"
                )
            else:
                fmt = "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best"
            opts = {
                **common_opts,
                "format": fmt,
                "merge_output_format": "mp4",
            }

        set_job(job_id, state="starting", percent=0)

        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
            if mode == "audio":
                base, _ = os.path.splitext(filename)
                filename = base + ".mp3"

        original_size = os.path.getsize(filename)

        # Audio: kompresi sudah dilakukan lewat preferredquality di atas.
        # Video: perlu langkah re-encode terpisah lewat ffmpeg.
        if mode == "video" and compress != "none":
            set_job(job_id, state="compressing", percent=100)
            base, _ = os.path.splitext(filename)
            compressed_path = base + "_compressed.mp4"
            compress_video(filename, compressed_path, compress)
            os.remove(filename)
            filename = compressed_path

        final_size = os.path.getsize(filename)
        final_name = os.path.basename(filename)
        set_job(
            job_id,
            state="done",
            percent=100,
            filename=final_name,
            title=info.get("title", final_name),
            original_size=original_size,
            original_size_h=human_size(original_size),
            final_size=final_size,
            final_size_h=human_size(final_size),
            compress=compress,
        )

    except Exception as exc:  # noqa: BLE001
        set_job(job_id, state="error", error=str(exc))


def probe_duration(path):
    """Ambil durasi file (detik) lewat ffprobe, dipakai sebagai basis progress ffmpeg."""
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrapper=1:nokey=1",
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    try:
        return float(result.stdout.strip())
    except (ValueError, TypeError):
        return 0.0


def probe_has_video(path):
    """Cek apakah file punya stream video (bukan cuma audio)."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v",
        "-show_entries", "stream=codec_type",
        "-of", "csv=p=0",
        path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    return bool(result.stdout.strip())


def run_ffmpeg_with_progress(cmd, duration, job_id, state_label):
    """Jalankan perintah ffmpeg sambil update persentase progres job berdasarkan waktu yang sudah diproses."""
    full_cmd = cmd + ["-progress", "pipe:1", "-nostats"]
    process = subprocess.Popen(
        full_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1
    )
    for line in process.stdout:
        line = line.strip()
        if line.startswith("out_time_ms=") and duration > 0:
            try:
                out_ms = int(line.split("=", 1)[1])
                pct = min(99.0, (out_ms / 1_000_000) / duration * 100)
                set_job(job_id, state=state_label, percent=pct)
            except (ValueError, ZeroDivisionError):
                pass
    process.wait()
    if process.returncode != 0:
        raise RuntimeError("ffmpeg gagal memproses file.")


def run_upload_job(job_id, input_path, mode, compress, original_name):
    """Proses file yang diunggah pengguna: kompres audio/video, atau konversi video ke audio."""
    if not ffmpeg_available():
        set_job(job_id, state="error", error="ffmpeg tidak ditemukan di sistem, install dulu untuk memakai fitur ini.")
        return

    compress = compress if compress in ("none", "light", "medium", "strong") else "medium"
    out_dir = os.path.dirname(input_path)
    base_name = os.path.splitext(original_name)[0]

    try:
        set_job(job_id, state="starting", percent=0)
        original_size = os.path.getsize(input_path)
        duration = probe_duration(input_path)
        has_video = probe_has_video(input_path)

        if mode == "audio":
            # Berlaku untuk file audio (dikompres ulang) maupun video (audionya diekstrak/dikonversi)
            bitrate = AUDIO_BITRATE.get(compress, "192")
            output_path = os.path.join(out_dir, f"{base_name}.mp3")
            cmd = [
                "ffmpeg", "-y",
                "-i", input_path,
                "-vn",
                "-c:a", "libmp3lame",
                "-b:a", f"{bitrate}k",
            ]
            cmd.append(output_path)
            run_ffmpeg_with_progress(cmd, duration, job_id, "processing")
        else:
            if not has_video:
                set_job(job_id, state="error", error="File yang diunggah tidak memiliki track video untuk dikompres.")
                return

            if compress == "none":
                output_path = os.path.join(out_dir, f"{base_name}.mp4")
                set_job(job_id, state="processing", percent=50)
                shutil.copy(input_path, output_path)
            else:
                crf = VIDEO_CRF.get(compress, "28")
                output_path = os.path.join(out_dir, f"{base_name}_compressed.mp4")
                cmd = [
                    "ffmpeg", "-y",
                    "-i", input_path,
                    "-c:v", "libx264",
                    "-crf", crf,
                    "-preset", "veryfast",
                    "-c:a", "aac",
                    "-b:a", "128k",
                ]
                scale = VIDEO_SCALE.get(compress)
                if scale:
                    cmd += ["-vf", f"scale={scale}"]
                cmd.append(output_path)
                run_ffmpeg_with_progress(cmd, duration, job_id, "compressing")

        if os.path.abspath(output_path) != os.path.abspath(input_path):
            try:
                os.remove(input_path)
            except OSError:
                pass

        final_size = os.path.getsize(output_path)
        final_name = os.path.basename(output_path)
        set_job(
            job_id,
            state="done",
            percent=100,
            filename=final_name,
            title=final_name,
            original_size=original_size,
            original_size_h=human_size(original_size),
            final_size=final_size,
            final_size_h=human_size(final_size),
            compress=compress,
        )

    except Exception as exc:  # noqa: BLE001
        set_job(job_id, state="error", error=str(exc))


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/estimate", methods=["POST"])
def api_estimate():
    data = request.get_json(force=True) or {}
    url = (data.get("url") or "").strip()
    mode = data.get("mode") if data.get("mode") in ("audio", "video") else "audio"
    quality = data.get("quality", "best")
    compress = data.get("compress", "none")

    if not url:
        return jsonify({"error": "URL kosong."}), 400
    if "youtube.com" not in url and "youtu.be" not in url:
        return jsonify({"error": "URL bukan URL YouTube."}), 400

    try:
        result = estimate_size(url, mode, quality, compress)
        return jsonify(result)
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": f"Tidak bisa mengambil info video: {exc}"}), 400


@app.route("/api/start", methods=["POST"])
def api_start():
    data = request.get_json(force=True) or {}
    url = (data.get("url") or "").strip()
    mode = data.get("mode") if data.get("mode") in ("audio", "video") else "audio"
    quality = data.get("quality", "best")
    compress = data.get("compress", "none")

    if not url:
        return jsonify({"error": "URL tidak boleh kosong."}), 400
    if "youtube.com" not in url and "youtu.be" not in url:
        return jsonify({"error": "URL sepertinya bukan URL YouTube yang valid."}), 400

    job_id = uuid.uuid4().hex[:12]
    set_job(job_id, state="queued", percent=0)

    thread = threading.Thread(
        target=run_download, args=(job_id, url, mode, quality, compress), daemon=True
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/upload", methods=["POST"])
def api_upload():
    if "file" not in request.files:
        return jsonify({"error": "Tidak ada file yang diunggah."}), 400

    file = request.files["file"]
    if not file.filename:
        return jsonify({"error": "Nama file kosong."}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in ALLOWED_UPLOAD_EXT:
        return jsonify({"error": f"Format {ext or '(?)'} tidak didukung."}), 400

    mode = request.form.get("mode") if request.form.get("mode") in ("audio", "video") else "audio"
    compress = request.form.get("compress", "medium")

    job_id = uuid.uuid4().hex[:12]
    out_dir = os.path.join(DOWNLOAD_DIR, job_id)
    os.makedirs(out_dir, exist_ok=True)
    input_path = os.path.join(out_dir, "input" + ext)
    file.save(input_path)

    set_job(job_id, state="queued", percent=0)

    thread = threading.Thread(
        target=run_upload_job,
        args=(job_id, input_path, mode, compress, file.filename),
        daemon=True,
    )
    thread.start()

    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def api_status(job_id):
    job = get_job(job_id)
    if not job:
        return jsonify({"error": "Job tidak ditemukan."}), 404
    return jsonify(job)


@app.route("/api/file/<job_id>")
def api_file(job_id):
    job = get_job(job_id)
    if not job or job.get("state") != "done":
        return jsonify({"error": "File belum siap."}), 404
    folder = os.path.join(DOWNLOAD_DIR, job_id)
    return send_from_directory(folder, job["filename"], as_attachment=True)


if __name__ == "__main__":
    app.run(debug=True, port=5000)
