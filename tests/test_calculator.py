from decimal import Decimal
import pytest

from app.calculator import (
    Komponen,
    buat_ranking,
    hitung_nilai_akhir,
    komponen_untuk_mapel,
    tentukan_predikat,
)


def test_default_empat_komponen():
    # NH 85, UH 80, UTS 75, UAS 90 -> 82,5 -> 83 (half-up)
    nilai = {"NH": [85], "UH": [80], "UTS": [75], "UAS": [90]}
    assert hitung_nilai_akhir(nilai) == 83


def test_komponen_kustom_tiga():
    komponen = [
        Komponen("TUGAS", "Tugas", 25),
        Komponen("PRAKTIK", "Praktik", 25),
        Komponen("PROYEK", "Proyek", 50),
    ]
    nilai = {"TUGAS": [80, 90], "PRAKTIK": [70], "PROYEK": [90]}
    assert hitung_nilai_akhir(nilai, komponen) == 84
    assert hitung_nilai_akhir(nilai, komponen, desimal=2) == Decimal("83.75")


def test_banyak_isian_dirata_ratakan():
    komponen = [Komponen("NH", "NH", 50), Komponen("UAS", "UAS", 50)]
    nilai = {"NH": [70, 90], "UAS": [80]}  # NH 80 -> (80+80)/2
    assert hitung_nilai_akhir(nilai, komponen) == 80


def test_metode_tertinggi():
    komponen = [Komponen("REM", "Remedial", 100, metode="TERTINGGI")]
    assert hitung_nilai_akhir({"REM": [60, 80]}, komponen) == 80


def test_metode_terendah():
    komponen = [Komponen("MIN", "Minimum", 100, metode="TERENDAH")]
    assert hitung_nilai_akhir({"MIN": [60, 80]}, komponen) == 60


def test_komponen_wajib_kosong():
    nilai = {"NH": [85], "UH": [], "UTS": [75], "UAS": [90]}
    assert hitung_nilai_akhir(nilai) is None


def test_komponen_opsional_kosong_bobot_dibagi_ulang():
    komponen = [
        Komponen("TUGAS", "Tugas", 50),
        Komponen("AKTIF", "Keaktifan", 50, wajib=False),
    ]
    assert hitung_nilai_akhir({"TUGAS": [80]}, komponen) == 80


def test_total_bobot_bukan_100_ditolak():
    komponen = [Komponen("A", "A", 40), Komponen("B", "B", 40)]
    with pytest.raises(ValueError):
        hitung_nilai_akhir({"A": [80], "B": [80]}, komponen)


def test_kode_ganda_ditolak():
    komponen = [Komponen("A", "A", 50), Komponen("a", "A lagi", 50)]
    with pytest.raises(ValueError):
        hitung_nilai_akhir({"A": [80]}, komponen)


def test_nilai_di_luar_rentang_ditolak():
    with pytest.raises(ValueError):
        hitung_nilai_akhir({"NH": [120], "UH": [80], "UTS": [75], "UAS": [90]})


def test_predikat():
    assert tentukan_predikat(95)[0] == "A"
    assert tentukan_predikat(70)[0] == "C"
    assert tentukan_predikat(50)[0] == "D"


def test_ranking_seri():
    assert buat_ranking({1: 90, 2: 90, 3: 80}) == {1: 1, 2: 1, 3: 3}


def test_komponen_khusus_menggantikan_umum():
    semua = [
        {"mapel_id": None, "kode": "NH", "urutan": 0},
        {"mapel_id": None, "kode": "UAS", "urutan": 1},
        {"mapel_id": 5, "kode": "PRAKTIK", "urutan": 0},
    ]
    assert [k["kode"] for k in komponen_untuk_mapel(semua, 5)] == ["PRAKTIK"]
    assert [k["kode"] for k in komponen_untuk_mapel(semua, 1)] == ["NH", "UAS"]
