@echo off
REM Script otomatis untuk setup + menjalankan Reel (Windows)
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo === Reel - YouTube Downloader ===
echo.

REM 1. Cek Python
where python >nul 2>nul
if errorlevel 1 (
    echo [X] Python tidak ditemukan di PATH.
    echo     Install dulu dari https://www.python.org/downloads/
    echo     Pastikan centang "Add Python to PATH" saat instalasi.
    pause
    exit /b 1
)
echo [OK] Python ditemukan.
python --version

REM 2. Cek ffmpeg (opsional tapi disarankan)
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo.
    echo [!] ffmpeg tidak ditemukan di PATH.
    echo     Fitur kompresi ^& convert audio TIDAK akan berfungsi tanpa ffmpeg.
    echo     Unduh dari https://ffmpeg.org/download.html lalu tambahkan folder bin-nya ke PATH.
    echo.
    choice /M "Lanjutkan tanpa ffmpeg?"
    if errorlevel 2 (
        echo Dibatalkan.
        pause
        exit /b 1
    )
) else (
    echo [OK] ffmpeg ditemukan.
)

REM 3. Buat virtual environment kalau belum ada
if not exist venv (
    echo.
    echo Membuat virtual environment...
    python -m venv venv
)

REM 4. Aktifkan venv & install dependensi
call venv\Scripts\activate.bat
echo.
echo Memeriksa/menginstall dependensi Python...
python -m pip install -q --upgrade pip
pip install -q -r requirements.txt
echo [OK] Dependensi siap.

REM 5. Jalankan server & buka browser otomatis
echo.
echo Menjalankan server di http://127.0.0.1:5000
echo Tutup jendela ini (atau tekan CTRL+C) untuk menghentikan server.
echo.

start "" http://127.0.0.1:5000
python app.py

pause
