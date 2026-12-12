from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import Database
from app.importer import import_siswa_excel
from app.ui.theme import icon_color_for_theme, set_btn_icon


class _KelasDialog(QDialog):
    def __init__(self, parent=None, nama: str = "", wali: str = ""):
        super().__init__(parent)
        self.setWindowTitle("Data Kelas")
        layout = QFormLayout(self)
        self.ed_nama = QLineEdit(nama)
        self.ed_nama.setPlaceholderText("Contoh: VII-A")
        self.ed_wali = QLineEdit(wali)
        self.ed_wali.setPlaceholderText("Nama Wali Kelas")
        layout.addRow("Nama Kelas:", self.ed_nama)
        layout.addRow("Wali Kelas:", self.ed_wali)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


class _SiswaDialog(QDialog):
    def __init__(
        self,
        kelas_list: list[dict],
        parent=None,
        data: dict | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle("Data Siswa")
        layout = QFormLayout(self)
        self.ed_nisn = QLineEdit(data.get("nisn", "") if data else "")
        self.ed_nama = QLineEdit(data["nama"] if data else "")
        self.cb_jk = QComboBox()
        self.cb_jk.addItems(["L", "P"])
        if data and data.get("jenis_kelamin") in ("L", "P"):
            self.cb_jk.setCurrentText(data["jenis_kelamin"])

        self.cb_kelas = QComboBox()
        for k in kelas_list:
            self.cb_kelas.addItem(k["nama"], k["id"])
        if data and data.get("kelas_id"):
            idx = self.cb_kelas.findData(data["kelas_id"])
            if idx >= 0:
                self.cb_kelas.setCurrentIndex(idx)

        layout.addRow("Nama Lengkap *:", self.ed_nama)
        layout.addRow("NISN:", self.ed_nisn)
        layout.addRow("Jenis Kelamin:", self.cb_jk)
        layout.addRow("Kelas:", self.cb_kelas)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


class SiswaView(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self.setAcceptDrops(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Bagian Kelas
        gb_kelas = QGroupBox("Manajemen Kelas")
        kl_layout = QHBoxLayout(gb_kelas)
        kl_layout.addWidget(QLabel("Filter Kelas:"))
        self.cb_kelas = QComboBox()
        self.cb_kelas.setMinimumWidth(180)
        self.cb_kelas.currentIndexChanged.connect(self._load_siswa)
        kl_layout.addWidget(self.cb_kelas)

        self.btn_add_kelas = QPushButton("Tambah Kelas")
        self.btn_add_kelas.clicked.connect(self._tambah_kelas)
        self.btn_edit_kelas = QPushButton("Ubah Kelas")
        self.btn_edit_kelas.clicked.connect(self._ubah_kelas)
        self.btn_del_kelas = QPushButton("Hapus Kelas")
        self.btn_del_kelas.clicked.connect(self._hapus_kelas)

        kl_layout.addWidget(self.btn_add_kelas)
        kl_layout.addWidget(self.btn_edit_kelas)
        kl_layout.addWidget(self.btn_del_kelas)
        kl_layout.addStretch()
        root.addWidget(gb_kelas)

        # Toolbar Siswa
        tb = QHBoxLayout()
        self.btn_add = QPushButton("Tambah Siswa")
        self.btn_add.setProperty("primary", True)
        self.btn_add.clicked.connect(self._tambah_siswa)
        self.btn_edit = QPushButton("Ubah Siswa")
        self.btn_edit.clicked.connect(self._ubah_siswa)
        self.btn_del = QPushButton("Hapus Siswa")
        self.btn_del.clicked.connect(self._hapus_siswa)
        self.btn_import = QPushButton("Import Excel")
        self.btn_import.clicked.connect(self._import_siswa)

        tb.addWidget(self.btn_add)
        tb.addWidget(self.btn_edit)
        tb.addWidget(self.btn_del)
        tb.addStretch()
        tb.addWidget(self.btn_import)
        root.addLayout(tb)

        # Tabel Siswa
        self.table = QTableWidget(0, 4)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(
            ["Nama Siswa", "NISN", "L/P", "Kelas"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._ubah_siswa)
        root.addWidget(self.table)

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_add_kelas, "add", fg)
        set_btn_icon(self.btn_edit_kelas, "edit", fg)
        set_btn_icon(self.btn_del_kelas, "delete", fg)
        set_btn_icon(self.btn_add, "add", "#FFFFFF")
        set_btn_icon(self.btn_edit, "edit", fg)
        set_btn_icon(self.btn_del, "delete", fg)
        set_btn_icon(self.btn_import, "excel", fg)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.toLocalFile().lower().endswith(".xlsx"):
                    event.acceptProposedAction()
                    return
        event.ignore()

    def dropEvent(self, event) -> None:
        for url in event.mimeData().urls():
            path = url.toLocalFile()
            if path.lower().endswith(".xlsx"):
                self._import_siswa_from_path(path)
                break

    def refresh(self) -> None:
        ta_id = self.get_ta_id()
        current_kelas = self.cb_kelas.currentData()
        self.cb_kelas.blockSignals(True)
        self.cb_kelas.clear()
        self.cb_kelas.addItem("Semua Kelas", None)
        if ta_id:
            for k in self.db.list_kelas(ta_id):
                wali = f" ({k['wali_kelas']})" if k["wali_kelas"] else ""
                self.cb_kelas.addItem(f"{k['nama']}{wali}", k["id"])
        idx = self.cb_kelas.findData(current_kelas)
        if idx >= 0:
            self.cb_kelas.setCurrentIndex(idx)
        self.cb_kelas.blockSignals(False)
        self._load_siswa()

    def _load_siswa(self) -> None:
        kelas_id = self.cb_kelas.currentData()
        siswa_list = self.db.list_siswa(kelas_id)
        self.table.setRowCount(len(siswa_list))
        for r, s in enumerate(siswa_list):
            item_nama = QTableWidgetItem(s["nama"])
            item_nama.setData(Qt.ItemDataRole.UserRole, s)
            self.table.setItem(r, 0, item_nama)
            self.table.setItem(r, 1, QTableWidgetItem(s.get("nisn") or ""))
            self.table.setItem(r, 2, QTableWidgetItem(s["jenis_kelamin"]))
            self.table.setItem(r, 3, QTableWidgetItem(s.get("nama_kelas") or ""))

    def _tambah_kelas(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        dlg = _KelasDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama kelas tidak boleh kosong.")
                return
            self.db.add_kelas(nama, dlg.ed_wali.text().strip(), ta_id)
            self.refresh()
            self.data_changed.emit()

    def _ubah_kelas(self) -> None:
        kelas_id = self.cb_kelas.currentData()
        if not kelas_id:
            QMessageBox.information(self, "Info", "Pilih salah satu kelas terlebih dahulu.")
            return
        ta_id = self.get_ta_id()
        kelas = next((k for k in self.db.list_kelas(ta_id) if k["id"] == kelas_id), None)
        if not kelas:
            return
        dlg = _KelasDialog(self, kelas["nama"], kelas.get("wali_kelas", ""))
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama kelas tidak boleh kosong.")
                return
            self.db.update_kelas(kelas_id, nama, dlg.ed_wali.text().strip())
            self.refresh()
            self.data_changed.emit()

    def _hapus_kelas(self) -> None:
        kelas_id = self.cb_kelas.currentData()
        if not kelas_id:
            QMessageBox.information(self, "Info", "Pilih salah satu kelas terlebih dahulu.")
            return
        ans = QMessageBox.question(
            self,
            "Konfirmasi",
            "Hapus kelas ini? Siswa di dalamnya tidak akan terhapus tetapi tidak memiliki kelas.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.db.delete_kelas(kelas_id)
            self.refresh()
            self.data_changed.emit()

    def _tambah_siswa(self) -> None:
        ta_id = self.get_ta_id()
        kelas_list = self.db.list_kelas(ta_id) if ta_id else []
        if not kelas_list:
            QMessageBox.warning(self, "Info", "Tambahkan minimal satu kelas terlebih dahulu.")
            return
        dlg = _SiswaDialog(kelas_list, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama wajib diisi.")
                return
            try:
                self.db.add_siswa(
                    "",
                    dlg.ed_nisn.text().strip(),
                    nama,
                    dlg.cb_jk.currentText(),
                    dlg.cb_kelas.currentData(),
                )
            except Exception as exc:
                QMessageBox.critical(self, "Gagal", f"Tidak dapat menyimpan siswa:\n{exc}")
                return
            self._load_siswa()
            self.data_changed.emit()

    def _selected_siswa(self) -> dict | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _ubah_siswa(self) -> None:
        siswa = self._selected_siswa()
        if not siswa:
            QMessageBox.information(self, "Info", "Pilih siswa yang ingin diubah.")
            return
        ta_id = self.get_ta_id()
        kelas_list = self.db.list_kelas(ta_id) if ta_id else []
        dlg = _SiswaDialog(kelas_list, self, siswa)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama wajib diisi.")
                return
            try:
                self.db.update_siswa(
                    siswa["id"],
                    siswa.get("nis", ""),
                    dlg.ed_nisn.text().strip(),
                    nama,
                    dlg.cb_jk.currentText(),
                    dlg.cb_kelas.currentData(),
                )
            except Exception as exc:
                QMessageBox.critical(self, "Gagal", f"Tidak dapat mengubah siswa:\n{exc}")
                return
            self._load_siswa()
            self.data_changed.emit()

    def _hapus_siswa(self) -> None:
        siswa = self._selected_siswa()
        if not siswa:
            QMessageBox.information(self, "Info", "Pilih siswa yang ingin dihapus.")
            return
        ans = QMessageBox.question(
            self,
            "Konfirmasi",
            f"Hapus siswa '{siswa['nama']}' beserta seluruh nilainya?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.db.delete_siswa(siswa["id"])
            self._load_siswa()
            self.data_changed.emit()

    def _import_siswa(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Excel Siswa", "", "Excel Files (*.xlsx)"
        )
        if path:
            self._import_siswa_from_path(path)

    def _import_siswa_from_path(self, path: str) -> None:
        kelas_id = self.cb_kelas.currentData()
        if not kelas_id:
            QMessageBox.warning(
                self,
                "Pilih Kelas",
                "Pilih kelas tujuan pada filter di atas sebelum mengimpor siswa.",
            )
            return
        try:
            res = import_siswa_excel(self.db, path, kelas_id)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Import", str(exc))
            return

        msg = f"Berhasil mengimpor {res.berhasil} siswa."
        if res.gagal:
            detail = "\n".join(f"Baris {r}: {err}" for r, err in res.gagal[:10])
            msg += f"\n\nGagal ({len(res.gagal)} baris):\n{detail}"
        QMessageBox.information(self, "Hasil Import Siswa", msg)
        self._load_siswa()
        self.data_changed.emit()
