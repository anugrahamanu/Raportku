from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import Database
from app.pdf_report import _hitung_rekap_kelas, cetak_raport_pdf
from app.ui.theme import icon_color_for_theme, set_btn_icon


class RaportView(QWidget):
    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        top = QHBoxLayout()
        top.addWidget(QLabel("Kelas:"))
        self.cb_kelas = QComboBox()
        self.cb_kelas.setMinimumWidth(150)
        self.cb_kelas.currentIndexChanged.connect(self._load_siswa)
        top.addWidget(self.cb_kelas)

        top.addWidget(QLabel("Siswa:"))
        self.cb_siswa = QComboBox()
        self.cb_siswa.setMinimumWidth(220)
        self.cb_siswa.currentIndexChanged.connect(self._load_preview)
        top.addWidget(self.cb_siswa)

        top.addStretch()

        self.btn_cetak_siswa = QPushButton("Cetak PDF Siswa")
        self.btn_cetak_siswa.setProperty("primary", True)
        self.btn_cetak_siswa.clicked.connect(self._cetak_siswa)
        top.addWidget(self.btn_cetak_siswa)

        self.btn_cetak_kelas = QPushButton("Cetak PDF Kelas")
        self.btn_cetak_kelas.clicked.connect(self._cetak_kelas)
        top.addWidget(self.btn_cetak_kelas)
        root.addLayout(top)

        self.lbl_ringkasan = QLabel("")
        self.lbl_ringkasan.setWordWrap(True)
        root.addWidget(self.lbl_ringkasan)

        self.table = QTableWidget(0, 5)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(
            ["Mata Pelajaran", "KKM", "Nilai Akhir", "Predikat", "Keterangan"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            4, QHeaderView.ResizeMode.Stretch
        )
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table)

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_cetak_siswa, "print", "#FFFFFF")
        set_btn_icon(self.btn_cetak_kelas, "print", fg)
        color = "#CBD5E1" if tema == "gelap" else "#334155"
        self.lbl_ringkasan.setStyleSheet(f"font-size: 13px; color: {color};")

    def refresh(self) -> None:
        ta_id = self.get_ta_id()
        cur_k = self.cb_kelas.currentData()
        self.cb_kelas.blockSignals(True)
        self.cb_kelas.clear()
        if ta_id:
            for k in self.db.list_kelas(ta_id):
                self.cb_kelas.addItem(k["nama"], k["id"])
        idx = self.cb_kelas.findData(cur_k)
        if idx >= 0:
            self.cb_kelas.setCurrentIndex(idx)
        self.cb_kelas.blockSignals(False)
        self._load_siswa()

    def _load_siswa(self) -> None:
        kelas_id = self.cb_kelas.currentData()
        self.cb_siswa.blockSignals(True)
        self.cb_siswa.clear()
        if kelas_id:
            for s in self.db.list_siswa(kelas_id):
                self.cb_siswa.addItem(s["nama"], s["id"])
        self.cb_siswa.blockSignals(False)
        self._load_preview()

    def _load_preview(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        siswa_id = self.cb_siswa.currentData()
        self.table.setRowCount(0)
        if not (ta_id and kelas_id and siswa_id):
            self.lbl_ringkasan.setText("Pilih kelas dan siswa untuk melihat pratinjau raport.")
            return

        siswa_list, mapel_list, detail, ringkasan = _hitung_rekap_kelas(
            self.db, ta_id, kelas_id
        )
        if siswa_id not in detail:
            return
        ring = ringkasan[siswa_id]
        self.lbl_ringkasan.setText(
            f"Total Nilai: {ring['total']}   |   Rata-rata: {ring['rata_rata']}   |   "
            f"Peringkat: {ring['ranking']} dari {len(siswa_list)} siswa"
        )

        self.table.setRowCount(len(mapel_list))
        for r, m in enumerate(mapel_list):
            d = detail[siswa_id][m["id"]]
            na = d["nilai_akhir"]
            self.table.setItem(r, 0, QTableWidgetItem(m["nama"]))
            it_kkm = QTableWidgetItem(str(m["kkm"]))
            it_kkm.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, 1, it_kkm)

            it_na = QTableWidgetItem(str(na) if na is not None else "Belum lengkap")
            it_na.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, 2, it_na)

            it_pred = QTableWidgetItem(d["predikat"])
            it_pred.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, 3, it_pred)

            ket = d["keterangan"]
            if na is not None and not d["tuntas"]:
                ket = f"{ket} (Belum Tuntas)"
            self.table.setItem(r, 4, QTableWidgetItem(ket))

    def _cetak_siswa(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        siswa_id = self.cb_siswa.currentData()
        if not (ta_id and kelas_id and siswa_id):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Raport PDF", "raport_siswa.pdf", "PDF Files (*.pdf)"
        )
        if not path:
            return
        try:
            cetak_raport_pdf(self.db, path, ta_id, kelas_id, siswa_id=siswa_id)
            QMessageBox.information(self, "Berhasil", f"Raport PDF disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Cetak PDF", str(exc))

    def _cetak_kelas(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        if not (ta_id and kelas_id):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Raport Satu Kelas (PDF)", "raport_kelas.pdf", "PDF Files (*.pdf)"
        )
        if not path:
            return
        try:
            cetak_raport_pdf(self.db, path, ta_id, kelas_id, siswa_id=None)
            QMessageBox.information(self, "Berhasil", f"Raport kelas disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Cetak PDF", str(exc))
