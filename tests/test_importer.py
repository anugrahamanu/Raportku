from openpyxl import Workbook, load_workbook
from app.database import Database
from app.importer import (
    buat_template_excel,
    export_nilai_excel,
    import_excel_otomatis,
    import_nilai_excel,
)


def test_template_import_dan_export_dinamis(tmp_path):
    db = Database(tmp_path / "test.db")
    ta_id = db.get_tahun_ajaran_aktif()["id"]
    kelas_id = db.add_kelas("VIII-A", "Pak Budi", ta_id)
    db.add_siswa("", "001", "Andi Saputra", "L", kelas_id)
    db.add_siswa("", "002", "Siti Aminah", "P", kelas_id)
    mapel_id = db.add_mapel("IPA", 75, 1)

    # Set komponen kustom: TUGAS 25, PRAKTIK 25, PROYEK 50
    db.save_komponen_set(
        ta_id,
        mapel_id,
        [
            {"kode": "TUGAS", "nama": "Tugas", "bobot": 25, "metode": "RATA2", "wajib": True, "aktif": True, "urutan": 0},
            {"kode": "PRAKTIK", "nama": "Praktik", "bobot": 25, "metode": "RATA2", "wajib": True, "aktif": True, "urutan": 1},
            {"kode": "PROYEK", "nama": "Proyek", "bobot": 50, "metode": "RATA2", "wajib": True, "aktif": True, "urutan": 2},
        ],
    )

    siswa_list = db.list_siswa(kelas_id)
    komp_list = db.get_komponen_efektif(ta_id, mapel_id)
    tmpl_path = tmp_path / "template.xlsx"
    buat_template_excel(
        tmpl_path,
        siswa_list,
        komp_list,
        {"TUGAS": 2, "PRAKTIK": 1, "PROYEK": 1},
    )

    wb = load_workbook(tmpl_path)
    ws = wb.active
    assert [c.value for c in ws[1]] == ["Nama", "TUGAS1", "TUGAS2", "PRAKTIK", "PROYEK"]
    # Baris 2 (Andi): TUGAS 80, 90; PRAKTIK 70; PROYEK 90 -> 84
    ws.cell(row=2, column=2, value=80)
    ws.cell(row=2, column=3, value=90)
    ws.cell(row=2, column=4, value=70)
    ws.cell(row=2, column=5, value=90)
    # Tambahkan baris nama tidak dikenal
    ws.append(["Tidak Ada", 80, 80, 80, 80])
    wb.save(tmpl_path)

    res = import_nilai_excel(db, tmpl_path, ta_id, kelas_id, mapel_id)
    assert res.berhasil == 2
    assert len(res.gagal) == 1
    assert "Tidak Ada" in res.gagal[0][1]

    exp_path = tmp_path / "export.xlsx"
    export_nilai_excel(db, exp_path, ta_id, kelas_id, mapel_id)
    wb_exp = load_workbook(exp_path)
    ws_exp = wb_exp.active
    headers = [c.value for c in ws_exp[1]]
    assert "NIS" not in headers
    assert "Nilai Akhir" in headers and "Predikat" in headers
    idx_na = headers.index("Nilai Akhir") + 1
    assert ws_exp.cell(row=2, column=idx_na).value == 84


def test_import_excel_otomatis_multisheet_dan_auto_siswa(tmp_path):
    db = Database(tmp_path / "auto.db")
    ta_id = db.get_tahun_ajaran_aktif()["id"]
    kelas_id = db.add_kelas("IX-A", "Bu Ani", ta_id)
    mtk_id = db.add_mapel("Matematika", 75, 1)
    ipa_id = db.add_mapel("IPA", 75, 2)

    wb = Workbook()
    ws_mtk = wb.active
    ws_mtk.title = "Matematika"
    ws_mtk.append(["Nama", "NH", "UH", "UTS", "UAS"])
    ws_mtk.append(["Budi", 85, 80, 75, 90])

    ws_ipa = wb.create_sheet("IPA")
    ws_ipa.append(["Nama", "NH", "UH", "UTS", "UAS"])
    ws_ipa.append(["Budi", 90, 90, 90, 90])

    xlsx_path = tmp_path / "multisheet.xlsx"
    wb.save(xlsx_path)

    summary = import_excel_otomatis(db, xlsx_path, ta_id, kelas_id)
    assert summary.siswa_baru == 1
    assert summary.nilai_berhasil == 2
    assert len(summary.sheet_diproses) == 2
    assert len(db.get_nilai_mapel(ta_id, kelas_id, mtk_id)) == 4
    assert len(db.get_nilai_mapel(ta_id, kelas_id, ipa_id)) == 4


def test_import_excel_otomatis_buat_kelas_dari_kolom_dan_sheet(tmp_path):
    db = Database(tmp_path / "autokelas.db")
    ta_id = db.get_tahun_ajaran_aktif()["id"]
    default_kelas = db.add_kelas("Kelas 1", "", ta_id)

    # 1. File dengan kolom 'Kelas'
    wb1 = Workbook()
    ws1 = wb1.active
    ws1.title = "Sheet1"
    ws1.append(["Nama", "Kelas"])
    ws1.append(["Andi", "VII-A"])
    ws1.append(["Siti", "VII-B"])
    p1 = tmp_path / "kolom_kelas.xlsx"
    wb1.save(p1)

    s1 = import_excel_otomatis(db, p1, ta_id, default_kelas)
    assert set(s1.kelas_baru) == {"VII-A", "VII-B"}
    assert s1.siswa_baru == 2

    # 2. File multi-sheet per kelas (nama sheet = nama kelas)
    wb2 = Workbook()
    ws_a = wb2.active
    ws_a.title = "VIII-A"
    ws_a.append(["Nama"])
    ws_a.append(["Budi"])
    ws_b = wb2.create_sheet("VIII-B")
    ws_b.append(["Nama"])
    ws_b.append(["Citra"])
    p2 = tmp_path / "sheet_kelas.xlsx"
    wb2.save(p2)

    s2 = import_excel_otomatis(db, p2, ta_id, default_kelas)
    assert set(s2.kelas_baru) == {"VIII-A", "VIII-B"}
    assert s2.siswa_baru == 2

