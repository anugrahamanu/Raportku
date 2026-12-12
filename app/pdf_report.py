from datetime import date
from decimal import Decimal
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.calculator import (
    Komponen,
    buat_ranking,
    hitung_nilai_akhir,
    tentukan_predikat,
)
from app.database import Database


def _hitung_rekap_kelas(
    db: Database, tahun_ajaran_id: int, kelas_id: int
) -> tuple[list[dict], list[dict], dict[int, dict[int, dict]], dict[int, dict]]:
    """
    Menghitung rekap seluruh siswa dalam satu kelas untuk satu semester.
    Mengembalikan:
    - siswa_list
    - mapel_list
    - detail[siswa_id][mapel_id] = {nilai_akhir, predikat, keterangan, tuntas}
    - ringkasan[siswa_id] = {total, rata_rata, ranking}
    """
    siswa_list = db.list_siswa(kelas_id)
    mapel_list = db.list_mapel()
    predikat_list = db.list_predikat()
    desimal = int(db.get_pengaturan("pembulatan", "0"))

    komp_per_mapel: dict[int, list[Komponen]] = {}
    for m in mapel_list:
        kdicts = db.get_komponen_efektif(tahun_ajaran_id, m["id"])
        komp_per_mapel[m["id"]] = [
            Komponen(k["kode"], k["nama"], k["bobot"], k["metode"], bool(k["wajib"]))
            for k in kdicts
        ]

    detail: dict[int, dict[int, dict]] = {}
    rata_map: dict[int, Decimal] = {}
    total_map: dict[int, Decimal] = {}
    nama_map: dict[int, str] = {}

    for s in siswa_list:
        sid = s["id"]
        nama_map[sid] = s["nama"]
        detail[sid] = {}
        nilai_rows = db.get_nilai_siswa_semester(tahun_ajaran_id, sid)

        by_mapel: dict[int, dict[str, list[float]]] = {}
        for nr in nilai_rows:
            by_mapel.setdefault(nr["mapel_id"], {}).setdefault(
                nr["komponen_kode"], []
            ).append(nr["nilai"])

        nilai_valid: list[Decimal] = []
        for m in mapel_list:
            mid = m["id"]
            k_objs = komp_per_mapel.get(mid, [])
            if not k_objs:
                akhir = None
            else:
                akhir = hitung_nilai_akhir(
                    by_mapel.get(mid, {}), k_objs, desimal=desimal
                )
            if akhir is not None:
                huruf, ket = tentukan_predikat(akhir, predikat_list)
                tuntas = akhir >= Decimal(str(m["kkm"]))
                nilai_valid.append(akhir)
                detail[sid][mid] = {
                    "nilai_akhir": akhir,
                    "predikat": huruf,
                    "keterangan": ket,
                    "tuntas": tuntas,
                }
            else:
                detail[sid][mid] = {
                    "nilai_akhir": None,
                    "predikat": "-",
                    "keterangan": "Belum lengkap",
                    "tuntas": False,
                }

        total = sum(nilai_valid, Decimal(0))
        rata = (total / Decimal(len(nilai_valid))) if nilai_valid else Decimal(0)
        total_map[sid] = total
        rata_map[sid] = rata

    ranking_map = buat_ranking(rata_map, total_map, nama_map)
    ringkasan: dict[int, dict] = {}
    for s in siswa_list:
        sid = s["id"]
        ringkasan[sid] = {
            "total": total_map[sid],
            "rata_rata": rata_map[sid].quantize(Decimal("0.01")),
            "ranking": ranking_map.get(sid, "-"),
        }

    return siswa_list, mapel_list, detail, ringkasan


def _build_siswa_elements(
    siswa: dict,
    kelas: dict,
    ta: dict,
    mapel_list: list[dict],
    detail_siswa: dict[int, dict],
    ringkasan_siswa: dict,
    jumlah_siswa: int,
    pengaturan: dict[str, str],
) -> list:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "RaportTitle",
        parent=styles["Heading1"],
        alignment=1,
        fontSize=14,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "RaportSubtitle",
        parent=styles["Normal"],
        alignment=1,
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    normal = styles["Normal"]
    normal.fontSize = 9.5

    elements = []

    # Header sekolah (+ logo jika ada)
    logo_path = pengaturan.get("logo_path", "").strip()
    nama_sekolah = pengaturan.get("nama_sekolah", "Sekolah")
    alamat_sekolah = pengaturan.get("alamat_sekolah", "")

    if logo_path and Path(logo_path).exists():
        try:
            img = Image(logo_path, width=1.8 * cm, height=1.8 * cm)
            header_tbl = Table(
                [
                    [
                        img,
                        [
                            Paragraph(f"<b>{nama_sekolah}</b>", title_style),
                            Paragraph(alamat_sekolah, subtitle_style),
                        ],
                    ]
                ],
                colWidths=[2.2 * cm, 14.8 * cm],
            )
            header_tbl.setStyle(
                TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")])
            )
            elements.append(header_tbl)
        except Exception:
            elements.append(Paragraph(f"<b>{nama_sekolah}</b>", title_style))
            elements.append(Paragraph(alamat_sekolah, subtitle_style))
    else:
        elements.append(Paragraph(f"<b>{nama_sekolah}</b>", title_style))
        elements.append(Paragraph(alamat_sekolah, subtitle_style))

    elements.append(
        Paragraph("<b>LAPORAN HASIL BELAJAR (RAPORT)</b>", title_style)
    )
    elements.append(Spacer(1, 0.3 * cm))

    # Identitas siswa
    sem_text = "Ganjil (1)" if ta["semester"] == 1 else "Genap (2)"
    info_data = [
        ["Nama Peserta Didik", f": {siswa['nama']}", "Kelas", f": {kelas['nama']}"],
        ["NISN", f": {siswa.get('nisn') or '-'}", "Semester", f": {sem_text}"],
        ["Jenis Kelamin", f": {'Laki-laki' if siswa['jenis_kelamin'] == 'L' else 'Perempuan'}", "Tahun Ajaran", f": {ta['nama']}"],
    ]
    info_tbl = Table(info_data, colWidths=[3.5 * cm, 6.2 * cm, 2.8 * cm, 4.5 * cm])
    info_tbl.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(info_tbl)
    elements.append(Spacer(1, 0.4 * cm))

    # Tabel nilai
    table_data = [["No", "Mata Pelajaran", "KKM", "Nilai Akhir", "Predikat", "Keterangan"]]
    for idx, m in enumerate(mapel_list, start=1):
        d = detail_siswa.get(m["id"], {})
        na = d.get("nilai_akhir")
        na_str = str(na) if na is not None else "Belum lengkap"
        ket = d.get("keterangan", "")
        if na is not None and not d.get("tuntas", True):
            ket = f"{ket} (Belum Tuntas)"
        table_data.append(
            [str(idx), m["nama"], str(m["kkm"]), na_str, d.get("predikat", "-"), ket]
        )

    nilai_tbl = Table(
        table_data,
        colWidths=[1.0 * cm, 6.5 * cm, 1.5 * cm, 2.3 * cm, 1.8 * cm, 3.9 * cm],
        repeatRows=1,
    )
    tbl_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (4, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]
    for row_idx, m in enumerate(mapel_list, start=1):
        d = detail_siswa.get(m["id"], {})
        if d.get("nilai_akhir") is not None and not d.get("tuntas", True):
            tbl_style.append(
                ("TEXTCOLOR", (3, row_idx), (3, row_idx), colors.HexColor("#DC2626"))
            )
            tbl_style.append(
                ("FONTNAME", (3, row_idx), (3, row_idx), "Helvetica-Bold")
            )
    nilai_tbl.setStyle(TableStyle(tbl_style))
    elements.append(nilai_tbl)
    elements.append(Spacer(1, 0.4 * cm))

    # Ringkasan total, rata-rata, ranking
    summary_data = [
        ["Total Nilai", str(ringkasan_siswa["total"])],
        ["Rata-rata", str(ringkasan_siswa["rata_rata"])],
        ["Peringkat Kelas", f"{ringkasan_siswa['ranking']} dari {jumlah_siswa} siswa"],
    ]
    sum_tbl = Table(summary_data, colWidths=[4.0 * cm, 5.0 * cm], hAlign="LEFT")
    sum_tbl.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F1F5F9")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(sum_tbl)
    elements.append(Spacer(1, 1.0 * cm))

    # Tanda tangan
    kota = pengaturan.get("kota_cetak", "Jakarta")
    tgl_str = date.today().strftime("%d-%m-%Y")
    kepsek = pengaturan.get("kepala_sekolah", "")
    nip_kepsek = pengaturan.get("nip_kepala_sekolah", "")
    wali = kelas.get("wali_kelas") or ".........................."

    ttd_data = [
        ["Mengetahui,", "", f"{kota}, {tgl_str}"],
        ["Kepala Sekolah", "", "Wali Kelas"],
        ["", "", ""],
        ["", "", ""],
        [f"<b>{kepsek}</b>" if kepsek else "..........................", "", f"<b>{wali}</b>"],
        [f"NIP. {nip_kepsek}" if nip_kepsek else "", "", ""],
    ]
    # Gunakan Paragraph agar tag <b> dirender
    ttd_rows = [
        [Paragraph(cell, normal) for cell in row] for row in ttd_data
    ]
    ttd_tbl = Table(ttd_rows, colWidths=[6.0 * cm, 5.0 * cm, 6.0 * cm])
    ttd_tbl.setStyle(
        TableStyle(
            [
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]
        )
    )
    elements.append(ttd_tbl)
    return elements


def cetak_raport_pdf(
    db: Database,
    dest_path: str | Path,
    tahun_ajaran_id: int,
    kelas_id: int,
    siswa_id: int | None = None,
) -> Path:
    """
    Mencetak raport PDF untuk satu siswa (jika siswa_id diberikan)
    atau seluruh siswa dalam satu kelas (jika siswa_id is None).
    """
    ta = db.get_tahun_ajaran(tahun_ajaran_id)
    kelas_list = [k for k in db.list_kelas() if k["id"] == kelas_id]
    if not ta or not kelas_list:
        raise ValueError("Tahun ajaran atau kelas tidak ditemukan.")
    kelas = kelas_list[0]
    pengaturan = db.get_all_pengaturan()

    siswa_list, mapel_list, detail, ringkasan = _hitung_rekap_kelas(
        db, tahun_ajaran_id, kelas_id
    )
    if siswa_id is not None:
        target_siswa = [s for s in siswa_list if s["id"] == siswa_id]
    else:
        target_siswa = siswa_list

    if not target_siswa:
        raise ValueError("Tidak ada siswa untuk dicetak.")

    dest = Path(dest_path)
    doc = SimpleDocTemplate(
        str(dest),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=1.8 * cm,
        bottomMargin=1.8 * cm,
    )

    story = []
    for idx, s in enumerate(target_siswa):
        if idx > 0:
            story.append(PageBreak())
        story.extend(
            _build_siswa_elements(
                siswa=s,
                kelas=kelas,
                ta=ta,
                mapel_list=mapel_list,
                detail_siswa=detail[s["id"]],
                ringkasan_siswa=ringkasan[s["id"]],
                jumlah_siswa=len(siswa_list),
                pengaturan=pengaturan,
            )
        )

    doc.build(story)
    return dest


def cetak_legger_pdf(
    db: Database,
    dest_path: str | Path,
    tahun_ajaran_id: int,
    kelas_id: int,
    mapel_id: int,
) -> Path:
    """Mencetak tabel Legger Nilai satu kelas untuk satu mata pelajaran ke PDF siap print."""
    from reportlab.lib.pagesizes import landscape

    ta = db.get_tahun_ajaran(tahun_ajaran_id)
    kelas_list = [k for k in db.list_kelas() if k["id"] == kelas_id]
    mapel_list = [m for m in db.list_mapel() if m["id"] == mapel_id]
    if not (ta and kelas_list and mapel_list):
        raise ValueError("Tahun ajaran, kelas, atau mata pelajaran tidak ditemukan.")

    kelas = kelas_list[0]
    mapel = mapel_list[0]
    pengaturan = db.get_all_pengaturan()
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

    col_defs: list[tuple[dict, str]] = []
    headers = ["No", "Nama Siswa"]
    for k in komp_list:
        for lbl in labels_per_komp[k["id"]]:
            col_defs.append((k, lbl))
            headers.append(lbl)
    headers.extend(["Nilai Raport", "Predikat", "Status"])

    komp_objs = [
        Komponen(k["kode"], k["nama"], k["bobot"], k["metode"], bool(k["wajib"]))
        for k in komp_list
    ]

    table_data = [headers]
    kkm = int(mapel["kkm"])
    nilai_akhir_valid: list[Decimal] = []
    unpassed_rows: list[int] = []

    for idx, s in enumerate(siswa_list, start=1):
        row = [str(idx), s["nama"]]
        nilai_dict: dict[str, list[float]] = {}
        for k, lbl in col_defs:
            v = nilai_map.get((s["id"], k["id"], lbl))
            row.append(f"{v:g}" if v is not None else "-")
            if v is not None:
                nilai_dict.setdefault(k["kode"], []).append(v)

        akhir = hitung_nilai_akhir(nilai_dict, komp_objs, desimal=desimal)
        if akhir is not None:
            huruf, _ = tentukan_predikat(akhir, predikat_list)
            tuntas = akhir >= Decimal(str(kkm))
            nilai_akhir_valid.append(akhir)
            if not tuntas:
                unpassed_rows.append(idx)
            row.extend([str(akhir), huruf, "Tuntas" if tuntas else "Belum Tuntas"])
        else:
            row.extend(["-", "-", "Belum lengkap"])
        table_data.append(row)

    dest = Path(dest_path)
    page_size = landscape(A4) if len(headers) > 8 else A4
    doc = SimpleDocTemplate(
        str(dest),
        pagesize=page_size,
        leftMargin=1.5 * cm,
        rightMargin=1.5 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("LeggerTitle", parent=styles["Heading1"], alignment=1, fontSize=13, spaceAfter=2)
    sub_style = ParagraphStyle("LeggerSub", parent=styles["Normal"], alignment=1, fontSize=9, textColor=colors.HexColor("#475569"), spaceAfter=10)

    sem_text = "Ganjil (1)" if ta["semester"] == 1 else "Genap (2)"
    story = [
        Paragraph(f"<b>LEGGER NILAI — {mapel['nama'].upper()}</b>", title_style),
        Paragraph(
            f"{pengaturan.get('nama_sekolah', 'Sekolah')}  |  Kelas: {kelas['nama']}  |  "
            f"KKM: {kkm}  |  Tahun Ajaran: {ta['nama']} ({sem_text})",
            sub_style,
        ),
    ]

    tbl = Table(table_data, repeatRows=1)
    tbl_style = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ALIGN", (0, 0), (0, -1), "CENTER"),
        ("ALIGN", (2, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
    ]
    na_col = len(headers) - 3
    for r_idx in unpassed_rows:
        tbl_style.append(("TEXTCOLOR", (na_col, r_idx), (na_col + 2, r_idx), colors.HexColor("#DC2626")))
        tbl_style.append(("FONTNAME", (na_col, r_idx), (na_col, r_idx), "Helvetica-Bold"))
    tbl.setStyle(TableStyle(tbl_style))
    story.append(tbl)
    story.append(Spacer(1, 0.4 * cm))

    if nilai_akhir_valid:
        avg = (sum(nilai_akhir_valid) / Decimal(len(nilai_akhir_valid))).quantize(Decimal("0.01"))
        tuntas_cnt = len(nilai_akhir_valid) - len(unpassed_rows)
        story.append(
            Paragraph(
                f"<b>Ringkasan:</b> Jumlah Siswa: {len(siswa_list)}  |  Rata-rata: {avg}  |  "
                f"Tertinggi: {max(nilai_akhir_valid)}  |  Terendah: {min(nilai_akhir_valid)}  |  "
                f"Tuntas: {tuntas_cnt}/{len(nilai_akhir_valid)}",
                styles["Normal"],
            )
        )

    doc.build(story)
    return dest

