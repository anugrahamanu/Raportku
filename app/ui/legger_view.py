from decimal import Decimal
from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QKeySequence
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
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
)
from app.pdf_report import cetak_legger_pdf
from app.ui.theme import icon_color_for_theme, set_btn_icon

COL_CHECK = 0
COL_NO = 1
COL_NAMA = 2
COL_NILAI_START = 3


class _TemplateDialog(QDialog):
    def __init__(self, komponen_list: list[dict], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Jumlah Kolom Template Excel")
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


class LeggerView(QWidget):
    data_changed = Signal()

    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._loading = False
        self._locked = False
        self._all_checked = False
        self._siswa_list: list[dict] = []
        self._komp_list: list[dict] = []
        self._col_defs: list[tuple[dict, str]] = []
        self._mapel_kkm: int = 70
        self._tema = "terang"
        self._sort_mode: str = "nama_asc"
        self.setAcceptDrops(True)
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)

        # Baris 1: Konteks (Kelas, Mapel, KKM) + 1 Tombol Utama (Salin Nilai Raport)
        row1 = QHBoxLayout()
        row1.setSpacing(8)

        row1.addWidget(QLabel("Kelas:"))
        self.cb_kelas = QComboBox()
        self.cb_kelas.setMinimumWidth(115)
        self.cb_kelas.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.cb_kelas.currentIndexChanged.connect(self._load_grid)
        row1.addWidget(self.cb_kelas)

        self.btn_add_kelas = QPushButton("")
        self.btn_add_kelas.setProperty("iconOnly", True)
        self.btn_add_kelas.setFixedWidth(34)
        self.btn_add_kelas.setToolTip("Kelola Kelas (Tambah / Hapus)")
        menu_kelas = QMenu(self)
        act_add_k = QAction("Tambah Kelas Baru", self)
        act_add_k.triggered.connect(self._tambah_kelas)
        act_del_k = QAction("Hapus Kelas Ini", self)
        act_del_k.triggered.connect(self._hapus_kelas)
        menu_kelas.addAction(act_add_k)
        menu_kelas.addAction(act_del_k)
        self.btn_add_kelas.setMenu(menu_kelas)
        row1.addWidget(self.btn_add_kelas)

        row1.addSpacing(8)
        row1.addWidget(QLabel("Mapel:"))
        self.cb_mapel = QComboBox()
        self.cb_mapel.setMinimumWidth(155)
        self.cb_mapel.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.cb_mapel.currentIndexChanged.connect(self._load_grid)
        row1.addWidget(self.cb_mapel)

        self.btn_mapel_menu = QPushButton("")
        self.btn_mapel_menu.setProperty("iconOnly", True)
        self.btn_mapel_menu.setFixedWidth(34)
        self.btn_mapel_menu.setToolTip("Kelola Mapel (Tambah / Hapus)")
        menu_mapel = QMenu(self)
        act_add_m = QAction("Tambah Mapel Baru", self)
        act_add_m.triggered.connect(self._tambah_mapel)
        act_del_m = QAction("Hapus Mapel Ini", self)
        act_del_m.triggered.connect(self._hapus_mapel)
        menu_mapel.addAction(act_add_m)
        menu_mapel.addAction(act_del_m)
        self.btn_mapel_menu.setMenu(menu_mapel)
        row1.addWidget(self.btn_mapel_menu)

        row1.addSpacing(8)
        row1.addWidget(QLabel("KKM:"))
        self.sp_kkm = QSpinBox()
        self.sp_kkm.setRange(0, 100)
        self.sp_kkm.setValue(70)
        self.sp_kkm.setFixedWidth(68)
        self.sp_kkm.setToolTip("Ubah KKM mata pelajaran ini")
        self.sp_kkm.valueChanged.connect(self._on_kkm_changed)
        row1.addWidget(self.sp_kkm)

        row1.addStretch()

        self.btn_copy_akhir = QPushButton("Salin Nilai Raport")
        self.btn_copy_akhir.setProperty("primary", True)
        self.btn_copy_akhir.setToolTip(
            "Salin seluruh kolom Nilai Raport ke clipboard (siap Paste ke e-Rapor / Excel)"
        )
        self.btn_copy_akhir.clicked.connect(self._salin_nilai_raport)
        row1.addWidget(self.btn_copy_akhir)
        root.addLayout(row1)

        # Baris 2: Pencarian + 3 tombol aksi ringkas (Tambah Siswa, Excel, Kelola)
        row2 = QHBoxLayout()
        row2.setSpacing(8)

        self.ed_cari = QLineEdit()
        self.ed_cari.setPlaceholderText("Cari nama siswa...")
        self.ed_cari.setClearButtonEnabled(True)
        self.ed_cari.setMinimumWidth(180)
        self.ed_cari.setMaximumWidth(280)
        self.ed_cari.textChanged.connect(self._apply_filters)
        row2.addWidget(self.ed_cari)

        self.cb_filter = QComboBox()
        self.cb_filter.addItem("Semua Status", "semua")
        self.cb_filter.addItem("Belum Tuntas (< KKM)", "belum_tuntas")
        self.cb_filter.addItem("Belum Lengkap", "belum_lengkap")
        self.cb_filter.addItem("Tuntas", "tuntas")
        self.cb_filter.setToolTip("Saring siswa berdasarkan ketuntasan")
        self.cb_filter.currentIndexChanged.connect(self._apply_filters)
        row2.addWidget(self.cb_filter)

        row2.addStretch()

        self.btn_add_siswa = QPushButton("Tambah Siswa")
        self.btn_add_siswa.clicked.connect(self._tambah_siswa)
        row2.addWidget(self.btn_add_siswa)

        # Menu Excel & PDF (Import Otomatis, Template, Export Excel, Export PDF)
        self.btn_excel = QPushButton("Excel & PDF")
        self.btn_excel.setToolTip("Import otomatis, template, export Excel, atau cetak Legger PDF (bisa juga Ctrl+V langsung di tabel)")
        menu_excel = QMenu(self)
        act_imp = QAction("Import Otomatis (.xlsx)", self)
        act_imp.triggered.connect(self._import_otomatis_dialog)
        act_tmpl = QAction("Unduh Template Excel", self)
        act_tmpl.triggered.connect(self._unduh_template)
        act_exp = QAction("Export Legger ke Excel (.xlsx)", self)
        act_exp.triggered.connect(self._export_excel)
        act_pdf = QAction("Cetak / Export Legger ke PDF", self)
        act_pdf.triggered.connect(self._export_pdf)
        menu_excel.addAction(act_imp)
        menu_excel.addAction(act_tmpl)
        menu_excel.addSeparator()
        menu_excel.addAction(act_exp)
        menu_excel.addAction(act_pdf)
        self.btn_excel.setMenu(menu_excel)
        row2.addWidget(self.btn_excel)

        # Menu Kelola (Kolom, Katrol/Bonus, Pilih Semua, Hapus Siswa Terpilih)
        self.btn_kelola = QPushButton("Kelola")
        self.btn_kelola.setToolTip("Kelola kolom nilai, katrol/bonus nilai, atau hapus siswa terpilih")
        menu_kelola = QMenu(self)
        act_add_col = QAction("Tambah Kolom Nilai (NH2, UH2, ...)", self)
        act_add_col.triggered.connect(self._tambah_kolom_isian)
        act_del_col = QAction("Hapus Kolom Nilai", self)
        act_del_col.triggered.connect(self._hapus_kolom_isian)
        act_katrol = QAction("Katrol ke KKM (Remedial)", self)
        act_katrol.triggered.connect(self._katrol_ke_kkm)
        act_bonus = QAction("Tambah Bonus Poin (+N)", self)
        act_bonus.triggered.connect(self._tambah_bonus_poin)
        act_sel_all = QAction("Pilih / Batal Pilih Semua Siswa", self)
        act_sel_all.triggered.connect(self._toggle_pilih_semua)
        act_del_sw = QAction("Hapus Siswa Terpilih (Massal)", self)
        act_del_sw.triggered.connect(self._hapus_siswa_terpilih)
        menu_kelola.addAction(act_add_col)
        menu_kelola.addAction(act_del_col)
        menu_kelola.addSeparator()
        menu_kelola.addAction(act_katrol)
        menu_kelola.addAction(act_bonus)
        menu_kelola.addSeparator()
        menu_kelola.addAction(act_sel_all)
        menu_kelola.addAction(act_del_sw)
        self.btn_kelola.setMenu(menu_kelola)
        row2.addWidget(self.btn_kelola)

        root.addLayout(row2)

        # Tabel Legger Nilai (area utama)
        self.table = QTableWidget(0, 0)
        self.table.setAlternatingRowColors(True)
        self.table.setHorizontalScrollMode(QTableWidget.ScrollMode.ScrollPerPixel)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(32)
        self.table.horizontalHeader().sectionClicked.connect(self._on_header_clicked)
        self.table.installEventFilter(self)
        self.table.itemChanged.connect(self._on_cell_changed)
        root.addWidget(self.table, stretch=1)

        # Bar ringkasan bawah yang bersih
        self.lbl_summary = QLabel("Siswa: 0  •  Rata-rata: -  •  Tuntas: 0")
        self.lbl_summary.setWordWrap(True)
        root.addWidget(self.lbl_summary)

    def apply_theme(self, tema: str) -> None:
        self._tema = tema
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_add_kelas, "add", fg)
        set_btn_icon(self.btn_mapel_menu, "add", fg)
        set_btn_icon(self.btn_copy_akhir, "copy", "#FFFFFF")
        set_btn_icon(self.btn_add_siswa, "add", fg)
        set_btn_icon(self.btn_excel, "excel", fg)
        set_btn_icon(self.btn_kelola, "balance", fg)

        if tema == "gelap":
            self.lbl_summary.setStyleSheet(
                "background: #1E293B; border: 1px solid #334155; border-radius: 6px; "
                "padding: 7px 12px; color: #E2E8F0; font-weight: 500;"
            )
        else:
            self.lbl_summary.setStyleSheet(
                "background: #EFF6FF; border: 1px solid #BFDBFE; border-radius: 6px; "
                "padding: 7px 12px; color: #1E3A8A; font-weight: 500;"
            )

    def _ensure_default_kelas_mapel(self, ta_id: int) -> None:
        if not self.db.list_kelas(ta_id):
            self.db.add_kelas("Kelas 1", "", ta_id)
        if not self.db.list_mapel():
            self.db.add_mapel("Mata Pelajaran 1", 70, 1)

    def refresh(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        self._ensure_default_kelas_mapel(ta_id)

        cur_k = self.cb_kelas.currentData()
        cur_m = self.cb_mapel.currentData()

        self.cb_kelas.blockSignals(True)
        self.cb_kelas.clear()
        for k in self.db.list_kelas(ta_id):
            self.cb_kelas.addItem(k["nama"], k["id"])
        ik = self.cb_kelas.findData(cur_k)
        if ik >= 0:
            self.cb_kelas.setCurrentIndex(ik)
        self.cb_kelas.blockSignals(False)

        self.cb_mapel.blockSignals(True)
        self.cb_mapel.clear()
        for m in self.db.list_mapel():
            self.cb_mapel.addItem(m["nama"], m["id"])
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
        self._all_checked = False
        self.table.setRowCount(0)
        self.table.setColumnCount(0)

        if not (ta_id and kelas_id and mapel_id):
            self._loading = False
            return

        self._locked = self.db.is_tahun_ajaran_terkunci(ta_id)
        mapel = next((m for m in self.db.list_mapel() if m["id"] == mapel_id), None)
        self._mapel_kkm = int(mapel["kkm"]) if mapel else 70
        self.sp_kkm.blockSignals(True)
        self.sp_kkm.setValue(self._mapel_kkm)
        self.sp_kkm.blockSignals(False)

        self._siswa_list = self.db.list_siswa(kelas_id)
        self._komp_list = self.db.get_komponen_efektif(ta_id, mapel_id)
        nilai_rows = self.db.get_nilai_mapel(ta_id, kelas_id, mapel_id)

        if not self._komp_list:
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
        headers = ["✓", "No", "Nama Siswa"]
        for k in self._komp_list:
            for lbl in labels_per_komp[k["id"]]:
                self._col_defs.append((k, lbl))
                headers.append(f"{lbl}\n({k['bobot']:g}%)")
        headers.extend(["Nilai Raport", "Predikat", "Status"])

        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(len(self._siswa_list))

        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(False)
        self.table.setColumnWidth(COL_CHECK, 34)
        self.table.setColumnWidth(COL_NO, 40)

        # Lebar kolom Nama Siswa otomatis lega & bisa digeser manual
        max_len = max((len(s["nama"]) for s in self._siswa_list), default=18)
        nama_width = min(380, max(230, max_len * 9 + 36))
        self.table.setColumnWidth(COL_NAMA, nama_width)

        for c_idx in range(len(self._col_defs)):
            self.table.setColumnWidth(COL_NILAI_START + c_idx, 74)
        base_col = COL_NILAI_START + len(self._col_defs)
        self.table.setColumnWidth(base_col, 92)
        self.table.setColumnWidth(base_col + 1, 68)
        self.table.setColumnWidth(base_col + 2, 105)

        for r, s in enumerate(self._siswa_list):
            it_chk = QTableWidgetItem()
            it_chk.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEnabled
            )
            it_chk.setCheckState(Qt.CheckState.Unchecked)
            self.table.setItem(r, COL_CHECK, it_chk)

            it_no = QTableWidgetItem(str(r + 1))
            it_no.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            it_no.setFlags(it_no.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(r, COL_NO, it_no)

            it_nama = QTableWidgetItem(s["nama"])
            it_nama.setToolTip(s["nama"])
            if self._locked:
                it_nama.setFlags(it_nama.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.table.setItem(r, COL_NAMA, it_nama)

            for c_idx, (k, lbl) in enumerate(self._col_defs):
                val = nilai_map.get((s["id"], k["id"], lbl))
                txt = f"{val:g}" if val is not None else ""
                it = QTableWidgetItem(txt)
                it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if self._locked:
                    it.setFlags(it.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.table.setItem(r, COL_NILAI_START + c_idx, it)

            self._update_row_summary(r)

        self._update_class_summary()
        self._loading = False
        self._apply_filters()

    def _on_kkm_changed(self, kkm_baru: int) -> None:
        mapel_id = self.cb_mapel.currentData()
        if not mapel_id:
            return
        mapel = next((m for m in self.db.list_mapel() if m["id"] == mapel_id), None)
        if not mapel:
            return
        self._mapel_kkm = int(kkm_baru)
        self.db.update_mapel(mapel_id, mapel["nama"], self._mapel_kkm, mapel["urutan"])

        self._loading = True
        for r in range(self.table.rowCount()):
            self._update_row_summary(r)
        self._update_class_summary()
        self._loading = False
        self.data_changed.emit()

    def _toggle_pilih_semua(self) -> None:
        self._all_checked = not self._all_checked
        self._loading = True
        for r in range(self.table.rowCount()):
            if not self.table.isRowHidden(r):
                it = self.table.item(r, COL_CHECK)
                if it:
                    it.setCheckState(
                        Qt.CheckState.Checked
                        if self._all_checked
                        else Qt.CheckState.Unchecked
                    )
        self._loading = False

    def _apply_filters(self) -> None:
        q = self.ed_cari.text().strip().lower()
        mode = self.cb_filter.currentData() or "semua"
        status_col = COL_NILAI_START + len(self._col_defs) + 2

        for r in range(self.table.rowCount()):
            it_nama = self.table.item(r, COL_NAMA)
            nama = (it_nama.text() if it_nama else "").lower()
            it_st = self.table.item(r, status_col)
            status = (it_st.text() if it_st else "").strip().lower()

            match_name = (not q) or (q in nama)
            if mode == "belum_tuntas":
                match_status = status == "belum tuntas"
            elif mode == "belum_lengkap":
                match_status = status == "belum lengkap"
            elif mode == "tuntas":
                match_status = status == "tuntas"
            else:
                match_status = True

            self.table.setRowHidden(r, not (match_name and match_status))

    def _on_header_clicked(self, logical_index: int) -> None:
        base_col = COL_NILAI_START + len(self._col_defs)
        if logical_index == COL_NAMA:
            self._sort_mode = "nama_desc" if self._sort_mode == "nama_asc" else "nama_asc"
            self._sort_and_reload()
        elif logical_index == base_col:
            self._sort_mode = "nilai_asc" if self._sort_mode == "nilai_desc" else "nilai_desc"
            self._sort_and_reload()

    def _sort_and_reload(self) -> None:
        if not self._siswa_list:
            return
        base_col = COL_NILAI_START + len(self._col_defs)
        row_scores: dict[int, Decimal] = {}
        for r, s in enumerate(self._siswa_list):
            it = self.table.item(r, base_col)
            try:
                row_scores[s["id"]] = Decimal(it.text()) if (it and it.text() not in ("", "-")) else Decimal("-1")
            except Exception:
                row_scores[s["id"]] = Decimal("-1")

        if self._sort_mode == "nama_asc":
            self._siswa_list.sort(key=lambda s: s["nama"].lower())
        elif self._sort_mode == "nama_desc":
            self._siswa_list.sort(key=lambda s: s["nama"].lower(), reverse=True)
        elif self._sort_mode == "nilai_desc":
            self._siswa_list.sort(key=lambda s: (row_scores.get(s["id"], Decimal("-1")), s["nama"].lower()), reverse=True)
        elif self._sort_mode == "nilai_asc":
            self._siswa_list.sort(key=lambda s: (row_scores.get(s["id"], Decimal("999")), s["nama"].lower()))

        # Re-render rows in sorted order
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        nilai_rows = self.db.get_nilai_mapel(ta_id, kelas_id, mapel_id)
        nilai_map = {
            (nr["siswa_id"], nr["komponen_id"], nr["label"] or nr["komponen_kode"]): nr["nilai"]
            for nr in nilai_rows
        }

        self._loading = True
        for r, s in enumerate(self._siswa_list):
            self.table.item(r, COL_NO).setText(str(r + 1))
            it_nama = self.table.item(r, COL_NAMA)
            it_nama.setText(s["nama"])
            it_nama.setToolTip(s["nama"])
            for c_idx, (k, lbl) in enumerate(self._col_defs):
                val = nilai_map.get((s["id"], k["id"], lbl))
                self.table.item(r, COL_NILAI_START + c_idx).setText(
                    f"{val:g}" if val is not None else ""
                )
            self._update_row_summary(r)
        self._loading = False
        self._apply_filters()

    def eventFilter(self, obj, event) -> bool:
        if (
            obj is self.table
            and event.type() == QEvent.Type.KeyPress
            and event.matches(QKeySequence.StandardKey.Paste)
        ):
            self._paste_from_clipboard()
            return True
        return super().eventFilter(obj, event)

    def _paste_from_clipboard(self) -> None:
        if self._locked or self.table.rowCount() == 0:
            return
        text = QApplication.clipboard().text()
        if not text.strip():
            return
        start_row = max(0, self.table.currentRow())
        start_col = max(COL_NILAI_START, self.table.currentColumn())
        max_col = COL_NILAI_START + len(self._col_defs)

        lines = [ln for ln in text.splitlines() if ln.strip() != ""]
        pasted = 0
        for r_off, line in enumerate(lines):
            r = start_row + r_off
            if r >= self.table.rowCount():
                break
            cells = line.split("\t")
            for c_off, raw_val in enumerate(cells):
                c = start_col + c_off
                if c >= max_col:
                    break
                val_txt = raw_val.strip().replace(",", ".")
                if val_txt == "":
                    continue
                try:
                    num = float(val_txt)
                    if 0 <= num <= 100:
                        it = self.table.item(r, c)
                        if it:
                            it.setText(f"{num:g}")
                            pasted += 1
                except ValueError:
                    pass
        if pasted:
            self._apply_filters()

    def _target_rows_for_bulk(self) -> list[int]:
        checked = [
            r
            for r in range(self.table.rowCount())
            if self.table.item(r, COL_CHECK)
            and self.table.item(r, COL_CHECK).checkState() == Qt.CheckState.Checked
        ]
        return checked if checked else list(range(self.table.rowCount()))

    def _katrol_ke_kkm(self) -> None:
        if self._locked or not self._siswa_list:
            return
        rows = self._target_rows_for_bulk()
        ans = QMessageBox.question(
            self,
            "Katrol ke KKM (Remedial)",
            f"Naikkan nilai komponen yang di bawah KKM ({self._mapel_kkm}) menjadi {self._mapel_kkm} "
            f"untuk {len(rows)} siswa?",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return

        ta_id = self.get_ta_id()
        mapel_id = self.cb_mapel.currentData()
        updated = 0
        self._loading = True
        for r in rows:
            siswa = self._siswa_list[r]
            for c_idx, (k, lbl) in enumerate(self._col_defs):
                it = self.table.item(r, COL_NILAI_START + c_idx)
                txt = it.text().strip() if it else ""
                if txt == "":
                    continue
                try:
                    v = float(txt)
                except ValueError:
                    continue
                if v < self._mapel_kkm:
                    self.db.upsert_nilai(
                        siswa["id"], mapel_id, ta_id, k["id"], lbl, float(self._mapel_kkm)
                    )
                    it.setText(f"{self._mapel_kkm:g}")
                    updated += 1
            self._update_row_summary(r)
        self._update_class_summary()
        self._loading = False
        self._apply_filters()
        self.data_changed.emit()
        QMessageBox.information(self, "Selesai", f"{updated} sel nilai berhasil dikatrol ke KKM {self._mapel_kkm}.")

    def _tambah_bonus_poin(self) -> None:
        if self._locked or not self._siswa_list:
            return
        rows = self._target_rows_for_bulk()
        poin, ok = QInputDialog.getInt(
            self,
            "Tambah Bonus Poin",
            f"Tambah berapa poin ke nilai {len(rows)} siswa? (maksimal 100):",
            5,
            1,
            50,
        )
        if not ok:
            return

        ta_id = self.get_ta_id()
        mapel_id = self.cb_mapel.currentData()
        updated = 0
        self._loading = True
        for r in rows:
            siswa = self._siswa_list[r]
            for c_idx, (k, lbl) in enumerate(self._col_defs):
                it = self.table.item(r, COL_NILAI_START + c_idx)
                txt = it.text().strip() if it else ""
                if txt == "":
                    continue
                try:
                    v = float(txt)
                except ValueError:
                    continue
                baru = min(100.0, v + poin)
                self.db.upsert_nilai(siswa["id"], mapel_id, ta_id, k["id"], lbl, baru)
                it.setText(f"{baru:g}")
                updated += 1
            self._update_row_summary(r)
        self._update_class_summary()
        self._loading = False
        self._apply_filters()
        self.data_changed.emit()
        QMessageBox.information(self, "Selesai", f"{updated} sel nilai ditambah +{poin} poin (maks 100).")

    def _export_pdf(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        if not (ta_id and kelas_id and mapel_id):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Legger PDF", "legger_nilai.pdf", "PDF Files (*.pdf)"
        )
        if not path:
            return
        try:
            cetak_legger_pdf(self.db, path, ta_id, kelas_id, mapel_id)
            QMessageBox.information(self, "Berhasil", f"Legger PDF disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Export PDF", str(exc))

    def _update_row_summary(self, row: int) -> None:
        base_col = COL_NILAI_START + len(self._col_defs)
        nilai_dict: dict[str, list[float]] = {}
        for c_idx, (k, _lbl) in enumerate(self._col_defs):
            it = self.table.item(row, COL_NILAI_START + c_idx)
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
            na_txt = "-"
            status_txt = "Belum lengkap"

        bold_font = QFont()
        bold_font.setBold(True)

        it_na = QTableWidgetItem(na_txt)
        it_na.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        it_na.setFont(bold_font)
        it_na.setFlags(it_na.flags() & ~Qt.ItemFlag.ItemIsEditable)

        it_pred = QTableWidgetItem(huruf)
        it_pred.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        it_pred.setFlags(it_pred.flags() & ~Qt.ItemFlag.ItemIsEditable)

        it_st = QTableWidgetItem(status_txt)
        it_st.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
        it_st.setFlags(it_st.flags() & ~Qt.ItemFlag.ItemIsEditable)

        if akhir is not None:
            if not tuntas:
                red_bg = QBrush(QColor("#FEE2E2"))
                red_fg = QBrush(QColor("#DC2626"))
                for it in (it_na, it_pred, it_st):
                    it.setBackground(red_bg)
                    it.setForeground(red_fg)
            else:
                green_bg = QBrush(QColor("#DCFCE7"))
                green_fg = QBrush(QColor("#15803D"))
                it_na.setBackground(green_bg)
                it_na.setForeground(green_fg)

        self.table.setItem(row, base_col, it_na)
        self.table.setItem(row, base_col + 1, it_pred)
        self.table.setItem(row, base_col + 2, it_st)

    def _update_class_summary(self) -> None:
        base_col = COL_NILAI_START + len(self._col_defs)
        vals: list[Decimal] = []
        tuntas = 0
        for r in range(self.table.rowCount()):
            it = self.table.item(r, base_col)
            if it and it.text() not in ("", "-"):
                try:
                    v = Decimal(it.text())
                    vals.append(v)
                    if v >= Decimal(str(self._mapel_kkm)):
                        tuntas += 1
                except Exception:
                    pass
        n_siswa = self.table.rowCount()
        if vals:
            avg = (sum(vals) / Decimal(len(vals))).quantize(Decimal("0.01"))
            self.lbl_summary.setText(
                f"Siswa: {n_siswa}  •  Terisi: {len(vals)}  •  Rata-rata: {avg}  •  "
                f"Tertinggi: {max(vals)}  •  Terendah: {min(vals)}  •  "
                f"Tuntas: {tuntas}/{len(vals)} (KKM {self._mapel_kkm})"
            )
        else:
            self.lbl_summary.setText(
                f"Siswa: {n_siswa}  •  KKM: {self._mapel_kkm}  •  Tip: Ketik nilai langsung di tabel atau seret file Excel (.xlsx) ke sini"
            )

    def _on_cell_changed(self, item: QTableWidgetItem) -> None:
        if self._loading or self._locked:
            return
        col = item.column()
        row = item.row()
        if row < 0 or row >= len(self._siswa_list):
            return
        siswa = self._siswa_list[row]

        if col == COL_NAMA:
            nama_baru = item.text().strip()
            if not nama_baru:
                QMessageBox.warning(self, "Validasi", "Nama siswa tidak boleh kosong.")
                self._loading = True
                item.setText(siswa["nama"])
                self._loading = False
                return
            self.db.rename_siswa(siswa["id"], nama_baru)
            siswa["nama"] = nama_baru
            self.data_changed.emit()
            return

        if col < COL_NILAI_START or col >= COL_NILAI_START + len(self._col_defs):
            return

        k, lbl = self._col_defs[col - COL_NILAI_START]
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
        self._update_class_summary()
        self._loading = False
        self.data_changed.emit()

    def _salin_nilai_raport(self) -> None:
        if self.table.rowCount() == 0:
            QMessageBox.information(self, "Info", "Belum ada data siswa di legger.")
            return
        base_col = COL_NILAI_START + len(self._col_defs)
        lines: list[str] = []
        for r in range(self.table.rowCount()):
            if self.table.isRowHidden(r):
                continue
            it = self.table.item(r, base_col)
            txt = it.text() if it else ""
            lines.append("" if txt == "-" else txt)
        QApplication.clipboard().setText("\n".join(lines))
        QMessageBox.information(
            self,
            "Berhasil Disalin",
            f"{len(lines)} nilai raport berhasil disalin ke clipboard.\n"
            "Langsung Paste (Ctrl+V) ke e-Rapor atau Excel.",
        )

    def _tambah_kelas(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        nama, ok = QInputDialog.getText(self, "Tambah Kelas", "Nama Kelas (mis. VII-A):")
        if ok and nama.strip():
            kid = self.db.add_kelas(nama.strip(), "", ta_id)
            self.refresh()
            idx = self.cb_kelas.findData(kid)
            if idx >= 0:
                self.cb_kelas.setCurrentIndex(idx)
            self.data_changed.emit()

    def _hapus_kelas(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        if not (ta_id and kelas_id):
            return
        all_kelas = self.db.list_kelas(ta_id)
        if len(all_kelas) <= 1:
            QMessageBox.warning(
                self,
                "Tidak Dapat Dihapus",
                "Minimal harus ada 1 kelas. Tambahkan kelas lain terlebih dahulu sebelum menghapus ini.",
            )
            return
        kelas = next((k for k in all_kelas if k["id"] == kelas_id), None)
        if not kelas:
            return
        ans = QMessageBox.question(
            self,
            "Konfirmasi Hapus Kelas",
            f"Hapus kelas '{kelas['nama']}' beserta seluruh siswa dan nilainya di kelas ini?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            # Hapus siswa di kelas ini juga agar tidak tersisa tanpa kelas
            siswa_ids = [s["id"] for s in self.db.list_siswa(kelas_id)]
            if siswa_ids:
                self.db.delete_siswa_massal(siswa_ids)
            self.db.delete_kelas(kelas_id)
            self.refresh()
            self.data_changed.emit()

    def _tambah_mapel(self) -> None:
        nama, ok = QInputDialog.getText(self, "Tambah Mapel", "Nama Mata Pelajaran:")
        if not (ok and nama.strip()):
            return
        kkm, ok2 = QInputDialog.getInt(self, "KKM", f"KKM untuk {nama.strip()}:", 70, 0, 100)
        if not ok2:
            return
        mid = self.db.add_mapel(nama.strip(), kkm, len(self.db.list_mapel()) + 1)
        self.refresh()
        idx = self.cb_mapel.findData(mid)
        if idx >= 0:
            self.cb_mapel.setCurrentIndex(idx)
        self.data_changed.emit()

    def _hapus_mapel(self) -> None:
        mapel_id = self.cb_mapel.currentData()
        if not mapel_id:
            return
        all_mapel = self.db.list_mapel()
        if len(all_mapel) <= 1:
            QMessageBox.warning(
                self,
                "Tidak Dapat Dihapus",
                "Minimal harus ada 1 mata pelajaran. Tambahkan mapel lain terlebih dahulu sebelum menghapus ini.",
            )
            return
        mapel = next((m for m in all_mapel if m["id"] == mapel_id), None)
        if not mapel:
            return
        ans = QMessageBox.question(
            self,
            "Konfirmasi Hapus Mapel",
            f"Hapus mata pelajaran '{mapel['nama']}' beserta seluruh nilainya?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.db.delete_mapel(mapel_id)
            self.refresh()
            self.data_changed.emit()

    def _tambah_siswa(self) -> None:
        kelas_id = self.cb_kelas.currentData()
        if not kelas_id:
            return
        nama, ok = QInputDialog.getText(
            self,
            "Tambah Siswa",
            "Nama Siswa (pisahkan dengan koma untuk tambah banyak sekaligus):",
        )
        if not (ok and nama.strip()):
            return
        for part in nama.split(","):
            nm = part.strip()
            if nm:
                self.db.add_siswa("", "", nm, "L", kelas_id)
        self._load_grid()
        self.data_changed.emit()

    def _hapus_siswa_terpilih(self) -> None:
        checked_ids: list[int] = []
        for r in range(self.table.rowCount()):
            it = self.table.item(r, COL_CHECK)
            if it and it.checkState() == Qt.CheckState.Checked:
                checked_ids.append(self._siswa_list[r]["id"])

        if not checked_ids:
            r = self.table.currentRow()
            if 0 <= r < len(self._siswa_list):
                checked_ids.append(self._siswa_list[r]["id"])

        if not checked_ids:
            QMessageBox.information(
                self, "Info", "Centang siswa yang ingin dihapus (atau pilih satu baris)."
            )
            return

        ans = QMessageBox.question(
            self,
            "Konfirmasi Hapus Massal",
            f"Hapus {len(checked_ids)} siswa terpilih beserta seluruh nilainya?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            self.db.delete_siswa_massal(checked_ids)
            self._load_grid()
            self.data_changed.emit()

    def _tambah_kolom_isian(self) -> None:
        if not self._komp_list:
            return
        names = [f"{k['kode']} - {k['nama']}" for k in self._komp_list]
        pilih, ok = QInputDialog.getItem(
            self, "Tambah Kolom Nilai", "Pilih komponen:", names, 0, False
        )
        if not ok:
            return
        k = self._komp_list[names.index(pilih)]
        existing_labels = [lbl for kd, lbl in self._col_defs if kd["id"] == k["id"]]
        next_num = len(existing_labels) + 1
        new_label = f"{k['kode']}{next_num}"

        insert_pos = 0
        for idx, (kd, _lbl) in enumerate(self._col_defs):
            if kd["id"] == k["id"]:
                insert_pos = idx + 1
        self._col_defs.insert(insert_pos, (k, new_label))

        self._loading = True
        col_idx = COL_NILAI_START + insert_pos
        self.table.insertColumn(col_idx)
        self.table.setHorizontalHeaderItem(
            col_idx, QTableWidgetItem(f"{new_label}\n({k['bobot']:g}%)")
        )
        for r in range(self.table.rowCount()):
            it = QTableWidgetItem("")
            it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self.table.setItem(r, col_idx, it)
        self._loading = False

    def _hapus_kolom_isian(self) -> None:
        if not self._col_defs:
            return
        labels = [f"{lbl} ({k['nama']})" for k, lbl in self._col_defs]
        pilih, ok = QInputDialog.getItem(
            self, "Hapus Kolom Nilai", "Pilih kolom yang ingin dihapus:", labels, 0, False
        )
        if not ok:
            return
        idx = labels.index(pilih)
        k, lbl = self._col_defs[idx]

        ans = QMessageBox.question(
            self,
            "Konfirmasi Hapus Kolom",
            f"Hapus kolom '{lbl}' beserta seluruh nilai di kolom tersebut untuk kelas ini?",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return

        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        try:
            self.db.delete_nilai_kolom(ta_id, kelas_id, mapel_id, k["id"], lbl)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Hapus Kolom", str(exc))
            return

        self._col_defs.pop(idx)
        self._loading = True
        self.table.removeColumn(COL_NILAI_START + idx)
        for r in range(self.table.rowCount()):
            self._update_row_summary(r)
        self._update_class_summary()
        self._loading = False
        self.data_changed.emit()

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
            QMessageBox.critical(self, "Gagal Import", str(exc))
            return

        lines = [
            f"Siswa baru ditambahkan: {summary.siswa_baru}",
            f"Baris nilai berhasil diimpor: {summary.nilai_berhasil}",
        ]
        if summary.kelas_baru:
            lines.insert(0, "Kelas baru dibuat otomatis: " + ", ".join(summary.kelas_baru))
        if summary.sheet_diproses:
            lines.append("\nSheet diproses:\n- " + "\n- ".join(summary.sheet_diproses))
        if summary.gagal:
            lines.append(f"\nGagal ({len(summary.gagal)}):\n- " + "\n- ".join(summary.gagal[:8]))
        QMessageBox.information(self, "Hasil Import Excel", "\n".join(lines))
        self.refresh()
        self.data_changed.emit()

    def _unduh_template(self) -> None:
        if not self._komp_list:
            return
        dlg = _TemplateDialog(self._komp_list, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        jumlah = {kode: sp.value() for kode, sp in dlg.spins.items()}
        path, _ = QFileDialog.getSaveFileName(
            self, "Simpan Template Excel", "template_legger.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        try:
            buat_template_excel(path, self._siswa_list, self._komp_list, jumlah)
            QMessageBox.information(self, "Berhasil", f"Template disimpan ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal", str(exc))

    def _export_excel(self) -> None:
        ta_id = self.get_ta_id()
        kelas_id = self.cb_kelas.currentData()
        mapel_id = self.cb_mapel.currentData()
        if not (ta_id and kelas_id and mapel_id):
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export Legger ke Excel", "legger_nilai.xlsx", "Excel Files (*.xlsx)"
        )
        if not path:
            return
        try:
            export_nilai_excel(self.db, path, ta_id, kelas_id, mapel_id)
            QMessageBox.information(self, "Berhasil", f"Legger diekspor ke:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Export", str(exc))
