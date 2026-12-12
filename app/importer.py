import re
from dataclasses import dataclass, field
from pathlib import Path

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.calculator import (
    Komponen,
    hitung_nilai_akhir,
    tentukan_predikat,
)
from app.database import Database


@dataclass
class ImportResult:
    berhasil: int = 0
    gagal: list[tuple[int, str]] = field(default_factory=list)
    peringatan: list[str] = field(default_factory=list)


@dataclass
class AutoImportSummary:
    kelas_baru: list[str] = field(default_factory=list)
    siswa_baru: int = 0
    nilai_berhasil: int = 0
    sheet_diproses: list[str] = field(default_factory=list)
    gagal: list[str] = field(default_factory=list)
    peringatan: list[str] = field(default_factory=list)


def _komp_dicts_to_objs(komp_dicts: list[dict]) -> list[Komponen]:
    return [
        Komponen(
            kode=k["kode"],
            nama=k["nama"],
            bobot=k["bobot"],
            metode=k["metode"],
            wajib=bool(k["wajib"]),
        )
        for k in komp_dicts
    ]


def _find_nama_col(upper_headers: list[str]) -> int | None:
    for cand in ("NAMA", "NAMA SISWA", "NAMA PESERTA DIDIK"):
        if cand in upper_headers:
            return upper_headers.index(cand)
    return None


def buat_template_excel(
    dest_path: str | Path,
    siswa_list: list[dict],
    komponen_list: list[dict],
    jumlah_isian: dict[str, int] | None = None,
) -> Path:
    """
    Membuat template Excel dinamis mengikuti komponen aktif (tanpa kolom NIS).
    Aturan nama kolom: KODE + nomor isian (mis. TUGAS1, TUGAS2),
    atau KODE saja bila hanya 1 isian (mis. UTS).
    """
    jumlah_isian = jumlah_isian or {}
    wb = Workbook()
    ws = wb.active
    ws.title = "Input Nilai"

    headers = ["Nama"]
    for k in komponen_list:
        kode = k["kode"].strip().upper()
        n = max(1, int(jumlah_isian.get(kode, 1)))
        if n == 1:
            headers.append(kode)
        else:
            for i in range(1, n + 1):
                headers.append(f"{kode}{i}")

    ws.append(headers)

    header_fill = PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    for s in siswa_list:
        row = [s["nama"]] + [""] * (len(headers) - 1)
        ws.append(row)

    ws.column_dimensions["A"].width = 28
    for col_idx in range(2, len(headers) + 1):
        col_letter = ws.cell(row=1, column=col_idx).column_letter
        ws.column_dimensions[col_letter].width = 12

    dest = Path(dest_path)
    wb.save(dest)
    return dest


def import_nilai_excel(
    db: Database,
    file_path: str | Path,
    tahun_ajaran_id: int,
    kelas_id: int,
    mapel_id: int,
) -> ImportResult:
    """
    Mengimpor nilai dari file Excel untuk satu kelas dan satu mapel.
    Siswa dicocokkan berdasarkan kolom 'Nama'.
    Kolom dicocokkan dengan kode komponen lewat pola ^KODE(\\d*)$.
    Sel kosong berarti belum dinilai (bukan 0).
    """
    db._cek_tidak_terkunci(tahun_ajaran_id)
    komp_list = db.get_komponen_efektif(tahun_ajaran_id, mapel_id)
    if not komp_list:
        raise ValueError("Tidak ada komponen nilai aktif untuk mapel ini.")

    komp_by_kode = {k["kode"].strip().upper(): k for k in komp_list}
    siswa_kelas = {s["nama"].strip().lower(): s for s in db.list_siswa(kelas_id)}

    wb = load_workbook(file_path, data_only=True)
    ws = wb.active

    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("File Excel kosong.")

    raw_headers = [str(h).strip() if h is not None else "" for h in rows[0]]
    upper_headers = [h.upper() for h in raw_headers]
    nama_col = _find_nama_col(upper_headers)
    if nama_col is None:
        raise ValueError("Kolom 'Nama' tidak ditemukan pada baris header.")

    col_mapping: dict[int, tuple[dict, str]] = {}
    result = ImportResult()

    for idx, h in enumerate(raw_headers):
        hu = h.upper()
        if idx == nama_col or hu in ("NIS", "NISN", "JK", "JENIS KELAMIN", "L/P", "NO", ""):
            continue
        matched = False
        for kode, kdict in komp_by_kode.items():
            m = re.match(rf"^{re.escape(kode)}(\d*)$", hu)
            if m:
                num = m.group(1)
                label = f"{kode}{num}" if num else kode
                col_mapping[idx] = (kdict, label)
                matched = True
                break
        if not matched:
            result.peringatan.append(f"Kolom '{h}' tidak dikenal dan dilewati.")

    if not col_mapping:
        raise ValueError("Tidak ada kolom komponen yang cocok dengan pengaturan aktif.")

    for row_num, row in enumerate(rows[1:], start=2):
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        nama_val = row[nama_col] if nama_col < len(row) else None
        if nama_val is None or str(nama_val).strip() == "":
            result.gagal.append((row_num, "Nama kosong"))
            continue
        nama_str = str(nama_val).strip()

        siswa = siswa_kelas.get(nama_str.lower())
        if not siswa:
            result.gagal.append((row_num, f"Siswa '{nama_str}' tidak ditemukan di kelas ini"))
            continue

        parsed_entries: list[tuple[int, str, float | None]] = []
        row_error = None
        for col_idx, (kdict, label) in col_mapping.items():
            val = row[col_idx] if col_idx < len(row) else None
            if val is None or str(val).strip() == "":
                parsed_entries.append((kdict["id"], label, None))
                continue
            try:
                num_val = float(val)
            except (TypeError, ValueError):
                row_error = f"Nilai pada kolom '{label}' bukan angka ({val})"
                break
            if num_val < 0 or num_val > 100:
                row_error = f"Nilai pada kolom '{label}' di luar rentang 0-100 ({num_val})"
                break
            parsed_entries.append((kdict["id"], label, num_val))

        if row_error:
            result.gagal.append((row_num, row_error))
            continue

        for komp_id, label, num_val in parsed_entries:
            db.upsert_nilai(
                siswa_id=siswa["id"],
                mapel_id=mapel_id,
                tahun_ajaran_id=tahun_ajaran_id,
                komponen_id=komp_id,
                label=label,
                nilai=num_val,
            )
        result.berhasil += 1

    return result


def export_nilai_excel(
    db: Database,
    dest_path: str | Path,
    tahun_ajaran_id: int,
    kelas_id: int,
    mapel_id: int,
) -> Path:
    """
    Mengekspor nilai satu kelas untuk satu mapel beserta Nilai Akhir & Predikat (tanpa kolom NIS).
    """
    siswa_list = db.list_siswa(kelas_id)
    komp_list = db.get_komponen_efektif(tahun_ajaran_id, mapel_id)
    nilai_rows = db.get_nilai_mapel(tahun_ajaran_id, kelas_id, mapel_id)
    predikat_list = db.list_predikat()
    desimal = int(db.get_pengaturan("pembulatan", "0"))

    labels_per_komp: dict[int, list[str]] = {k["id"]: [] for k in komp_list}
    nilai_map: dict[tuple[int, int, str], float] = {}
    for nr in nilai_rows:
        kid = nr["komponen_id"]
        lbl = nr["label"] or nr["komponen_kode"]
        if kid in labels_per_komp and lbl not in labels_per_komp[kid]:
            labels_per_komp[kid].append(lbl)
        nilai_map[(nr["siswa_id"], kid, lbl)] = nr["nilai"]

    for k in komp_list:
        if not labels_per_komp[k["id"]]:
            labels_per_komp[k["id"]] = [k["kode"]]

    headers = ["Nama"]
    col_defs: list[tuple[dict, str]] = []
    for k in komp_list:
        for lbl in labels_per_komp[k["id"]]:
            headers.append(lbl)
            col_defs.append((k, lbl))
    headers.extend(["Nilai Akhir", "Predikat"])

    wb = Workbook()
    ws = wb.active
    ws.title = "Rekap Nilai"
    ws.append(headers)

    header_fill = PatternFill(start_color="1E40AF", end_color="1E40AF", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    komp_objs = _komp_dicts_to_objs(komp_list)

    for s in siswa_list:
        row_vals: list = [s["nama"]]
        nilai_dict: dict[str, list[float]] = {}
        for k, lbl in col_defs:
            v = nilai_map.get((s["id"], k["id"], lbl))
            row_vals.append(v if v is not None else "")
            if v is not None:
                nilai_dict.setdefault(k["kode"], []).append(v)

        akhir = hitung_nilai_akhir(nilai_dict, komp_objs, desimal=desimal)
        if akhir is not None:
            huruf, _ = tentukan_predikat(akhir, predikat_list)
            row_vals.extend([float(akhir) if desimal > 0 else int(akhir), huruf])
        else:
            row_vals.extend(["Belum lengkap", "-"])
        ws.append(row_vals)

    dest = Path(dest_path)
    wb.save(dest)
    return dest


def import_siswa_excel(
    db: Database, file_path: str | Path, kelas_id: int
) -> ImportResult:
    """
    Import daftar siswa dari Excel dengan kolom: Nama (wajib), NISN (opsional), JK (L/P, opsional).
    """
    wb = load_workbook(file_path, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        raise ValueError("File Excel kosong.")

    headers = [str(h).strip().upper() if h is not None else "" for h in rows[0]]
    idx_nama = _find_nama_col(headers)
    if idx_nama is None:
        raise ValueError("Header wajib memiliki kolom 'Nama'.")

    idx_nisn = headers.index("NISN") if "NISN" in headers else None
    idx_jk = None
    for cand in ("JK", "JENIS KELAMIN", "L/P"):
        if cand in headers:
            idx_jk = headers.index(cand)
            break

    res = ImportResult()
    for row_num, row in enumerate(rows[1:], start=2):
        if all(v is None or str(v).strip() == "" for v in row):
            continue
        nama = str(row[idx_nama]).strip() if idx_nama < len(row) and row[idx_nama] is not None else ""
        nisn = (
            str(row[idx_nisn]).strip()
            if idx_nisn is not None and idx_nisn < len(row) and row[idx_nisn] is not None
            else ""
        )
        if nisn.endswith(".0"):
            nisn = nisn[:-2]
        jk = (
            str(row[idx_jk]).strip().upper()
            if idx_jk is not None and idx_jk < len(row) and row[idx_jk] is not None
            else "L"
        )
        if jk not in ("L", "P"):
            jk = "L"

        if not nama:
            res.gagal.append((row_num, "Nama kosong"))
            continue
        try:
            db.add_siswa("", nisn, nama, jk, kelas_id)
            res.berhasil += 1
        except Exception as exc:
            res.gagal.append((row_num, f"Gagal simpan ({exc})"))
    return res


def import_excel_otomatis(
    db: Database,
    file_path: str | Path,
    tahun_ajaran_id: int,
    kelas_id: int,
    default_mapel_id: int | None = None,
    auto_tambah_siswa: bool = True,
) -> AutoImportSummary:
    """
    Metode otomatis memasukkan file Excel (.xlsx) tanpa memerlukan kolom NIS:
    - Otomatis membuat kelas baru jika ada kolom 'Kelas' atau multi-sheet per kelas.
    - Mendukung 1 sheet maupun multi-sheet (nama sheet dicocokkan ke Mapel atau Kelas).
    - Otomatis mendeteksi apakah sheet berisi Data Siswa atau Data Nilai.
    - Siswa dicocokkan berdasarkan kolom 'Nama'; siswa baru otomatis didaftarkan ke kelasnya.
    """
    db._cek_tidak_terkunci(tahun_ajaran_id)
    wb = load_workbook(file_path, data_only=True)
    mapel_by_name = {m["nama"].strip().lower(): m for m in db.list_mapel()}
    kelas_by_name = {
        k["nama"].strip().lower(): k for k in db.list_kelas(tahun_ajaran_id)
    }
    summary = AutoImportSummary()

    GENERIC_SHEETS = {"sheet", "sheet1", "sheet2", "sheet3", "input nilai", "rekap nilai", "data siswa", "siswa"}

    def _get_or_create_kelas(nama_kelas: str) -> int:
        key = nama_kelas.strip().lower()
        if key in kelas_by_name:
            return kelas_by_name[key]["id"]
        new_id = db.add_kelas(nama_kelas.strip(), "", tahun_ajaran_id)
        kelas_by_name[key] = {"id": new_id, "nama": nama_kelas.strip()}
        summary.kelas_baru.append(nama_kelas.strip())
        return new_id

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue

        raw_headers = [str(h).strip() if h is not None else "" for h in rows[0]]
        upper_headers = [h.upper() for h in raw_headers]
        idx_nama = _find_nama_col(upper_headers)
        if idx_nama is None:
            summary.peringatan.append(
                f"Sheet '{sheet_name}' dilewati (kolom 'Nama' tidak ditemukan)."
            )
            continue

        idx_kelas = None
        for cand in ("KELAS", "ROMBEL", "KELAS/ROMBEL"):
            if cand in upper_headers:
                idx_kelas = upper_headers.index(cand)
                break
        idx_nisn = upper_headers.index("NISN") if "NISN" in upper_headers else None
        idx_jk = None
        for cand in ("JK", "JENIS KELAMIN", "L/P"):
            if cand in upper_headers:
                idx_jk = upper_headers.index(cand)
                break

        matched_mapel = mapel_by_name.get(sheet_name.strip().lower())
        target_mapel_id = matched_mapel["id"] if matched_mapel else default_mapel_id

        # Jika nama sheet bukan nama mapel dan bukan nama generik (mis. "VII-A", "VIII-B"),
        # otomatis jadikan sebagai kelas untuk sheet ini (jika tidak ada kolom Kelas).
        sheet_kelas_id = kelas_id
        if (
            idx_kelas is None
            and matched_mapel is None
            and sheet_name.strip().lower() not in GENERIC_SHEETS
        ):
            sheet_kelas_id = _get_or_create_kelas(sheet_name)

        komp_list = (
            db.get_komponen_efektif(tahun_ajaran_id, target_mapel_id)
            if target_mapel_id
            else []
        )
        komp_by_kode = {k["kode"].strip().upper(): k for k in komp_list}

        col_mapping: dict[int, tuple[dict, str]] = {}
        for idx, h in enumerate(raw_headers):
            hu = h.upper()
            if idx in (idx_nama, idx_kelas) or hu in (
                "NIS",
                "NISN",
                "JK",
                "JENIS KELAMIN",
                "L/P",
                "NO",
                "",
            ):
                continue
            for kode, kdict in komp_by_kode.items():
                m = re.match(rf"^{re.escape(kode)}(\d*)$", hu)
                if m:
                    num = m.group(1)
                    label = f"{kode}{num}" if num else kode
                    col_mapping[idx] = (kdict, label)
                    break

        siswa_cache: dict[int, dict[str, dict]] = {}

        def _get_siswa_map(kid: int) -> dict[str, dict]:
            if kid not in siswa_cache:
                siswa_cache[kid] = {
                    s["nama"].strip().lower(): s for s in db.list_siswa(kid)
                }
            return siswa_cache[kid]

        # Mode A: Sheet hanya berisi data siswa
        if not col_mapping:
            count_s = 0
            for row_num, row in enumerate(rows[1:], start=2):
                if all(v is None or str(v).strip() == "" for v in row):
                    continue
                nama = str(row[idx_nama]).strip() if idx_nama < len(row) and row[idx_nama] is not None else ""
                if not nama:
                    continue

                row_kelas_id = sheet_kelas_id
                if idx_kelas is not None and idx_kelas < len(row) and row[idx_kelas] is not None:
                    k_txt = str(row[idx_kelas]).strip()
                    if k_txt:
                        row_kelas_id = _get_or_create_kelas(k_txt)

                smap = _get_siswa_map(row_kelas_id)
                if nama.lower() in smap:
                    continue
                nisn = (
                    str(row[idx_nisn]).strip()
                    if idx_nisn is not None and idx_nisn < len(row) and row[idx_nisn] is not None
                    else ""
                )
                if nisn.endswith(".0"):
                    nisn = nisn[:-2]
                jk = (
                    str(row[idx_jk]).strip().upper()
                    if idx_jk is not None and idx_jk < len(row) and row[idx_jk] is not None
                    else "L"
                )
                if jk not in ("L", "P"):
                    jk = "L"
                try:
                    sid = db.add_siswa("", nisn, nama, jk, row_kelas_id)
                    smap[nama.lower()] = {"id": sid, "nama": nama}
                    count_s += 1
                except Exception as exc:
                    summary.gagal.append(f"[{sheet_name} baris {row_num}] {exc}")
            summary.siswa_baru += count_s
            summary.sheet_diproses.append(f"{sheet_name} (Siswa: +{count_s})")
            continue

        # Mode B: Sheet berisi nilai
        count_n = 0
        for row_num, row in enumerate(rows[1:], start=2):
            if all(v is None or str(v).strip() == "" for v in row):
                continue
            nama_val = row[idx_nama] if idx_nama < len(row) else None
            if nama_val is None or str(nama_val).strip() == "":
                summary.gagal.append(f"[{sheet_name} baris {row_num}] Nama kosong")
                continue
            nama_str = str(nama_val).strip()

            row_kelas_id = sheet_kelas_id
            if idx_kelas is not None and idx_kelas < len(row) and row[idx_kelas] is not None:
                k_txt = str(row[idx_kelas]).strip()
                if k_txt:
                    row_kelas_id = _get_or_create_kelas(k_txt)

            smap = _get_siswa_map(row_kelas_id)
            siswa = smap.get(nama_str.lower())
            if not siswa and auto_tambah_siswa:
                sid = db.add_siswa("", "", nama_str, "L", row_kelas_id)
                siswa = {"id": sid, "nama": nama_str}
                smap[nama_str.lower()] = siswa
                summary.siswa_baru += 1

            if not siswa:
                summary.gagal.append(
                    f"[{sheet_name} baris {row_num}] Siswa '{nama_str}' tidak ditemukan"
                )
                continue

            parsed: list[tuple[int, str, float | None]] = []
            row_err = None
            for col_idx, (kdict, label) in col_mapping.items():
                val = row[col_idx] if col_idx < len(row) else None
                if val is None or str(val).strip() == "":
                    parsed.append((kdict["id"], label, None))
                    continue
                try:
                    num_val = float(val)
                except (TypeError, ValueError):
                    row_err = f"Kolom '{label}' bukan angka ({val})"
                    break
                if num_val < 0 or num_val > 100:
                    row_err = f"Kolom '{label}' di luar 0-100 ({num_val})"
                    break
                parsed.append((kdict["id"], label, num_val))

            if row_err:
                summary.gagal.append(f"[{sheet_name} baris {row_num}] {row_err}")
                continue

            for komp_id, label, num_val in parsed:
                db.upsert_nilai(
                    siswa_id=siswa["id"],
                    mapel_id=target_mapel_id,
                    tahun_ajaran_id=tahun_ajaran_id,
                    komponen_id=komp_id,
                    label=label,
                    nilai=num_val,
                )
            count_n += 1

        summary.nilai_berhasil += count_n
        summary.sheet_diproses.append(f"{sheet_name} (Nilai: {count_n} siswa)")

    return summary
