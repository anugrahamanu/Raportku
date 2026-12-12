import pytest
from app.database import Database
from app.pdf_report import cetak_raport_pdf


def test_db_komponen_nonaktifkan_jika_ada_nilai(tmp_path):
    db = Database(tmp_path / "test.db")
    ta = db.get_tahun_ajaran_aktif()
    assert ta is not None
    ta_id = ta["id"]

    kelas_id = db.add_kelas("VII-A", "Ibu Sari", ta_id)
    siswa_id = db.add_siswa("1001", "001", "Andi", "L", kelas_id)
    mapel_id = db.add_mapel("Matematika", 75, 1)

    komps = db.list_komponen(ta_id, mapel_id=None)
    nh = next(k for k in komps if k["kode"] == "NH")
    db.upsert_nilai(siswa_id, mapel_id, ta_id, nh["id"], "NH1", 85)

    # Simpan ulang tanpa NH (ganti jadi UTS 50, UAS 50)
    uts = next(k for k in komps if k["kode"] == "UTS")
    uas = next(k for k in komps if k["kode"] == "UAS")
    db.save_komponen_set(
        ta_id,
        None,
        [
            {"id": uts["id"], "kode": "UTS", "nama": "UTS", "bobot": 50, "metode": "RATA2", "wajib": True, "aktif": True, "urutan": 0},
            {"id": uas["id"], "kode": "UAS", "nama": "UAS", "bobot": 50, "metode": "RATA2", "wajib": True, "aktif": True, "urutan": 1},
        ],
    )
    # NH tidak boleh terhapus permanen, melainkan aktif=0
    semua = db.list_komponen(ta_id, mapel_id=None, hanya_aktif=False)
    nh_after = next(k for k in semua if k["id"] == nh["id"])
    assert nh_after["aktif"] == 0
    assert db.count_nilai_komponen(nh["id"]) == 1


def test_semester_terkunci_menolak_perubahan(tmp_path):
    db = Database(tmp_path / "test.db")
    ta_id = db.get_tahun_ajaran_aktif()["id"]
    kelas_id = db.add_kelas("VII-A", "Ibu Sari", ta_id)
    siswa_id = db.add_siswa("1001", "001", "Andi", "L", kelas_id)
    mapel_id = db.add_mapel("Matematika", 75, 1)
    komp = db.list_komponen(ta_id)[0]

    db.set_tahun_ajaran_terkunci(ta_id, True)
    with pytest.raises(PermissionError):
        db.upsert_nilai(siswa_id, mapel_id, ta_id, komp["id"], "NH1", 90)


def test_backup_restore_dan_cetak_pdf(tmp_path):
    db = Database(tmp_path / "test.db")
    ta_id = db.get_tahun_ajaran_aktif()["id"]
    kelas_id = db.add_kelas("VII-A", "Ibu Sari", ta_id)
    siswa_id = db.add_siswa("1001", "001", "Andi Saputra", "L", kelas_id)
    mapel_id = db.add_mapel("Matematika", 75, 1)
    for k in db.list_komponen(ta_id):
        db.upsert_nilai(siswa_id, mapel_id, ta_id, k["id"], k["kode"], 85)

    pdf_path = tmp_path / "raport.pdf"
    cetak_raport_pdf(db, pdf_path, ta_id, kelas_id, siswa_id)
    assert pdf_path.exists() and pdf_path.stat().st_size > 500

    bk_path = tmp_path / "backup.db"
    db.backup(bk_path)
    assert bk_path.exists()
    db.restore(bk_path)
    assert len(db.list_siswa(kelas_id)) == 1
