from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.database import Database
from app.ui.theme import icon_color_for_theme, set_btn_icon


class _MapelDialog(QDialog):
    def __init__(self, parent=None, data: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle("Mata Pelajaran")
        layout = QFormLayout(self)
        self.ed_nama = QLineEdit(data["nama"] if data else "")
        self.ed_nama.setPlaceholderText("Contoh: Matematika")
        self.sp_kkm = QSpinBox()
        self.sp_kkm.setRange(0, 100)
        self.sp_kkm.setValue(int(data["kkm"]) if data else 70)
        self.sp_urutan = QSpinBox()
        self.sp_urutan.setRange(0, 999)
        self.sp_urutan.setValue(int(data["urutan"]) if data else 0)

        layout.addRow("Nama Mapel *:", self.ed_nama)
        layout.addRow("KKM / KKTP:", self.sp_kkm)
        layout.addRow("Urutan di Raport:", self.sp_urutan)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


class MapelView(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        tb = QHBoxLayout()
        self.btn_add = QPushButton("Tambah Mapel")
        self.btn_add.setProperty("primary", True)
        self.btn_add.clicked.connect(self._tambah)
        self.btn_edit = QPushButton("Ubah Mapel")
        self.btn_edit.clicked.connect(self._ubah)
        self.btn_del = QPushButton("Hapus Mapel")
        self.btn_del.clicked.connect(self._hapus)
        tb.addWidget(self.btn_add)
        tb.addWidget(self.btn_edit)
        tb.addWidget(self.btn_del)
        tb.addStretch()
        root.addLayout(tb)

        self.table = QTableWidget(0, 3)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalHeaderLabels(["Urutan", "Nama Mata Pelajaran", "KKM"])
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.doubleClicked.connect(self._ubah)
        root.addWidget(self.table)

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_add, "add", "#FFFFFF")
        set_btn_icon(self.btn_edit, "edit", fg)
        set_btn_icon(self.btn_del, "delete", fg)

    def refresh(self) -> None:
        items = self.db.list_mapel()
        self.table.setRowCount(len(items))
        for r, m in enumerate(items):
            it_urutan = QTableWidgetItem(str(m["urutan"]))
            it_urutan.setData(Qt.ItemDataRole.UserRole, m)
            it_urutan.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, 0, it_urutan)
            self.table.setItem(r, 1, QTableWidgetItem(m["nama"]))
            it_kkm = QTableWidgetItem(str(m["kkm"]))
            it_kkm.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, 2, it_kkm)

    def _selected(self) -> dict | None:
        row = self.table.currentRow()
        if row < 0:
            return None
        it = self.table.item(row, 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _tambah(self) -> None:
        dlg = _MapelDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama mata pelajaran tidak boleh kosong.")
                return
            self.db.add_mapel(nama, dlg.sp_kkm.value(), dlg.sp_urutan.value())
            self.refresh()
            self.data_changed.emit()

    def _ubah(self) -> None:
        m = self._selected()
        if not m:
            QMessageBox.information(self, "Info", "Pilih mata pelajaran yang ingin diubah.")
            return
        dlg = _MapelDialog(self, m)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama mata pelajaran tidak boleh kosong.")
                return
            self.db.update_mapel(m["id"], nama, dlg.sp_kkm.value(), dlg.sp_urutan.value())
            self.refresh()
            self.data_changed.emit()

    def _hapus(self) -> None:
        m = self._selected()
        if not m:
            QMessageBox.information(self, "Info", "Pilih mata pelajaran yang ingin dihapus.")
            return
        ans = QMessageBox.question(
            self,
            "Konfirmasi",
            f"Hapus mata pelajaran '{m['nama']}' beserta seluruh nilainya?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.db.delete_mapel(m["id"])
            self.refresh()
            self.data_changed.emit()
