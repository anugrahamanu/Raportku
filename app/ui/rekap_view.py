from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import Database
from app.pdf_report import _hitung_rekap_kelas
from app.ui.theme import icon_color_for_theme, set_btn_icon


class RekapView(QWidget):
    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.addWidget(QLabel("Kelas:"))
        self.cb_kelas = QComboBox()
        self.cb_kelas.setMinimumWidth(180)
        self.cb_kelas.currentIndexChanged.connect(self._load_rekap)
        top.addWidget(self.cb_kelas)

        self.btn_refresh = QPushButton("Muat Ulang")
        self.btn_refresh.clicked.connect(self._load_rekap)
        top.addWidget(self.btn_refresh)
        top.addStretch()
        root.addLayout(top)

        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table)

    def apply_theme(self, tema: str) -> None:
        set_btn_icon(self.btn_refresh, "refresh", icon_color_for_theme(tema))

    def refresh(self) -> None:
        ta_id = self.get_ta_id()
        cur = self.cb_kelas.currentData()
        self.cb_kelas.blockSignals(True)
        self.cb_kelas.clear()
        if ta_id:
            for k in self.db.list_kelas(ta_id):
                self.cb_kelas.addItem(k["nama"], k["id"])
        idx = self.cb_kelas.findData(cur)
        if idx >= 0:
            self.cb_kelas.setCurrentIndex(idx)
        self.cb_kelas.blockSignals(False)
        self._load_rekap()

    def _load_rekap(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        self.table.setRowCount(0)
        self.table.setColumnCount(0)
        if not (ta_id and kelas_id):
            return

        siswa_list, mapel_list, detail, ringkasan = _hitung_rekap_kelas(
            self.db, ta_id, kelas_id
        )
        headers = (
            ["Ranking", "Nama Siswa"]
            + [m["nama"] for m in mapel_list]
            + ["Total", "Rata-rata"]
        )
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(siswa_list))
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )

        # Urutkan tampil berdasarkan ranking
        siswa_urut = sorted(
            siswa_list, key=lambda s: (ringkasan[s["id"]]["ranking"], s["nama"].lower())
        )

        red_bg = QBrush(QColor("#FEE2E2"))
        red_fg = QBrush(QColor("#DC2626"))

        for r, s in enumerate(siswa_urut):
            sid = s["id"]
            ring = ringkasan[sid]
            it_rank = QTableWidgetItem(str(ring["ranking"]))
            it_rank.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, 0, it_rank)
            self.table.setItem(r, 1, QTableWidgetItem(s["nama"]))

            for m_idx, m in enumerate(mapel_list):
                d = detail[sid][m["id"]]
                na = d["nilai_akhir"]
                txt = f"{na} ({d['predikat']})" if na is not None else "-"
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if na is not None and not d["tuntas"]:
                    it.setBackground(red_bg)
                    it.setForeground(red_fg)
                self.table.setItem(r, 2 + m_idx, it)

            base = 2 + len(mapel_list)
            it_tot = QTableWidgetItem(str(ring["total"]))
            it_tot.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_avg = QTableWidgetItem(str(ring["rata_rata"]))
            it_avg.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, base, it_tot)
            self.table.setItem(r, base + 1, it_avg)
