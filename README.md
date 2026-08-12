# Reel — YouTube Downloader (Web)

Aplikasi web lokal untuk mengunduh audio (MP3) atau video+audio (MP4) dari YouTube,
dengan tampilan progres real-time.

## 1. Persyaratan
- Python 3.9+
- **ffmpeg** terinstal di sistem (dibutuhkan untuk konversi audio ke MP3 dan
  menggabungkan video+audio):
  - Windows: unduh dari https://ffmpeg.org/download.html lalu tambahkan ke PATH
  - macOS: `brew install ffmpeg`
  - Linux (Debian/Ubuntu): `sudo apt install ffmpeg`

## 2. Instalasi
```bash
cd yt-downloader-web
pip install -r requirements.txt
```

## 2. Menjalankan (cara cepat — otomatis)
Gunakan script yang sudah disediakan; script ini otomatis membuat virtual
environment, menginstall dependensi, mengecek ffmpeg, lalu menjalankan server
dan membuka browser.

**Linux / macOS:**
```bash
./run.sh
```
Kalau muncul error permission, jalankan dulu: `chmod +x run.sh`

**Windows:**
Klik dua kali `run.bat`, atau lewat terminal:
```cmd
run.bat
```

Server otomatis berjalan di **http://127.0.0.1:5000** dan browser akan terbuka
sendiri. Tekan `CTRL+C` (atau tutup jendela terminal) untuk menghentikan.

## 2b. Menjalankan manual (kalau tidak pakai script)
```bash
pip install -r requirements.txt
python app.py
```
Lalu buka browser ke: **http://127.0.0.1:5000**

## 4. Cara pakai
1. Tempel tautan video YouTube di kolom yang tersedia.
2. Pilih mode: **Audio saja** (hasil .mp3) atau **Video + Audio** (hasil .mp4).
3. Jika memilih mode video, pilih resolusi maksimal yang diinginkan.
4. Pilih **tingkat kompresi**: Tidak dikompres, Ringan, Sedang, atau Kuat (paling kecil).
5. Klik **MULAI REKAM** dan tunggu hingga progres mencapai 100%.
6. Setelah selesai, ukuran file asli vs hasil kompresi akan ditampilkan.
7. Klik tombol **Simpan file** untuk menyimpan hasil unduhan ke perangkatmu.

### Tentang perkiraan ukuran
- Setelah kamu menempel URL dan memilih mode/kualitas/kompresi, aplikasi otomatis
  mengambil durasi video (tanpa mengunduh) dan menghitung **perkiraan ukuran** hasil
  akhir sebelum kamu menekan tombol download.
- Untuk **audio**, perkiraan cukup akurat karena bitrate MP3 targetnya tetap.
- Untuk **video**, angka ini adalah **perkiraan kasar** berdasarkan bitrate sumber
  dan rasio penyusutan tipikal tiap level kompresi — ukuran asli bisa berbeda
  tergantung kompleksitas gambar (video yang banyak gerakan biasanya lebih besar
  dari perkiraan, video statis biasanya lebih kecil).

### Tentang fitur kompresi
- **Audio**: kompresi dilakukan dengan menurunkan bitrate MP3
  (192 kbps → 128 → 96 → 64 kbps sesuai level yang dipilih).
- **Video**: kompresi dilakukan dengan meng-encode ulang memakai H.264 (CRF 23/28/32);
  level **Kuat** juga menurunkan resolusi ke maksimal 1280px lebar agar hasil lebih kecil.
- Proses kompresi video butuh waktu ekstra karena file di-encode ulang — status
  akan menunjukkan **"mengompres"** selama proses ini berjalan.
- **ffmpeg wajib terinstal** untuk fitur ini (lihat bagian Persyaratan). Jika ffmpeg
  tidak ditemukan, aplikasi akan menampilkan pesan error saat kompresi dipilih.

File hasil unduhan juga tersimpan sementara di folder `downloads/<id>/` di dalam
proyek ini.

## 5. Import File Lokal (Kompres / Convert ke Audio)
Selain dari URL YouTube, kamu juga bisa mengunggah file audio/video dari
perangkatmu sendiri lewat tab **"Upload File"** di panel kiri:

1. Klik tab **Upload File**.
2. Klik area drop-zone (atau tarik file ke sana) untuk memilih file
   `.mp4 .mkv .mov .avi .webm .flv .mp3 .wav .m4a .aac .flac .ogg`.
3. Pilih mode:
   - **Audio (ekstrak/kompres)** — kalau file yang diupload video, audionya akan
     diekstrak jadi MP3 (convert video ke audio); kalau filenya sudah audio,
     akan dikompres ulang ke bitrate yang dipilih.
   - **Video (kompres)** — video akan di-encode ulang sesuai tingkat kompresi
     yang dipilih (butuh file dengan track video).
4. Atur **tingkat kompresi** sama seperti mode YouTube.
5. Perkiraan ukuran otomatis muncul (durasi diambil langsung dari file di
   browser, tidak perlu upload dulu untuk menghitungnya).
6. Klik **MULAI PROSES**, tunggu selesai, lalu simpan hasilnya.

Format keluaran: mode Audio selalu menghasilkan `.mp3`; mode Video selalu
menghasilkan `.mp4`. Batas ukuran upload default adalah **2 GB** (bisa diubah
lewat `app.config["MAX_CONTENT_LENGTH"]` di `app.py`).

## Struktur proyek
```
yt-downloader-web/
├── app.py              # Backend Flask + logika yt-dlp & ffmpeg
├── run.sh               # Script auto-run untuk Linux/macOS
├── run.bat               # Script auto-run untuk Windows
├── requirements.txt
├── templates/
│   └── index.html      # Halaman utama
├── static/
│   ├── style.css        # Tema visual "reel-to-reel"
│   └── script.js        # Interaksi & polling status
└── downloads/           # Hasil unduhan/proses tersimpan di sini
```

## Catatan penting
- Aplikasi ini berjalan **sepenuhnya di komputermu sendiri** — tidak ada data yang
  dikirim ke server pihak ketiga mana pun.
- Gunakan hanya untuk konten yang memang boleh diunduh (video milik sendiri,
  berlisensi bebas/Creative Commons, atau untuk penggunaan pribadi sesuai
  ketentuan layanan YouTube). Mengunduh konten berhak cipta tanpa izin bisa
  melanggar hukum di banyak negara/wilayah.
- Ini adalah alat untuk pemakaian personal/lokal, bukan untuk deployment publik
  (tidak ada autentikasi atau pembatasan akses).
