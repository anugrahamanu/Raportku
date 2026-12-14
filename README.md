# RaportKu — Legger & Kalkulator Nilai Raport Otomatis

Aplikasi desktop lintas platform (**Windows 10/11** dan **Linux**) untuk membantu guru menghitung nilai akhir raport, predikat, ketuntasan KKM, serta import/export Excel & PDF secara otomatis.

> **Unduh Versi Terbaru:** https://github.com/anugrahamanu/Raportku/releases/latest

---

## Persyaratan Sistem (System Requirements)

### Windows
- **Sistem Operasi**: Windows 10 atau Windows 11 (**64-bit / x64**)
- **RAM**: Minimal 2 GB (disarankan 4 GB+)
- **Penyimpanan**: Minimal 150 MB ruang kosong
- **Lainnya**: Tidak perlu meng-install Python (sudah termasuk di dalam `Setup_RaportKu.exe`). Koneksi internet hanya diperlukan untuk cek update otomatis.

### Linux
- **Arsitektur**: **64-bit (`x86_64` / `amd64`)**
- **Distro yang didukung langsung lewat file `.deb`** *(GLIBC 2.35+)*:
  - **MX Linux 23+**
  - **Debian 12 (Bookworm) / Debian 13+**
  - **Ubuntu 22.04 LTS / 24.04 LTS+**
  - **Linux Mint 21 / 22+**, **Zorin OS 17+**, **Pop!_OS 22.04+**
- **Distro Linux lain** *(Fedora, Arch, Manjaro, openSUSE, atau Linux versi lebih lama seperti MX-21 / Debian 11 / Ubuntu 20.04)*:
  - Tetap bisa dijalankan dari kode sumber menggunakan **Python 3.11+**.
- **RAM & Penyimpanan**: Minimal 2 GB RAM dan 150 MB ruang kosong.

---

## Cara Install di Windows

1. Buka halaman rilis terbaru: https://github.com/anugrahamanu/Raportku/releases/latest
2. Pada bagian **Assets**, klik **`Setup_RaportKu_v1.1.0.exe`**.
3. Klik 2× file installer yang sudah diunduh → ikuti **Next → Install**.
4. *(Jika muncul peringatan Windows SmartScreen **"Windows protected your PC"**, klik **More info** → **Run anyway** — ini normal untuk aplikasi indie tanpa sertifikat berbayar).*

---

## Cara Install di MX Linux / Debian / Ubuntu

### Cara 1 — 1 Perintah di Terminal (Paling Cepat)
Buka **Terminal**, lalu jalankan:
```bash
sudo apt update && sudo apt install -y curl && curl -L -o /tmp/raportku.deb https://github.com/anugrahamanu/Raportku/releases/latest/download/raportku_1.1.0_amd64.deb && sudo apt install -y /tmp/raportku.deb
```

### Cara 2 — Unduh File `.deb` Lewat Browser
1. Buka https://github.com/anugrahamanu/Raportku/releases/latest
2. Unduh **`raportku_1.1.0_amd64.deb`** (tersimpan di folder `Downloads`).
3. Buka **Terminal**, lalu jalankan:
   ```bash
   sudo apt update && sudo apt install -y ~/Downloads/raportku_1.1.0_amd64.deb
   ```
4. Selesai! Buka **Menu Aplikasi → RaportKu**, atau buka lewat Terminal:
   ```bash
   /opt/raportku/raportku
   ```

### Jika Aplikasi Tidak Mau Terbuka di Linux (Troubleshooting)

1. **Pustaka grafis Qt belum terpasang** *(paling sering di MX Linux)*:
   Jalankan perintah ini di Terminal lalu buka kembali **RaportKu**:
   ```bash
   sudo apt update && sudo apt install -y libxcb-cursor0 libegl1 libopengl0 libxkbcommon-x11-0
   ```
2. **Melihat pesan error persisnya**:
   Jalankan langsung lewat Terminal:
   ```bash
   /opt/raportku/raportku
   ```
3. **Jika muncul error `GLIBC ... not found`** *(terjadi di Linux versi lama seperti MX-21 / Debian 11 / Ubuntu 20.04)*:
   - Pastikan mengunduh `.deb` terbaru dari **Releases**.
   - Jika Linux masih terlalu lama (GLIBC < 2.35), jalankan langsung dari kode sumber:
     ```bash
     git clone https://github.com/anugrahamanu/Raportku.git
     cd Raportku
     python3 -m venv .venv && source .venv/bin/activate
     pip install -r requirements.txt
     python3 main.py
     ```
4. **Pastikan komputer 64-bit (`x86_64`)**: Cek dengan `uname -m`. File `.deb` hanya mendukung Linux 64-bit.

---

## Update & Keamanan Data

- Aplikasi mengecek pembaruan otomatis saat terhubung internet.
- **Database tetap aman dan tidak hilang saat update**, karena tersimpan terpisah dari folder aplikasi:
  - **Windows**: `%APPDATA%\RaportKu\raportku.db`
  - **Linux**: `~/.local/share/RaportKu/raportku.db`

---

## Untuk Developer

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux:   source .venv/bin/activate
pip install -r requirements.txt
pytest -v
python main.py
```

---
Dibuat dengan ❤️ oleh **Anugh Studio**
