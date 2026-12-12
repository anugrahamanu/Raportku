from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Iterable

METODE_VALID = ("RATA2", "TERTINGGI", "TERENDAH")


@dataclass(frozen=True)
class Komponen:
    kode: str                 # unik, mis. "NH", "UTS", "PRAKTIK"
    nama: str
    bobot: float              # persen
    metode: str = "RATA2"
    wajib: bool = True


@dataclass(frozen=True)
class Predikat:
    batas_min: float
    huruf: str
    keterangan: str = ""


KOMPONEN_DEFAULT = [
    Komponen("NH", "Nilai Harian", 20),
    Komponen("UH", "Ulangan Harian", 20),
    Komponen("UTS", "Ulangan Tengah Semester", 30),
    Komponen("UAS", "Ulangan Akhir Semester", 30),
]

PREDIKAT_DEFAULT = [
    Predikat(90, "A", "Sangat Baik"),
    Predikat(80, "B", "Baik"),
    Predikat(70, "C", "Cukup"),
    Predikat(0, "D", "Perlu Bimbingan"),
]


def validasi_komponen(komponen: list[Komponen]) -> None:
    """Dipanggil juga oleh editor komponen sebelum menyimpan."""
    if not komponen:
        raise ValueError("Minimal harus ada satu komponen")

    kode = [k.kode.strip().upper() for k in komponen]
    if any(not x for x in kode):
        raise ValueError("Kode komponen tidak boleh kosong")
    if len(set(kode)) != len(kode):
        raise ValueError("Kode komponen harus unik")

    for k in komponen:
        if k.metode not in METODE_VALID:
            raise ValueError(f"Metode tidak dikenal: {k.metode}")
        if Decimal(str(k.bobot)) <= 0:
            raise ValueError(f"Bobot {k.nama} harus lebih dari 0")

    total = sum(Decimal(str(k.bobot)) for k in komponen)
    if total != Decimal("100"):
        raise ValueError(f"Total bobot harus 100%, sekarang {total}%")


def _skor(daftar: Iterable[float], metode: str) -> Decimal:
    nilai = [Decimal(str(x)) for x in daftar]
    if not nilai:
        raise ValueError("Daftar nilai kosong")
    if any(n < 0 or n > 100 for n in nilai):
        raise ValueError("Nilai harus di antara 0 dan 100")
    if metode == "TERTINGGI":
        return max(nilai)
    if metode == "TERENDAH":
        return min(nilai)
    return sum(nilai) / Decimal(len(nilai))


def hitung_skor_komponen(daftar: list[float], metode: str = "RATA2", desimal: int = 2) -> Decimal | None:
    """Menghitung skor gabungan satu komponen (untuk tampilan ringkasan)."""
    if not daftar:
        return None
    hasil = _skor(daftar, metode)
    satuan = Decimal(1).scaleb(-desimal)
    return hasil.quantize(satuan, rounding=ROUND_HALF_UP)


def hitung_nilai_akhir(
    nilai: dict[str, list[float]],
    komponen: list[Komponen] = KOMPONEN_DEFAULT,
    desimal: int = 0,
) -> Decimal | None:
    """
    nilai: {kode_komponen: [isian, isian, ...]}
    Mengembalikan nilai akhir, atau None bila komponen wajib belum terisi.
    """
    validasi_komponen(komponen)

    # Normalisasi key nilai ke uppercase agar konsisten
    nilai_norm = {k.strip().upper(): v for k, v in nilai.items()}

    jumlah = Decimal(0)
    bobot_terpakai = Decimal(0)
    for k in komponen:
        daftar = nilai_norm.get(k.kode.strip().upper(), [])
        if not daftar:
            if k.wajib:
                return None
            continue  # opsional kosong: bobot dibagi ulang
        bobot = Decimal(str(k.bobot))
        jumlah += _skor(daftar, k.metode) * bobot
        bobot_terpakai += bobot

    if bobot_terpakai == 0:
        return None

    hasil = jumlah / bobot_terpakai
    satuan = Decimal(1).scaleb(-desimal)  # 1, 0.1, 0.01, ...
    return hasil.quantize(satuan, rounding=ROUND_HALF_UP)


def tentukan_predikat(
    nilai: float | Decimal, daftar: list[Predikat] = PREDIKAT_DEFAULT
) -> tuple[str, str]:
    n = Decimal(str(nilai))
    for p in sorted(daftar, key=lambda x: x.batas_min, reverse=True):
        if n >= Decimal(str(p.batas_min)):
            return p.huruf, p.keterangan
    return "-", ""


def buat_ranking(
    rata_rata_siswa: dict[int, float | Decimal],
    total_siswa: dict[int, float | Decimal] | None = None,
    nama_siswa: dict[int, str] | None = None,
) -> dict[int, int]:
    """
    Input: {siswa_id: rata_rata}. Output: {siswa_id: peringkat}.
    Urut berdasarkan rata-rata tertinggi; jika sama, bandingkan total nilai lalu abjad.
    Peringkat seri diberikan angka peringkat yang sama (1, 1, 3).
    """
    def sort_key(item: tuple[int, float | Decimal]):
        sid, avg = item
        tot = total_siswa.get(sid, 0) if total_siswa else 0
        nama = (nama_siswa.get(sid, "") if nama_siswa else "").lower()
        return (-Decimal(str(avg)), -Decimal(str(tot)), nama)

    urut = sorted(rata_rata_siswa.items(), key=sort_key)
    ranking: dict[int, int] = {}
    peringkat = 0
    kunci_sebelumnya = None
    for posisi, (siswa_id, n) in enumerate(urut, start=1):
        tot = Decimal(str(total_siswa.get(siswa_id, 0))) if total_siswa else None
        kunci = (Decimal(str(n)), tot) if total_siswa else Decimal(str(n))
        if kunci != kunci_sebelumnya:
            peringkat = posisi
            kunci_sebelumnya = kunci
        ranking[siswa_id] = peringkat
    return ranking


def komponen_untuk_mapel(semua: list[dict], mapel_id: int) -> list[dict]:
    """semua = baris tabel komponen untuk satu semester (aktif saja)."""
    khusus = [k for k in semua if k.get("mapel_id") == mapel_id]
    umum = [k for k in semua if k.get("mapel_id") is None]
    pakai = khusus or umum  # set khusus menggantikan set umum
    return sorted(pakai, key=lambda k: k.get("urutan", 0))
