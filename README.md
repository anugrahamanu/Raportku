# RaportKu — Aplikasi Desktop Penghitung Nilai Raport Otomatis

Aplikasi desktop lintas platform (**Windows 10/11** dan **Linux**) berbasis Python, PySide6, SQLite, openpyxl, dan ReportLab untuk menghitung nilai akhir, predikat, ranking kelas, serta mencetak raport PDF secara otomatis.

## Menjalankan di Mode Pengembangan

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux:
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

## Menjalankan Unit Test

```bash
pytest -v
```

## Build Binary dengan PyInstaller

> PyInstaller tidak mendukung cross-compile: jalankan build Windows di Windows, dan build Linux di Linux.

### Windows (`.exe`)
```bash
pyinstaller --noconfirm --windowed --name RaportKu main.py
```
Hasil: `dist/RaportKu/RaportKu.exe`.

### Linux
```bash
pyinstaller --noconfirm --windowed --name raportku main.py
```
Hasil: `dist/raportku/raportku`. Salin `build/raportku.desktop` ke `~/.local/share/applications/` untuk launcher menu aplikasi.

## Lokasi Database

- **Windows**: `%APPDATA%\RaportKu\raportku.db`
- **Linux**: `~/.local/share/RaportKu/raportku.db`
