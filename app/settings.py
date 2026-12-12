import os
from pathlib import Path
from app.calculator import Komponen, KOMPONEN_DEFAULT

APP_VERSION = "1.0.0"
# URL raw version.json di GitHub untuk cek update otomatis
DEFAULT_UPDATE_URL = "https://raw.githubusercontent.com/anugrahamanu/raportku/main/version.json"

PRESET_KOMPONEN: dict[str, list[Komponen]] = {
    "Umum (Default)": KOMPONEN_DEFAULT,
    "Gaya K-13": [
        Komponen("NH", "Nilai Harian", 40),
        Komponen("PTS", "Penilaian Tengah Semester", 30),
        Komponen("PAS", "Penilaian Akhir Semester", 30),
    ],
    "Menekankan Proses": [
        Komponen("NH", "Nilai Harian", 30),
        Komponen("UH", "Ulangan Harian", 30),
        Komponen("UTS", "Ulangan Tengah Semester", 20),
        Komponen("UAS", "Ulangan Akhir Semester", 20),
    ],
    "Sumatif (Kurikulum Merdeka)": [
        Komponen("SLM", "Sumatif Lingkup Materi", 50),
        Komponen("SAS", "Sumatif Akhir Semester", 50),
    ],
    "Mapel Praktik": [
        Komponen("TEORI", "Teori", 30),
        Komponen("PRAKTIK", "Praktik", 50),
        Komponen("UAS", "Ulangan Akhir Semester", 20),
    ],
    "Kosong": [],
}

PENGATURAN_DEFAULT: dict[str, str] = {
    "pembulatan": "0",
    "nama_sekolah": "SMP Negeri 1 Nusantara",
    "alamat_sekolah": "Jl. Pendidikan No. 1, Indonesia",
    "kepala_sekolah": "Drs. Budi Santoso, M.Pd.",
    "nip_kepala_sekolah": "196805121994031005",
    "kota_cetak": "Jakarta",
    "logo_path": "",
    "tema": "terang",
    "update_url": DEFAULT_UPDATE_URL,
}


def get_app_data_dir() -> Path:
    """Mengembalikan direktori penyimpanan data sesuai OS (Windows/Linux)."""
    try:
        from PySide6.QtCore import QStandardPaths
        loc = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
        if loc:
            path = Path(loc)
            if path.name.lower() != "raportku":
                path = path / "RaportKu"
            path.mkdir(parents=True, exist_ok=True)
            return path
    except Exception:
        pass

    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    path = base / "RaportKu"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_default_db_path() -> Path:
    return get_app_data_dir() / "raportku.db"
