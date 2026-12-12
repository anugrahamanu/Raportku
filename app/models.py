from dataclasses import dataclass
from typing import Optional


@dataclass
class TahunAjaran:
    id: Optional[int]
    nama: str
    semester: int  # 1 atau 2
    aktif: bool = False
    terkunci: bool = False


@dataclass
class Kelas:
    id: Optional[int]
    nama: str
    wali_kelas: str = ""
    tahun_ajaran_id: Optional[int] = None


@dataclass
class Siswa:
    id: Optional[int]
    nis: str
    nisn: str
    nama: str
    jenis_kelamin: str  # 'L' atau 'P'
    kelas_id: Optional[int] = None


@dataclass
class Mapel:
    id: Optional[int]
    nama: str
    kkm: int = 70
    urutan: int = 0


@dataclass
class KomponenDB:
    id: Optional[int]
    tahun_ajaran_id: int
    mapel_id: Optional[int]  # None = berlaku untuk semua mapel
    kode: str
    nama: str
    bobot: float
    metode: str = "RATA2"
    wajib: bool = True
    aktif: bool = True
    urutan: int = 0


@dataclass
class NilaiItem:
    id: Optional[int]
    siswa_id: int
    mapel_id: int
    tahun_ajaran_id: int
    komponen_id: int
    label: str
    nilai: float
    keterangan: str = ""
