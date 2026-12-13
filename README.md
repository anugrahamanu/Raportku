# RaportKu — Legger & Kalkulator Nilai Raport Otomatis

Aplikasi desktop lintas platform (**Windows 10/11** dan **Linux**) untuk membantu guru menghitung nilai akhir raport, predikat, ketuntasan KKM, serta import/export Excel & PDF secara otomatis.

> **Unduh Versi Terbaru:** https://github.com/anugrahamanu/Raportku/releases/latest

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

### Jika Aplikasi Tidak Mau Terbuka di Linux
Pasang pustaka grafis Qt berikut lewat Terminal, lalu buka kembali **RaportKu**:
```bash
sudo apt update && sudo apt install -y libxcb-cursor0 libegl1 libopengl0 libxkbcommon-x11-0
```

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
