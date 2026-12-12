from decimal import Decimal
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.calculator import Komponen, hitung_nilai_akhir, validasi_komponen
from app.database import Database
from app.settings import PRESET_KOMPONEN
from app.ui.theme import icon_color_for_theme, set_btn_icon

METODE_LABELS = [
    ("RATA2", "Rata-rata"),
    ("TERTINGGI", "Tertinggi"),
    ("TERENDAH", "Terendah"),
]


class KomponenEditor(QWidget):
    komponen_saved = Signal()

    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._locked = False
        self._loading = False
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # Baris atas: Lingkup mapel + Preset + Salin semester
        top = QHBoxLayout()
        top.addWidget(QLabel("Berlaku untuk:"))
        self.cb_scope = QComboBox()
        self.cb_scope.setMinimumWidth(200)
        self.cb_scope.currentIndexChanged.connect(self._load_komponen)
        top.addWidget(self.cb_scope)

        top.addSpacing(12)
        top.addWidget(QLabel("Preset:"))
        self.cb_preset = QComboBox()
        for name in PRESET_KOMPONEN:
            self.cb_preset.addItem(name)
        top.addWidget(self.cb_preset)

        self.btn_preset = QPushButton("Terapkan Preset")
        self.btn_preset.clicked.connect(self._terapkan_preset)
        top.addWidget(self.btn_preset)

        self.btn_salin = QPushButton("Salin dari Semester Lain")
        self.btn_salin.clicked.connect(self._salin_semester)
        top.addWidget(self.btn_salin)
        top.addStretch()
        root.addLayout(top)

        self.lbl_lock = QLabel("")
        self.lbl_lock.setStyleSheet("color: #DC2626; font-weight: bold;")
        self.lbl_lock.hide()
        root.addWidget(self.lbl_lock)

        # Tabel editor inline
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Kode", "Nama Komponen", "Bobot (%)", "Metode", "Wajib", "Aktif"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.itemChanged.connect(self._recalc_status)
        root.addWidget(self.table)

        # Toolbar aksi baris
        row_tb = QHBoxLayout()
        self.btn_add = QPushButton("Tambah")
        self.btn_add.clicked.connect(self._tambah_baris)
        self.btn_del = QPushButton("Hapus")
        self.btn_del.clicked.connect(self._hapus_baris)
        self.btn_up = QPushButton("Naik")
        self.btn_up.clicked.connect(lambda: self._geser_baris(-1))
        self.btn_down = QPushButton("Turun")
        self.btn_down.clicked.connect(lambda: self._geser_baris(1))
        self.btn_bagi = QPushButton("Bagi Rata")
        self.btn_bagi.clicked.connect(self._bagi_rata)

        row_tb.addWidget(self.btn_add)
        row_tb.addWidget(self.btn_del)
        row_tb.addWidget(self.btn_up)
        row_tb.addWidget(self.btn_down)
        row_tb.addWidget(self.btn_bagi)
        row_tb.addStretch()

        self.lbl_total = QLabel("Total bobot: 0%")
        self.lbl_total.setStyleSheet("font-weight: bold; font-size: 13px;")
        row_tb.addWidget(self.lbl_total)

        self.btn_save = QPushButton("Simpan")
        self.btn_save.setProperty("primary", True)
        self.btn_save.clicked.connect(self._simpan)
        row_tb.addWidget(self.btn_save)
        root.addLayout(row_tb)

        # Pratinjau langsung
        self.lbl_preview = QLabel("")
        self.lbl_preview.setWordWrap(True)
        root.addWidget(self.lbl_preview)

    def apply_theme(self, tema: str) -> None:
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_preset, "check", fg)
        set_btn_icon(self.btn_salin, "copy", fg)
        set_btn_icon(self.btn_add, "add", fg)
        set_btn_icon(self.btn_del, "delete", fg)
        set_btn_icon(self.btn_up, "up", fg)
        set_btn_icon(self.btn_down, "down", fg)
        set_btn_icon(self.btn_bagi, "balance", fg)
        set_btn_icon(self.btn_save, "save", "#FFFFFF")
        if tema == "gelap":
            self.lbl_preview.setStyleSheet(
                "background: #1E293B; border: 1px solid #334155; border-radius: 4px; padding: 8px; color: #CBD5E1;"
            )
        else:
            self.lbl_preview.setStyleSheet(
                "background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 4px; padding: 8px; color: #334155;"
            )

    def refresh(self) -> None:
        current_scope = self.cb_scope.currentData()
        self.cb_scope.blockSignals(True)
        self.cb_scope.clear()
        self.cb_scope.addItem("Semua Mapel (Umum)", None)
        for m in self.db.list_mapel():
            self.cb_scope.addItem(f"Khusus: {m['nama']}", m["id"])
        idx = self.cb_scope.findData(current_scope)
        if idx >= 0:
            self.cb_scope.setCurrentIndex(idx)
        self.cb_scope.blockSignals(False)
        self._load_komponen()

    def _load_komponen(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        self._locked = self.db.is_tahun_ajaran_terkunci(ta_id)
        self._apply_lock_state()

        mapel_id = self.cb_scope.currentData()
        rows = self.db.list_komponen(
            ta_id, mapel_id=mapel_id, hanya_aktif=False, semua_lingkup=False
        )
        self._loading = True
        self.table.setRowCount(0)
        for k in rows:
            self._append_row(
                kode=k["kode"],
                nama=k["nama"],
                bobot=k["bobot"],
                metode=k["metode"],
                wajib=bool(k["wajib"]),
                aktif=bool(k["aktif"]),
                kid=k["id"],
            )
        self._loading = False
        self._recalc_status()

    def _apply_lock_state(self) -> None:
        editable = not self._locked
        self.lbl_lock.setVisible(self._locked)
        if self._locked:
            self.lbl_lock.setText(
                "Semester ini TERKUNCI. Editor hanya-baca; buka kunci di tab Tahun Ajaran untuk mengubah."
            )
        for w in (
            self.btn_preset,
            self.btn_salin,
            self.btn_add,
            self.btn_del,
            self.btn_up,
            self.btn_down,
            self.btn_bagi,
        ):
            w.setEnabled(editable)
        self.table.setEnabled(editable)

    def _append_row(
        self,
        kode: str = "",
        nama: str = "",
        bobot: float = 0.0,
        metode: str = "RATA2",
        wajib: bool = True,
        aktif: bool = True,
        kid: int | None = None,
    ) -> None:
        r = self.table.rowCount()
        self.table.insertRow(r)

        it_kode = QTableWidgetItem(kode)
        it_kode.setData(Qt.ItemDataRole.UserRole, kid)
        self.table.setItem(r, 0, it_kode)
        self.table.setItem(r, 1, QTableWidgetItem(nama))

        sp = QDoubleSpinBox()
        sp.setRange(0.0, 100.0)
        sp.setDecimals(2)
        sp.setValue(float(bobot))
        sp.valueChanged.connect(self._recalc_status)
        self.table.setCellWidget(r, 2, sp)

        cb_metode = QComboBox()
        for val, lbl in METODE_LABELS:
            cb_metode.addItem(lbl, val)
        idx = cb_metode.findData(metode)
        if idx >= 0:
            cb_metode.setCurrentIndex(idx)
        cb_metode.currentIndexChanged.connect(self._recalc_status)
        self.table.setCellWidget(r, 3, cb_metode)

        chk_wajib = QCheckBox()
        chk_wajib.setChecked(wajib)
        chk_wajib.stateChanged.connect(self._recalc_status)
        w_wrap = QWidget()
        wl = QHBoxLayout(w_wrap)
        wl.addWidget(chk_wajib)
        wl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        wl.setContentsMargins(0, 0, 0, 0)
        w_wrap.chk = chk_wajib  # type: ignore[attr-defined]
        self.table.setCellWidget(r, 4, w_wrap)

        chk_aktif = QCheckBox()
        chk_aktif.setChecked(aktif)
        chk_aktif.stateChanged.connect(self._recalc_status)
        a_wrap = QWidget()
        al = QHBoxLayout(a_wrap)
        al.addWidget(chk_aktif)
        al.setAlignment(Qt.AlignmentFlag.AlignCenter)
        al.setContentsMargins(0, 0, 0, 0)
        a_wrap.chk = chk_aktif  # type: ignore[attr-defined]
        self.table.setCellWidget(r, 5, a_wrap)

    def _collect_rows(self) -> list[dict]:
        items: list[dict] = []
        for r in range(self.table.rowCount()):
            it_kode = self.table.item(r, 0)
            it_nama = self.table.item(r, 1)
            sp: QDoubleSpinBox = self.table.cellWidget(r, 2)  # type: ignore[assignment]
            cb: QComboBox = self.table.cellWidget(r, 3)  # type: ignore[assignment]
            w_wrap = self.table.cellWidget(r, 4)
            a_wrap = self.table.cellWidget(r, 5)
            items.append(
                {
                    "id": it_kode.data(Qt.ItemDataRole.UserRole) if it_kode else None,
                    "kode": (it_kode.text() if it_kode else "").strip().upper(),
                    "nama": (it_nama.text() if it_nama else "").strip(),
                    "bobot": sp.value() if sp else 0.0,
                    "metode": cb.currentData() if cb else "RATA2",
                    "wajib": w_wrap.chk.isChecked() if w_wrap else True,  # type: ignore[attr-defined]
                    "aktif": a_wrap.chk.isChecked() if a_wrap else True,  # type: ignore[attr-defined]
                    "urutan": r,
                }
            )
        return items

    def _recalc_status(self) -> None:
        if self._loading:
            return
        items = self._collect_rows()
        aktif = [it for it in items if it["aktif"]]
        total = sum(Decimal(str(it["bobot"])) for it in aktif)
        total_str = f"{total.normalize():f}"

        is_scope_khusus_kosong = (
            self.cb_scope.currentData() is not None and len(aktif) == 0
        )

        valid_ok = False
        err_msg = ""
        if is_scope_khusus_kosong:
            valid_ok = True
            self.lbl_total.setText("Menggunakan set Umum")
            self.lbl_total.setStyleSheet("color: #0F766E; font-weight: bold;")
        else:
            if total == Decimal("100"):
                self.lbl_total.setText(f"Total bobot: {total_str}%")
                self.lbl_total.setStyleSheet("color: #16A34A; font-weight: bold;")
            else:
                self.lbl_total.setText(f"Total bobot: {total_str}% (harus 100%)")
                self.lbl_total.setStyleSheet("color: #DC2626; font-weight: bold;")

            try:
                komp_objs = [
                    Komponen(
                        it["kode"], it["nama"] or it["kode"], it["bobot"], it["metode"], it["wajib"]
                    )
                    for it in aktif
                ]
                validasi_komponen(komp_objs)
                valid_ok = True
            except ValueError as exc:
                err_msg = str(exc)

        self.btn_save.setEnabled(valid_ok and not self._locked)

        # Pratinjau langsung
        if valid_ok and aktif:
            sample_scores = [85, 80, 75, 90, 88, 82]
            nilai_sim = {
                it["kode"]: [sample_scores[i % len(sample_scores)]]
                for i, it in enumerate(aktif)
            }
            komp_objs = [
                Komponen(it["kode"], it["nama"] or it["kode"], it["bobot"], it["metode"], it["wajib"])
                for it in aktif
            ]
            desimal = int(self.db.get_pengaturan("pembulatan", "0"))
            hasil = hitung_nilai_akhir(nilai_sim, komp_objs, desimal=desimal)
            rincian = ", ".join(
                f"{it['kode']}={nilai_sim[it['kode']][0]} ({it['bobot']}%)"
                for it in aktif
            )
            self.lbl_preview.setText(
                f"Pratinjau langsung (siswa contoh): {rincian}  →  Nilai Akhir = {hasil}"
            )
        elif is_scope_khusus_kosong:
            self.lbl_preview.setText(
                "Tidak ada komponen khusus aktif; mapel ini akan memakai set Umum."
            )
        else:
            self.lbl_preview.setText(f"Belum valid: {err_msg}")

    def _tambah_baris(self) -> None:
        self._loading = True
        idx = self.table.rowCount() + 1
        self._append_row(kode=f"K{idx}", nama=f"Komponen {idx}", bobot=0.0)
        self._loading = False
        self._recalc_status()

    def _hapus_baris(self) -> None:
        r = self.table.currentRow()
        if r < 0:
            return
        it_kode = self.table.item(r, 0)
        kid = it_kode.data(Qt.ItemDataRole.UserRole) if it_kode else None
        if kid:
            cnt = self.db.count_nilai_komponen(kid)
            if cnt > 0:
                QMessageBox.warning(
                    self,
                    "Tidak Dapat Dihapus Permanen",
                    f"Komponen ini sudah memiliki {cnt} data nilai.\n"
                    "Komponen akan dinonaktifkan agar nilai lama tetap aman.",
                )
                a_wrap = self.table.cellWidget(r, 5)
                if a_wrap:
                    a_wrap.chk.setChecked(False)  # type: ignore[attr-defined]
                self._recalc_status()
                return
        self.table.removeRow(r)
        self._recalc_status()

    def _geser_baris(self, delta: int) -> None:
        r = self.table.currentRow()
        target = r + delta
        if r < 0 or target < 0 or target >= self.table.rowCount():
            return
        items = self._collect_rows()
        items[r], items[target] = items[target], items[r]
        self._loading = True
        self.table.setRowCount(0)
        for it in items:
            self._append_row(
                it["kode"],
                it["nama"],
                it["bobot"],
                it["metode"],
                it["wajib"],
                it["aktif"],
                it["id"],
            )
        self._loading = False
        self.table.selectRow(target)
        self._recalc_status()

    def _bagi_rata(self) -> None:
        items = self._collect_rows()
        aktif_idx = [i for i, it in enumerate(items) if it["aktif"]]
        if not aktif_idx:
            return
        n = len(aktif_idx)
        dasar = round(100.0 / n, 2)
        sisa = round(100.0 - dasar * n, 2)
        self._loading = True
        for pos, r in enumerate(aktif_idx):
            sp: QDoubleSpinBox = self.table.cellWidget(r, 2)  # type: ignore[assignment]
            val = round(dasar + (sisa if pos == n - 1 else 0.0), 2)
            sp.setValue(val)
        self._loading = False
        self._recalc_status()

    def _terapkan_preset(self) -> None:
        name = self.cb_preset.currentText()
        preset = PRESET_KOMPONEN.get(name, [])
        self._loading = True
        self.table.setRowCount(0)
        for k in preset:
            self._append_row(k.kode, k.nama, k.bobot, k.metode, k.wajib, True, None)
        self._loading = False
        self._recalc_status()

    def _salin_semester(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        lain = [t for t in self.db.list_tahun_ajaran() if t["id"] != ta_id]
        if not lain:
            QMessageBox.information(self, "Info", "Belum ada semester lain untuk disalin.")
            return
        labels = [
            f"{t['nama']} - Semester {t['semester']}" for t in lain
        ]
        pilih, ok = QInputDialog.getItem(
            self, "Salin Komponen", "Pilih semester sumber:", labels, 0, False
        )
        if not ok:
            return
        sumber = lain[labels.index(pilih)]
        try:
            n = self.db.salin_komponen_dari_semester(sumber["id"], ta_id)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal", str(exc))
            return
        QMessageBox.information(
            self, "Berhasil", f"{n} komponen berhasil disalin dari {pilih}."
        )
        self._load_komponen()
        self.komponen_saved.emit()

    def _simpan(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        mapel_id = self.cb_scope.currentData()
        items = self._collect_rows()
        try:
            self.db.save_komponen_set(ta_id, mapel_id, items)
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Menyimpan", str(exc))
            return
        QMessageBox.information(self, "Tersimpan", "Komponen nilai berhasil disimpan.")
        self._load_komponen()
        self.komponen_saved.emit()
