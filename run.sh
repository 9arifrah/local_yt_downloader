#!/usr/bin/env bash
# Script otomatis untuk setup + menjalankan Reel (Linux/macOS)
set -e
cd "$(dirname "$0")"

echo "=== Reel - YouTube Downloader ==="
echo ""

# 1. Cek Python3
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 tidak ditemukan."
    echo "   Install dulu: https://www.python.org/downloads/"
    echo "   (Debian/Ubuntu: sudo apt install python3 python3-venv)"
    exit 1
fi
echo "✅ Python3 ditemukan: $(python3 --version)"

# 2. Cek ffmpeg (opsional tapi disarankan)
if ! command -v ffmpeg &> /dev/null; then
    echo ""
    echo "⚠️  ffmpeg tidak ditemukan di PATH."
    echo "   Fitur kompresi & convert audio TIDAK akan berfungsi tanpa ffmpeg."
    echo "   Install dengan:"
    echo "     Linux (Debian/Ubuntu) : sudo apt install ffmpeg"
    echo "     macOS                 : brew install ffmpeg"
    echo ""
    read -p "Lanjutkan tanpa ffmpeg? (y/n): " choice
    if [ "$choice" != "y" ] && [ "$choice" != "Y" ]; then
        echo "Dibatalkan."
        exit 1
    fi
else
    echo "✅ ffmpeg ditemukan: $(ffmpeg -version | head -n1)"
fi

# 3. Buat virtual environment kalau belum ada
if [ ! -d "venv" ]; then
    echo ""
    echo "📦 Membuat virtual environment..."
    python3 -m venv venv
fi

# 4. Aktifkan venv & install dependensi
source venv/bin/activate
echo ""
echo "📦 Memeriksa/menginstall dependensi Python..."
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "✅ Dependensi siap."

# 5. Jalankan server, buka browser otomatis setelah jeda singkat
echo ""
echo "🚀 Menjalankan server di http://127.0.0.1:5000"
echo "   Tekan CTRL+C untuk berhenti."
echo ""

(
  sleep 2
  if command -v xdg-open &> /dev/null; then
    xdg-open http://127.0.0.1:5000 2>/dev/null
  elif command -v open &> /dev/null; then
    open http://127.0.0.1:5000 2>/dev/null
  fi
) &

python app.py
