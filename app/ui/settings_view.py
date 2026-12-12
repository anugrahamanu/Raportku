from datetime import date
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.calculator import Predikat
from app.database import Database
from app.ui.komponen_editor import KomponenEditor
from app.ui.theme import icon_color_for_theme, set_btn_icon


class _TahunAjaranDialog(QDialog):
    def __init__(self, parent=None, nama: str = "2026/2027", semester: int = 1):
        super().__init__(parent)
        self.setWindowTitle("Tahun Ajaran / Semester")
        layout = QFormLayout(self)
        self.ed_nama = QLineEdit(nama)
        self.cb_sem = QComboBox()
        self.cb_sem.addItem("Ganjil (1)", 1)
        self.cb_sem.addItem("Genap (2)", 2)
        idx = self.cb_sem.findData(int(semester))
        if idx >= 0:
            self.cb_sem.setCurrentIndex(idx)
        layout.addRow("Tahun Ajaran:", self.ed_nama)
        layout.addRow("Semester:", self.cb_sem)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


class SettingsView(QWidget):
    settings_changed = Signal()

    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)

        self.tabs = QTabWidget()

        # 1. Komponen Nilai
        self.komponen_editor = KomponenEditor(self.db, self.get_ta_id)
        self.komponen_editor.komponen_saved.connect(self.settings_changed.emit)
        self.tabs.addTab(self.komponen_editor, "Komponen Nilai")

        # 2. Predikat
        self.tabs.addTab(self._build_predikat_tab(), "Predikat")

        # 3. Tahun Ajaran & Kunci Semester
        self.tabs.addTab(self._build_ta_tab(), "Tahun Ajaran & Semester")

        # 4. Identitas Sekolah, Pembulatan & Backup
        self.tabs.addTab(self._build_umum_tab(), "Sekolah & Backup")

        root.addWidget(self.tabs)

    # --- Predikat ---
    def _build_predikat_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)
        self.tbl_pred = QTableWidget(0, 3)
        self.tbl_pred.setHorizontalHeaderLabels(["Batas Minimum", "Huruf", "Keterangan"])
        self.tbl_pred.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.Stretch
        )
        layout.addWidget(self.tbl_pred)

        tb = QHBoxLayout()
        self.btn_add_pred = QPushButton("Tambah Predikat")
        self.btn_add_pred.clicked.connect(self._add_pred_row)
        self.btn_del_pred = QPushButton("Hapus Baris")
        self.btn_del_pred.clicked.connect(self._del_pred_row)
        self.btn_save_pred = QPushButton("Simpan Predikat")
        self.btn_save_pred.setProperty("primary", True)
        self.btn_save_pred.clicked.connect(self._save_pred)
        tb.addWidget(self.btn_add_pred)
        tb.addWidget(self.btn_del_pred)
        tb.addStretch()
        tb.addWidget(self.btn_save_pred)
        layout.addLayout(tb)
        return w

    def _load_predikat(self) -> None:
        preds = self.db.list_predikat()
        self.tbl_pred.setRowCount(len(preds))
        for r, p in enumerate(preds):
            self.tbl_pred.setItem(r, 0, QTableWidgetItem(f"{p.batas_min:g}"))
            self.tbl_pred.setItem(r, 1, QTableWidgetItem(p.huruf))
            self.tbl_pred.setItem(r, 2, QTableWidgetItem(p.keterangan))

    def _add_pred_row(self) -> None:
        r = self.tbl_pred.rowCount()
        self.tbl_pred.insertRow(r)
        self.tbl_pred.setItem(r, 0, QTableWidgetItem("0"))
        self.tbl_pred.setItem(r, 1, QTableWidgetItem(""))
        self.tbl_pred.setItem(r, 2, QTableWidgetItem(""))

    def _del_pred_row(self) -> None:
        r = self.tbl_pred.currentRow()
        if r >= 0:
            self.tbl_pred.removeRow(r)

    def _save_pred(self) -> None:
        daftar: list[Predikat] = []
        for r in range(self.tbl_pred.rowCount()):
            b_txt = (self.tbl_pred.item(r, 0).text() if self.tbl_pred.item(r, 0) else "").strip()
            h_txt = (self.tbl_pred.item(r, 1).text() if self.tbl_pred.item(r, 1) else "").strip()
            k_txt = (self.tbl_pred.item(r, 2).text() if self.tbl_pred.item(r, 2) else "").strip()
            if not h_txt:
                QMessageBox.warning(self, "Validasi", f"Huruf predikat baris {r + 1} kosong.")
                return
            try:
                batas = float(b_txt)
            except ValueError:
                QMessageBox.warning(self, "Validasi", f"Batas minimum baris {r + 1} bukan angka.")
                return
            daftar.append(Predikat(batas, h_txt, k_txt))
        try:
            self.db.save_predikat(daftar)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal", str(exc))
            return
        QMessageBox.information(self, "Tersimpan", "Pengaturan predikat disimpan.")
        self._load_predikat()
        self.settings_changed.emit()

    # --- Tahun Ajaran ---
    def _build_ta_tab(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout(w)

        tb = QHBoxLayout()
        self.btn_add_ta = QPushButton("Tambah Semester")
        self.btn_add_ta.setProperty("primary", True)
        self.btn_add_ta.clicked.connect(self._add_ta)
        self.btn_edit_ta = QPushButton("Ubah")
        self.btn_edit_ta.clicked.connect(self._edit_ta)
        self.btn_del_ta = QPushButton("Hapus")
        self.btn_del_ta.clicked.connect(self._del_ta)
        self.btn_aktif_ta = QPushButton("Jadikan Aktif")
        self.btn_aktif_ta.clicked.connect(self._aktifkan_ta)
        self.btn_kunci_ta = QPushButton("Kunci / Buka Kunci")
        self.btn_kunci_ta.clicked.connect(self._toggle_kunci_ta)
        tb.addWidget(self.btn_add_ta)
        tb.addWidget(self.btn_edit_ta)
        tb.addWidget(self.btn_del_ta)
        tb.addWidget(self.btn_aktif_ta)
        tb.addWidget(self.btn_kunci_ta)
        tb.addStretch()
        layout.addLayout(tb)

        self.tbl_ta = QTableWidget(0, 4)
        self.tbl_ta.setHorizontalHeaderLabels(["Tahun Ajaran", "Semester", "Aktif", "Status Kunci"])
        self.tbl_ta.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.tbl_ta.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tbl_ta.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl_ta.doubleClicked.connect(self._edit_ta)
        layout.addWidget(self.tbl_ta)
        return w

    def _load_ta(self) -> None:
        items = self.db.list_tahun_ajaran()
        self.tbl_ta.setRowCount(len(items))
        for r, ta in enumerate(items):
            it0 = QTableWidgetItem(ta["nama"])
            it0.setData(Qt.ItemDataRole.UserRole, ta)
            self.tbl_ta.setItem(r, 0, it0)
            sem = "Ganjil (1)" if ta["semester"] == 1 else "Genap (2)"
            self.tbl_ta.setItem(r, 1, QTableWidgetItem(sem))
            self.tbl_ta.setItem(r, 2, QTableWidgetItem("Ya" if ta["aktif"] else "-"))
            self.tbl_ta.setItem(
                r, 3, QTableWidgetItem("TERKUNCI" if ta["terkunci"] else "Terbuka")
            )

    def _selected_ta(self) -> dict | None:
        r = self.tbl_ta.currentRow()
        if r < 0:
            return None
        it = self.tbl_ta.item(r, 0)
        return it.data(Qt.ItemDataRole.UserRole) if it else None

    def _add_ta(self) -> None:
        dlg = _TahunAjaranDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                return
            self.db.add_tahun_ajaran(nama, dlg.cb_sem.currentData(), aktif=False)
            self._load_ta()
            self.settings_changed.emit()

    def _edit_ta(self) -> None:
        ta = self._selected_ta()
        if not ta:
            QMessageBox.information(self, "Info", "Pilih semester yang ingin diubah.")
            return
        dlg = _TahunAjaranDialog(self, ta["nama"], ta["semester"])
        if dlg.exec() == QDialog.DialogCode.Accepted:
            nama = dlg.ed_nama.text().strip()
            if not nama:
                QMessageBox.warning(self, "Validasi", "Nama tahun ajaran tidak boleh kosong.")
                return
            self.db.update_tahun_ajaran(ta["id"], nama, dlg.cb_sem.currentData())
            self._load_ta()
            self.settings_changed.emit()

    def _del_ta(self) -> None:
        ta = self._selected_ta()
        if not ta:
            QMessageBox.information(self, "Info", "Pilih semester yang ingin dihapus.")
            return
        sem = "Ganjil" if ta["semester"] == 1 else "Genap"
        ans = QMessageBox.question(
            self,
            "Konfirmasi Hapus Semester",
            f"Hapus Tahun Ajaran '{ta['nama']} - {sem}' beserta seluruh kelas dan nilainya di semester ini?",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.delete_tahun_ajaran(ta["id"])
        except Exception as exc:
            QMessageBox.warning(self, "Tidak Dapat Dihapus", str(exc))
            return
        self._load_ta()
        self.settings_changed.emit()

    def _aktifkan_ta(self) -> None:
        ta = self._selected_ta()
        if not ta:
            return
        self.db.set_tahun_ajaran_aktif(ta["id"])
        self._load_ta()
        self.settings_changed.emit()

    def _toggle_kunci_ta(self) -> None:
        ta = self._selected_ta()
        if not ta:
            return
        baru = not bool(ta["terkunci"])
        self.db.set_tahun_ajaran_terkunci(ta["id"], baru)
        self._load_ta()
        self.settings_changed.emit()

    # --- Sekolah, Pembulatan, Backup ---
    def _build_umum_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        w = QWidget()
        layout = QVBoxLayout(w)
        form = QFormLayout()

        self.ed_sekolah = QLineEdit()
        self.ed_alamat = QLineEdit()
        self.ed_kepsek = QLineEdit()
        self.ed_nip = QLineEdit()
        self.ed_kota = QLineEdit()

        logo_row = QHBoxLayout()
        self.ed_logo = QLineEdit()
        self.btn_logo = QPushButton("Pilih Logo...")
        self.btn_logo.clicked.connect(self._pilih_logo)
        logo_row.addWidget(self.ed_logo)
        logo_row.addWidget(self.btn_logo)

        self.sp_desimal = QSpinBox()
        self.sp_desimal.setRange(0, 2)

        self.ed_update_url = QLineEdit()
        self.ed_update_url.setPlaceholderText("https://raw.githubusercontent.com/.../version.json")

        form.addRow("Nama Sekolah:", self.ed_sekolah)
        form.addRow("Alamat Sekolah:", self.ed_alamat)
        form.addRow("Kepala Sekolah:", self.ed_kepsek)
        form.addRow("NIP Kepala Sekolah:", self.ed_nip)
        form.addRow("Kota Cetak Raport:", self.ed_kota)
        form.addRow("Logo Sekolah (PNG/JPG):", logo_row)
        form.addRow("Desimal Pembulatan (0–2):", self.sp_desimal)
        form.addRow("URL Cek Update (opsional):", self.ed_update_url)
        layout.addLayout(form)

        self.btn_save_umum = QPushButton("Simpan Pengaturan Sekolah")
        self.btn_save_umum.setProperty("primary", True)
        self.btn_save_umum.clicked.connect(self._save_umum)
        layout.addWidget(self.btn_save_umum, alignment=Qt.AlignmentFlag.AlignLeft)

        layout.addSpacing(16)
        self.lbl_db = QLabel(f"Lokasi Database: {self.db.db_path}")
        self.lbl_db.setWordWrap(True)
        layout.addWidget(self.lbl_db)

        bk_row = QHBoxLayout()
        self.btn_backup = QPushButton("Backup Database...")
        self.btn_backup.clicked.connect(self._backup_db)
        self.btn_restore = QPushButton("Restore Database...")
        self.btn_restore.clicked.connect(self._restore_db)
        bk_row.addWidget(self.btn_backup)
        bk_row.addWidget(self.btn_restore)
        bk_row.addStretch()
        layout.addLayout(bk_row)
        layout.addStretch()
        scroll.setWidget(w)
        return scroll

    def _load_umum(self) -> None:
        cfg = self.db.get_all_pengaturan()
        self.ed_sekolah.setText(cfg.get("nama_sekolah", ""))
        self.ed_alamat.setText(cfg.get("alamat_sekolah", ""))
        self.ed_kepsek.setText(cfg.get("kepala_sekolah", ""))
        self.ed_nip.setText(cfg.get("nip_kepala_sekolah", ""))
        self.ed_kota.setText(cfg.get("kota_cetak", ""))
        self.ed_logo.setText(cfg.get("logo_path", ""))
        self.sp_desimal.setValue(int(cfg.get("pembulatan", "0")))
        self.ed_update_url.setText(cfg.get("update_url", ""))

    def _pilih_logo(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Logo Sekolah", "", "Gambar (*.png *.jpg *.jpeg)"
        )
        if path:
            self.ed_logo.setText(path)

    def _save_umum(self) -> None:
        self.db.set_pengaturan("nama_sekolah", self.ed_sekolah.text().strip())
        self.db.set_pengaturan("alamat_sekolah", self.ed_alamat.text().strip())
        self.db.set_pengaturan("kepala_sekolah", self.ed_kepsek.text().strip())
        self.db.set_pengaturan("nip_kepala_sekolah", self.ed_nip.text().strip())
        self.db.set_pengaturan("kota_cetak", self.ed_kota.text().strip())
        self.db.set_pengaturan("logo_path", self.ed_logo.text().strip())
        self.db.set_pengaturan("pembulatan", str(self.sp_desimal.value()))
        self.db.set_pengaturan("update_url", self.ed_update_url.text().strip())
        QMessageBox.information(self, "Tersimpan", "Pengaturan sekolah berhasil disimpan.")
        self.settings_changed.emit()

    def _backup_db(self) -> None:
        default_name = f"raportku_backup_{date.today().isoformat()}.db"
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Backup Database", default_name, "SQLite Database (*.db)"
        )
        if not path:
            return
        try:
            self.db.backup(path)
            QMessageBox.information(self, "Berhasil", f"Backup disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Backup", str(exc))

    def _restore_db(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Backup Database", "", "SQLite Database (*.db)"
        )
        if not path:
            return
        ans = QMessageBox.question(
            self,
            "Konfirmasi Restore",
            "Data saat ini akan diganti dengan file backup yang dipilih. Lanjutkan?",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        try:
            self.db.restore(path)
            QMessageBox.information(self, "Berhasil", "Database berhasil dipulihkan.")
            self.settings_changed.emit()
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Restore", str(exc))

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        self.komponen_editor.apply_theme(tema)
        set_btn_icon(self.btn_add_pred, "add", fg)
        set_btn_icon(self.btn_del_pred, "delete", fg)
        set_btn_icon(self.btn_save_pred, "save", "#FFFFFF")
        set_btn_icon(self.btn_add_ta, "add", "#FFFFFF")
        set_btn_icon(self.btn_edit_ta, "edit", fg)
        set_btn_icon(self.btn_del_ta, "delete", fg)
        set_btn_icon(self.btn_aktif_ta, "check", fg)
        set_btn_icon(self.btn_kunci_ta, "lock", fg)
        set_btn_icon(self.btn_logo, "folder", fg)
        set_btn_icon(self.btn_save_umum, "save", "#FFFFFF")
        set_btn_icon(self.btn_backup, "download", fg)
        set_btn_icon(self.btn_restore, "upload", fg)
        color = "#94A3B8" if tema == "gelap" else "#475569"
        self.lbl_db.setStyleSheet(f"color: {color}; font-size: 12px;")

    def refresh(self) -> None:
        self.komponen_editor.refresh()
        self._load_predikat()
        self._load_ta()
        self._load_umum()
