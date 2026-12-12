from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.calculator import Komponen, hitung_nilai_akhir
from app.database import Database
from app.ui.theme import icon_color_for_theme, set_btn_icon


class _StatCard(QFrame):
    def __init__(self, judul: str, nilai: str = "0", warna: str = "#1E40AF"):
        super().__init__()
        self.warna = warna
        self.setFrameShape(QFrame.Shape.StyledPanel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        self.lbl_judul = QLabel(judul)
        self.lbl_nilai = QLabel(nilai)
        layout.addWidget(self.lbl_judul)
        layout.addWidget(self.lbl_nilai)
        self.apply_theme("terang")

    def apply_theme(self, tema: str) -> None:
        bg = "#1E293B" if tema == "gelap" else "#FFFFFF"
        border = "#334155" if tema == "gelap" else "#E2E8F0"
        sub = "#94A3B8" if tema == "gelap" else "#64748B"
        self.setStyleSheet(
            f"""
            QFrame {{
                background: {bg};
                border: 1px solid {border};
                border-left: 5px solid {self.warna};
                border-radius: 6px;
            }}
            """
        )
        self.lbl_judul.setStyleSheet(f"color: {sub}; font-size: 12px; border: none; background: transparent;")
        self.lbl_nilai.setStyleSheet(
            f"color: {self.warna}; font-size: 24px; font-weight: bold; border: none; background: transparent;"
        )

    def set_value(self, nilai: str) -> None:
        self.lbl_nilai.setText(nilai)


class DashboardView(QWidget):
    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(14)

        header_row = QHBoxLayout()
        self.title = QLabel("Dashboard Ringkasan")
        self.title.setStyleSheet("font-size: 18px; font-weight: bold;")
        self.btn_refresh = QPushButton("Muat Ulang")
        self.btn_refresh.clicked.connect(self.refresh)
        header_row.addWidget(self.title)
        header_row.addStretch()
        header_row.addWidget(self.btn_refresh)
        root.addLayout(header_row)

        self.lbl_semester = QLabel("")
        self.lbl_semester.setWordWrap(True)
        root.addWidget(self.lbl_semester)

        grid = QGridLayout()
        grid.setSpacing(12)
        self.card_kelas = _StatCard("Jumlah Kelas", "0", "#2563EB")
        self.card_siswa = _StatCard("Jumlah Siswa", "0", "#0D9488")
        self.card_mapel = _StatCard("Mata Pelajaran", "0", "#7C3AED")
        self.card_belum = _StatCard("Nilai Belum Lengkap", "0", "#DC2626")

        # 2x2 grid agar tetap rapi & responsif di layar laptop kecil maupun lebar
        grid.addWidget(self.card_kelas, 0, 0)
        grid.addWidget(self.card_siswa, 0, 1)
        grid.addWidget(self.card_mapel, 1, 0)
        grid.addWidget(self.card_belum, 1, 1)
        root.addLayout(grid)

        self.lbl_info = QLabel(
            "Petunjuk cepat:\n"
            "1. Tambahkan Kelas dan Siswa di tab Siswa & Kelas.\n"
            "2. Tambahkan Mata Pelajaran dan KKM di tab Mata Pelajaran.\n"
            "3. Atur bobot komponen nilai di tab Pengaturan > Komponen Nilai.\n"
            "4. Isi nilai di tab Input Nilai atau impor dari Excel, lalu cetak raport di tab Raport PDF."
        )
        self.lbl_info.setWordWrap(True)
        root.addWidget(self.lbl_info)
        root.addStretch()

        scroll.setWidget(content)
        outer.addWidget(scroll)

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_refresh, "refresh", fg)
        for card in (self.card_kelas, self.card_siswa, self.card_mapel, self.card_belum):
            card.apply_theme(tema)
        if tema == "gelap":
            self.lbl_info.setStyleSheet(
                "background: #1E293B; border: 1px solid #334155; border-radius: 6px; padding: 12px; color: #CBD5E1;"
            )
            self.lbl_semester.setStyleSheet("font-size: 13px; color: #94A3B8;")
        else:
            self.lbl_info.setStyleSheet(
                "background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 12px; color: #334155;"
            )
            self.lbl_semester.setStyleSheet("font-size: 13px; color: #475569;")

    def refresh(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        ta = self.db.get_tahun_ajaran(ta_id)
        if ta:
            sem = "Ganjil (1)" if ta["semester"] == 1 else "Genap (2)"
            status = "TERKUNCI" if ta["terkunci"] else "Terbuka"
            self.lbl_semester.setText(
                f"Tahun Ajaran Aktif: {ta['nama']} — Semester {sem}  |  Status: {status}"
            )

        kelas_list = self.db.list_kelas(ta_id)
        mapel_list = self.db.list_mapel()
        total_siswa = 0
        belum_lengkap = 0

        komp_map: dict[int, list[Komponen]] = {}
        for m in mapel_list:
            kdicts = self.db.get_komponen_efektif(ta_id, m["id"])
            komp_map[m["id"]] = [
                Komponen(k["kode"], k["nama"], k["bobot"], k["metode"], bool(k["wajib"]))
                for k in kdicts
            ]

        for k in kelas_list:
            siswa_list = self.db.list_siswa(k["id"])
            total_siswa += len(siswa_list)
            for s in siswa_list:
                rows = self.db.get_nilai_siswa_semester(ta_id, s["id"])
                by_mapel: dict[int, dict[str, list[float]]] = {}
                for nr in rows:
                    by_mapel.setdefault(nr["mapel_id"], {}).setdefault(
                        nr["komponen_kode"], []
                    ).append(nr["nilai"])
                for m in mapel_list:
                    k_objs = komp_map.get(m["id"], [])
                    if not k_objs:
                        belum_lengkap += 1
                        continue
                    na = hitung_nilai_akhir(by_mapel.get(m["id"], {}), k_objs)
                    if na is None:
                        belum_lengkap += 1

        self.card_kelas.set_value(str(len(kelas_list)))
        self.card_siswa.set_value(str(total_siswa))
        self.card_mapel.set_value(str(len(mapel_list)))
        self.card_belum.set_value(str(belum_lengkap))
