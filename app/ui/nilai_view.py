from decimal import Decimal
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.calculator import Komponen, hitung_nilai_akhir, tentukan_predikat
from app.database import Database
from app.importer import (
    buat_template_excel,
    export_nilai_excel,
    import_excel_otomatis,
    import_nilai_excel,
)
from app.ui.theme import icon_color_for_theme, set_btn_icon


class _TemplateDialog(QDialog):
    def __init__(self, komponen_list: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Jumlah Kolom Isian Template Excel")
        layout = QFormLayout(self)
        self.spins: dict[str, QSpinBox] = {}
        for k in komponen_list:
            sp = QSpinBox()
            sp.setRange(1, 20)
            sp.setValue(1)
            self.spins[k["kode"]] = sp
            layout.addRow(f"{k['kode']} ({k['nama']}):", sp)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)


class NilaiView(QWidget):
    nilai_changed = Signal()

    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._loading = False
        self._locked = False
        self._siswa_list: list[dict] = []
        self._komp_list: list[dict] = []
        self._col_defs: list[tuple[dict, str]] = []  # (komponen_dict, label)
        self._mapel_kkm: int = 70
        self.setAcceptDrops(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel("Kelas:"))
        self.cb_kelas = QComboBox()
        self.cb_kelas.setMinimumWidth(120)
        self.cb_kelas.currentIndexChanged.connect(self._load_grid)
        top.addWidget(self.cb_kelas)

        top.addWidget(QLabel("Mapel:"))
        self.cb_mapel = QComboBox()
        self.cb_mapel.setMinimumWidth(150)
        self.cb_mapel.currentIndexChanged.connect(self._load_grid)
        top.addWidget(self.cb_mapel)

        self.btn_add_col = QPushButton("Tambah Kolom")
        self.btn_add_col.clicked.connect(self._tambah_kolom_isian)
        top.addWidget(self.btn_add_col)

        top.addStretch()

        self.btn_auto_import = QPushButton("Import Otomatis")
        self.btn_auto_import.setProperty("primary", True)
        self.btn_auto_import.setToolTip(
            "Otomatis deteksi sheet mapel & daftar siswa baru dari file Excel (.xlsx)"
        )
        self.btn_auto_import.clicked.connect(self._import_otomatis_dialog)

        self.btn_tmpl = QPushButton("Template")
        self.btn_tmpl.setToolTip("Unduh Template Excel")
        self.btn_tmpl.clicked.connect(self._unduh_template)
        self.btn_import = QPushButton("Import")
        self.btn_import.setToolTip("Import Nilai dari Excel")
        self.btn_import.clicked.connect(self._import_excel)
        self.btn_export = QPushButton("Export")
        self.btn_export.setToolTip("Export Nilai ke Excel")
        self.btn_export.clicked.connect(self._export_excel)

        top.addWidget(self.btn_auto_import)
        top.addWidget(self.btn_tmpl)
        top.addWidget(self.btn_import)
        top.addWidget(self.btn_export)
        root.addLayout(top)

        self.lbl_drop = QLabel(
            "Seret & jatuhkan file Excel (.xlsx) ke sini untuk Import Otomatis (mendukung multi-sheet per mapel & tambah siswa otomatis)"
        )
        self.lbl_drop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_drop.setWordWrap(True)
        root.addWidget(self.lbl_drop)

        self.lbl_info = QLabel("")
        self.lbl_info.setWordWrap(True)
        root.addWidget(self.lbl_info)

        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.itemChanged.connect(self._on_cell_changed)
        root.addWidget(self.table)

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_add_col, "add", fg)
        set_btn_icon(self.btn_auto_import, "excel", "#FFFFFF")
        set_btn_icon(self.btn_tmpl, "download", fg)
        set_btn_icon(self.btn_import, "upload", fg)
        set_btn_icon(self.btn_export, "download", fg)
        color = "#94A3B8" if tema == "gelap" else "#475569"
        self.lbl_info.setStyleSheet(f"color: {color}; font-size: 12px;")
        if tema == "gelap":
            self.lbl_drop.setStyleSheet(
                "border: 1.5px dashed #475569; border-radius: 6px; padding: 6px 10px; "
                "color: #94A3B8; background: #1E293B; font-size: 12px;"
            )
        else:
            self.lbl_drop.setStyleSheet(
                "border: 1.5px dashed #94A3B8; border-radius: 6px; padding: 6px 10px; "
                "color: #475569; background: #F1F5F9; font-size: 12px;"
            )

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
                self._run_import_otomatis(path)
                break

    def _import_otomatis_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Excel untuk Import Otomatis", "", "Excel Files (*.xlsx)"
        )
        if path:
            self._run_import_otomatis(path)

    def _run_import_otomatis(self, path: str) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        if not (ta_id and kelas_id):
            QMessageBox.warning(
                self, "Pilih Kelas", "Pilih Kelas terlebih dahulu sebelum import otomatis."
            )
            return
        try:
            summary = import_excel_otomatis(
                self.db,
                path,
                ta_id,
                kelas_id,
                default_mapel_id=mapel_id,
                auto_tambah_siswa=True,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Import Otomatis", str(exc))
            return

        lines = [
            f"Siswa baru ditambahkan: {summary.siswa_baru}",
            f"Baris nilai berhasil diimpor: {summary.nilai_berhasil}",
        ]
        if summary.sheet_diproses:
            lines.append("\nSheet diproses:\n- " + "\n- ".join(summary.sheet_diproses))
        if summary.peringatan:
            lines.append("\nPeringatan:\n- " + "\n- ".join(summary.peringatan[:8]))
        if summary.gagal:
            lines.append(
                f"\nGagal ({len(summary.gagal)}):\n- " + "\n- ".join(summary.gagal[:8])
            )
        QMessageBox.information(self, "Hasil Import Otomatis", "\n".join(lines))
        self._load_grid()
        self.nilai_changed.emit()

    def refresh(self) -> None:
        ta_id = self.get_ta_id()
        cur_k = self.cb_kelas.currentData()
        cur_m = self.cb_mapel.currentData()

        self.cb_kelas.blockSignals(True)
        self.cb_kelas.clear()
        if ta_id:
            for k in self.db.list_kelas(ta_id):
                self.cb_kelas.addItem(k["nama"], k["id"])
        ik = self.cb_kelas.findData(cur_k)
        if ik >= 0:
            self.cb_kelas.setCurrentIndex(ik)
        self.cb_kelas.blockSignals(False)

        self.cb_mapel.blockSignals(True)
        self.cb_mapel.clear()
        for m in self.db.list_mapel():
            self.cb_mapel.addItem(f"{m['nama']} (KKM {m['kkm']})", m["id"])
        im = self.cb_mapel.findData(cur_m)
        if im >= 0:
            self.cb_mapel.setCurrentIndex(im)
        self.cb_mapel.blockSignals(False)

        self._load_grid()

    def _load_grid(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()

        self._loading = True
        self.table.setRowCount(0)
        self.table.setColumnCount(0)

        if not (ta_id and kelas_id and mapel_id):
            self.lbl_info.setText("Pilih Kelas dan Mata Pelajaran untuk mengisi nilai.")
            self._loading = False
            return

        self._locked = self.db.is_tahun_ajaran_terkunci(ta_id)
        self.btn_add_col.setEnabled(not self._locked)
        self.btn_import.setEnabled(not self._locked)

        mapel = next((m for m in self.db.list_mapel() if m["id"] == mapel_id), None)
        self._mapel_kkm = int(mapel["kkm"]) if mapel else 70

        self._siswa_list = self.db.list_siswa(kelas_id)
        self._komp_list = self.db.get_komponen_efektif(ta_id, mapel_id)
        nilai_rows = self.db.get_nilai_mapel(ta_id, kelas_id, mapel_id)

        if not self._komp_list:
            self.lbl_info.setText(
                "Belum ada komponen nilai aktif. Atur di Pengaturan > Komponen Nilai."
            )
            self._loading = False
            return

        labels_per_komp: dict[int, list[str]] = {k["id"]: [] for k in self._komp_list}
        nilai_map: dict[tuple[int, int, str], float] = {}
        for nr in nilai_rows:
            kid = nr["komponen_id"]
            lbl = nr["label"] or nr["komponen_kode"]
            if kid in labels_per_komp and lbl not in labels_per_komp[kid]:
                labels_per_komp[kid].append(lbl)
            nilai_map[(nr["siswa_id"], kid, lbl)] = nr["nilai"]

        for k in self._komp_list:
            if not labels_per_komp[k["id"]]:
                labels_per_komp[k["id"]] = [k["kode"]]

        self._col_defs = []
        headers = ["Nama Siswa"]
        for k in self._komp_list:
            for lbl in labels_per_komp[k["id"]]:
                self._col_defs.append((k, lbl))
                headers.append(f"{lbl}\n({k['bobot']:g}%)")
        headers.extend(["Nilai Akhir", "Predikat", "Status"])

        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(self._siswa_list))
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )

        lock_note = "  |  [SEMESTER TERKUNCI - HANYA BACA]" if self._locked else ""
        self.lbl_info.setText(
            f"KKM: {self._mapel_kkm}  |  Masukkan angka 0–100. Kosongkan sel jika belum dinilai.{lock_note}"
        )

        for r, s in enumerate(self._siswa_list):
            it_nama = QTableWidgetItem(s["nama"])
            it_nama.setFlags(it_nama.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(r, 0, it_nama)

            for c_idx, (k, lbl) in enumerate(self._col_defs):
                val = nilai_map.get((s["id"], k["id"], lbl))
                txt = f"{val:g}" if val is not None else ""
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if self._locked:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, 1 + c_idx, it)

            self._update_row_summary(r)

        self._loading = False

    def _update_row_summary(self, row: int) -> None:
        base_col = 1 + len(self._col_defs)
        nilai_dict: dict[str, list[float]] = {}
        for c_idx, (k, _lbl) in enumerate(self._col_defs):
            it = self.table.item(row, 1 + c_idx)
            txt = it.text().strip() if it else ""
            if txt != "":
                try:
                    nilai_dict.setdefault(k["kode"], []).append(float(txt))
                except ValueError:
                    pass

        komp_objs = [
            Komponen(k["kode"], k["nama"], k["bobot"], k["metode"], bool(k["wajib"]))
            for k in self._komp_list
        ]
        desimal = int(self.db.get_pengaturan("pembulatan", "0"))
        predikat_list = self.db.list_predikat()
        akhir = hitung_nilai_akhir(nilai_dict, komp_objs, desimal=desimal)

        if akhir is not None:
            huruf, _ = tentukan_predikat(akhir, predikat_list)
            tuntas = akhir >= Decimal(str(self._mapel_kkm))
            na_txt = str(akhir)
            status_txt = "Tuntas" if tuntas else "Belum Tuntas"
        else:
            huruf = "-"
            tuntas = True
            na_txt = "Belum lengkap"
            status_txt = "-"

        it_na = QTableWidgetItem(na_txt)
        it_na.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        it_na.setFlags(it_na.flags() & ~Qt.ItemFlag.ItemIsEditable)

        it_pred = QTableWidgetItem(huruf)
        it_pred.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        it_pred.setFlags(it_pred.flags() & ~Qt.ItemFlag.ItemIsEditable)

        it_st = QTableWidgetItem(status_txt)
        it_st.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        it_st.setFlags(it_st.flags() & ~Qt.ItemFlag.ItemIsEditable)

        if akhir is not None and not tuntas:
            red_bg = QBrush(QColor("#FEE2E2"))
            red_fg = QBrush(QColor("#DC2626"))
            for it in (it_na, it_pred, it_st):
                it.setBackground(red_bg)
                it.setForeground(red_fg)

        self.table.setItem(row, base_col, it_na)
        self.table.setItem(row, base_col + 1, it_pred)
        self.table.setItem(row, base_col + 2, it_st)

    def _on_cell_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or self._locked:
            return
        col = item.column()
        if col < 1 or col >= 1 + len(self._col_defs):
            return
        row = item.row()
        siswa = self._siswa_list[row]
        k, lbl = self._col_defs[col - 1]
        ta_id = self.get_ta_id()
        mapel_id = self.cb_mapel.currentData()

        txt = item.text().strip().replace(",", ".")
        val: float | None = None
        if txt != "":
            try:
                val = float(txt)
            except ValueError:
                QMessageBox.warning(self, "Input Tidak Valid", "Nilai harus berupa angka 0–100.")
                self._loading = True
                item.setText("")
                self._loading = False
                return
            if val < 0 or val > 100:
                QMessageBox.warning(self, "Input Tidak Valid", "Nilai harus di antara 0 dan 100.")
                self._loading = True
                item.setText("")
                self._loading = False
                return

        try:
            self.db.upsert_nilai(
                siswa_id=siswa["id"],
                mapel_id=mapel_id,
                tahun_ajaran_id=ta_id,
                komponen_id=k["id"],
                label=lbl,
                nilai=val,
            )
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Simpan", str(exc))
            return

        self._loading = True
        self._update_row_summary(row)
        self._loading = False
        self.nilai_changed.emit()

    def _tambah_kolom_isian(self) -> None:
        if not self._komp_list:
            return
        from PySide6.QtWidgets import QInputDialog

        names = [f"{k['kode']} - {k['nama']}" for k in self._komp_list]
        pilih, ok = QInputDialog.getItem(
            self, "Tambah Kolom Isian", "Pilih komponen:", names, 0, False
        )
        if not ok:
            return
        k = self._komp_list[names.index(pilih)]
        existing_labels = [lbl for kd, lbl in self._col_defs if kd["id"] == k["id"]]
        next_num = len(existing_labels) + 1
        new_label = f"{k['kode']}{next_num}"

        # Sisipkan kolom baru di UI (akan tersimpan ke DB saat ada nilai diisi)
        insert_pos = 0
        for idx, (kd, _lbl) in enumerate(self._col_defs):
            if kd["id"] == k["id"]:
                insert_pos = idx + 1
        self._col_defs.insert(insert_pos, (k, new_label))

        self._loading = True
        col_idx = 1 + insert_pos
        self.table.insertColumn(col_idx)
        self.table.setHorizontalHeaderItem(
            col_idx, QTableWidgetItem(f"{new_label}\n({k['bobot']:g}%)")
        )
        for r in range(self.table.rowCount()):
            it = QTableWidgetItem("")
            it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, col_idx, it)
        self._loading = False

    def _unduh_template(self) -> None:
        if not self._komp_list or not self._siswa_list:
            QMessageBox.warning(
                self, "Info", "Pastikan kelas memiliki siswa dan komponen aktif."
            )
            return
        dlg = _TemplateDialog(self._komp_list, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        jumlah = {kode: sp.value() for kode, sp in dlg.spins.items()}
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Template Excel", "template_nilai.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        try:
            buat_template_excel(path, self._siswa_list, self._komp_list, jumlah)
            QMessageBox.information(self, "Berhasil", f"Template disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal", str(exc))

    def _import_excel(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        if not (ta_id and kelas_id and mapel_id):
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Excel Nilai", "", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        try:
            res = import_nilai_excel(self.db, path, ta_id, kelas_id, mapel_id)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Import", str(exc))
            return

        msg = f"Berhasil mengimpor nilai untuk {res.berhasil} siswa."
        if res.peringatan:
            msg += "\n\nPeringatan:\n" + "\n".join(res.peringatan[:10])
        if res.gagal:
            msg += f"\n\nGagal ({len(res.gagal)} baris):\n" + "\n".join(
                f"Baris {r}: {e}" for r, e in res.gagal[:10]
            )
        QMessageBox.information(self, "Hasil Import Excel", msg)
        self._load_grid()
        self.nilai_changed.emit()

    def _export_excel(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        if not (ta_id and kelas_id and mapel_id):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Nilai ke Excel", "rekap_nilai.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        try:
            export_nilai_excel(self.db, path, ta_id, kelas_id, mapel_id)
            QMessageBox.information(self, "Berhasil", f"Nilai diekspor ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Export", str(exc))
