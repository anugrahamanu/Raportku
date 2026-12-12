import re
from decimal import Decimal
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from app.calculator import (
    Komponen,
    hitung_nilai_akhir,
    hitung_skor_komponen,
    tentukan_predikat,
)
from app.database import Database
from app.ui.theme import icon_color_for_theme, set_btn_icon


def _parse_numbers(text: str) -> tuple[list[float], str | None]:
    """Mem-parse angka 0-100 yang dipisahkan koma atau spasi (mis. '80, 85 90')."""
    raw = text.strip()
    if not raw:
        return [], None
    tokens = [t for t in re.split(r"[\s,;]+", raw) if t]
    nums: list[float] = []
    for tok in tokens:
        try:
            v = float(tok.replace(",", "."))
        except ValueError:
            return [], f"'{tok}' bukan angka"
        if v < 0 or v > 100:
            return [], f"{v:g} harus di antara 0–100"
        nums.append(v)
    return nums, None


class _KomponenRow(QFrame):
    """Satu baris ringkas untuk satu komponen nilai."""

    changed = Signal()

    def __init__(self, komp: dict):
        super().__init__()
        self.komp = komp
        self.setFrameShape(QFrame.Shape.StyledPanel)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        header = QHBoxLayout()
        self.lbl_title = QLabel(f"{komp['nama']} ({komp['kode']})")
        self.lbl_title.setStyleSheet("font-weight: 600; font-size: 13px; border: none; background: transparent;")
        self.lbl_badge = QLabel(f"Bobot {komp['bobot']:g}%")
        self.lbl_badge.setStyleSheet("font-size: 12px; color: #2563EB; font-weight: 600; border: none; background: transparent;")
        header.addWidget(self.lbl_title)
        header.addStretch()
        header.addWidget(self.lbl_badge)
        layout.addLayout(header)

        input_row = QHBoxLayout()
        input_row.setSpacing(10)
        self.ed_nilai = QLineEdit()
        kode_u = komp["kode"].upper()
        if kode_u in ("UTS", "UAS", "PTS", "PAS", "SAS"):
            self.ed_nilai.setPlaceholderText("Contoh: 85")
        else:
            self.ed_nilai.setPlaceholderText("Contoh: 80, 85, 90 (pisah koma/spasi)")
        self.ed_nilai.textChanged.connect(self._on_changed)
        input_row.addWidget(self.ed_nilai, stretch=1)

        self.lbl_skor = QLabel("Skor: -")
        self.lbl_skor.setMinimumWidth(92)
        self.lbl_skor.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.lbl_skor.setStyleSheet("font-weight: 600; border: none; background: transparent;")
        input_row.addWidget(self.lbl_skor)
        layout.addLayout(input_row)

        self.apply_theme("terang")

    def apply_theme(self, tema: str) -> None:
        if tema == "gelap":
            self.setStyleSheet(
                "QFrame { background: #1E293B; border: 1px solid #334155; border-radius: 8px; }"
            )
        else:
            self.setStyleSheet(
                "QFrame { background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; }"
            )

    def _on_changed(self) -> None:
        vals, err = _parse_numbers(self.ed_nilai.text())
        if err:
            self.lbl_skor.setText("Invalid")
            self.lbl_skor.setStyleSheet("font-weight: 600; color: #DC2626; border: none; background: transparent;")
        elif vals:
            skor = hitung_skor_komponen(vals, self.komp["metode"], desimal=1)
            self.lbl_skor.setText(f"Skor: {skor}")
            self.lbl_skor.setStyleSheet("font-weight: 600; color: #2563EB; border: none; background: transparent;")
        else:
            self.lbl_skor.setText("Skor: -")
            self.lbl_skor.setStyleSheet("font-weight: 500; color: #64748B; border: none; background: transparent;")
        self.changed.emit()

    def get_values(self) -> tuple[list[float], str | None]:
        return _parse_numbers(self.ed_nilai.text())

    def reset(self) -> None:
        self.ed_nilai.clear()


class KalkulatorView(QWidget):
    nilai_saved = Signal()

    def __init__(self, db: Database, get_ta_id):
        super().__init__()
        self.db = db
        self.get_ta_id = get_ta_id
        self._rows: list[_KomponenRow] = []
        self._komp_list: list[dict] = []
        self._tema = "terang"
        self._build_ui()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # Bar atas ringkas
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(QLabel("Mapel:"))
        self.cb_mapel = QComboBox()
        self.cb_mapel.setMinimumWidth(160)
        self.cb_mapel.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.cb_mapel.currentIndexChanged.connect(self._rebuild_rows)
        top.addWidget(self.cb_mapel)

        top.addSpacing(8)
        top.addWidget(QLabel("KKM:"))
        self.sp_kkm = QSpinBox()
        self.sp_kkm.setRange(0, 100)
        self.sp_kkm.setValue(70)
        self.sp_kkm.setFixedWidth(68)
        self.sp_kkm.valueChanged.connect(self._recalc)
        top.addWidget(self.sp_kkm)

        top.addStretch()

        self.btn_reset = QPushButton("Reset")
        self.btn_reset.clicked.connect(self._reset_all)
        top.addWidget(self.btn_reset)
        root.addLayout(top)

        # Konten utama 2 kolom: Kiri = Input Nilai, Kanan = Kartu Hasil Raport
        body = QHBoxLayout()
        body.setSpacing(16)

        # Kolom Kiri (Input)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.rows_container = QWidget()
        self.rows_layout = QVBoxLayout(self.rows_container)
        self.rows_layout.setContentsMargins(0, 0, 4, 0)
        self.rows_layout.setSpacing(10)
        scroll.setWidget(self.rows_container)
        body.addWidget(scroll, stretch=3)

        # Kolom Kanan (Kartu Hasil)
        self.result_card = QFrame()
        self.result_card.setMinimumWidth(260)
        self.result_card.setMaximumWidth(340)
        res = QVBoxLayout(self.result_card)
        res.setContentsMargins(18, 18, 18, 18)
        res.setSpacing(10)

        self.lbl_res_title = QLabel("HASIL NILAI RAPORT")
        self.lbl_res_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_res_title.setStyleSheet(
            "font-size: 11px; font-weight: 700; letter-spacing: 1px; color: #64748B; border: none; background: transparent;"
        )
        res.addWidget(self.lbl_res_title)

        self.lbl_nilai = QLabel("-")
        self.lbl_nilai.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_nilai.setStyleSheet(
            "font-size: 52px; font-weight: bold; color: #1E40AF; border: none; background: transparent;"
        )
        res.addWidget(self.lbl_nilai)

        self.lbl_predikat = QLabel("Predikat: -")
        self.lbl_predikat.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_predikat.setStyleSheet(
            "font-size: 15px; font-weight: 600; border: none; background: transparent;"
        )
        res.addWidget(self.lbl_predikat)

        self.lbl_status = QLabel("Isi nilai komponen di sebelah kiri")
        self.lbl_status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_status.setWordWrap(True)
        self.lbl_status.setStyleSheet("font-size: 12px; color: #64748B; border: none; background: transparent;")
        res.addWidget(self.lbl_status)

        self.lbl_rumus = QLabel("")
        self.lbl_rumus.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_rumus.setWordWrap(True)
        res.addWidget(self.lbl_rumus)

        res.addStretch()

        # Simpan ke Legger Siswa
        lbl_simpan = QLabel("Simpan ke Legger Siswa:")
        lbl_simpan.setStyleSheet("font-size: 12px; font-weight: 600; border: none; background: transparent;")
        res.addWidget(lbl_simpan)

        self.cb_siswa = QComboBox()
        res.addWidget(self.cb_siswa)

        self.btn_simpan_siswa = QPushButton("Simpan ke Siswa")
        self.btn_simpan_siswa.setProperty("primary", True)
        self.btn_simpan_siswa.clicked.connect(self._simpan_ke_siswa)
        res.addWidget(self.btn_simpan_siswa)

        body.addWidget(self.result_card, stretch=2)
        root.addLayout(body, stretch=1)

    def apply_theme(self, tema: str) -> None:
        self._tema = tema
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_reset, "refresh", fg)
        set_btn_icon(self.btn_simpan_siswa, "save", "#FFFFFF")
        for row in self._rows:
            row.apply_theme(tema)
        if tema == "gelap":
            self.result_card.setStyleSheet(
                "QFrame { background: #1E293B; border: 1px solid #334155; border-radius: 10px; }"
            )
            self.lbl_rumus.setStyleSheet(
                "color: #94A3B8; font-size: 12px; border: none; background: transparent;"
            )
        else:
            self.result_card.setStyleSheet(
                "QFrame { background: #F8FAFC; border: 1px solid #CBD5E1; border-radius: 10px; }"
            )
            self.lbl_rumus.setStyleSheet(
                "color: #475569; font-size: 12px; border: none; background: transparent;"
            )

    def refresh(self) -> None:
        cur_m = self.cb_mapel.currentData()
        self.cb_mapel.blockSignals(True)
        self.cb_mapel.clear()
        self.cb_mapel.addItem("Umum (Default)", None)
        for m in self.db.list_mapel():
            self.cb_mapel.addItem(m["nama"], m["id"])
        im = self.cb_mapel.findData(cur_m)
        if im >= 0:
            self.cb_mapel.setCurrentIndex(im)
        self.cb_mapel.blockSignals(False)

        cur_s = self.cb_siswa.currentData()
        self.cb_siswa.blockSignals(True)
        self.cb_siswa.clear()
        for s in self.db.list_siswa():
            kls = f" ({s['nama_kelas']})" if s.get("nama_kelas") else ""
            self.cb_siswa.addItem(f"{s['nama']}{kls}", s["id"])
        isw = self.cb_siswa.findData(cur_s)
        if isw >= 0:
            self.cb_siswa.setCurrentIndex(isw)
        self.cb_siswa.blockSignals(False)

        self._rebuild_rows()

    def _rebuild_rows(self) -> None:
        ta_id = self.get_ta_id()
        if not ta_id:
            return
        mapel_id = self.cb_mapel.currentData()
        if mapel_id is not None:
            mapel = next((m for m in self.db.list_mapel() if m["id"] == mapel_id), None)
            if mapel:
                self.sp_kkm.blockSignals(True)
                self.sp_kkm.setValue(int(mapel["kkm"]))
                self.sp_kkm.blockSignals(False)
            self._komp_list = self.db.get_komponen_efektif(ta_id, mapel_id)
        else:
            self._komp_list = self.db.list_komponen(ta_id, mapel_id=None, hanya_aktif=True)

        # Simpan nilai yang sudah diketik agar tidak hilang saat ganti mapel
        saved_texts = {
            row.komp["kode"].strip().upper(): row.ed_nilai.text()
            for row in self._rows
        }

        while self.rows_layout.count():
            item = self.rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._rows.clear()

        for k in self._komp_list:
            row = _KomponenRow(k)
            row.apply_theme(self._tema)
            prev = saved_texts.get(k["kode"].strip().upper(), "")
            if prev:
                row.ed_nilai.setText(prev)
            row.changed.connect(self._recalc)
            self._rows.append(row)
            self.rows_layout.addWidget(row)
        self.rows_layout.addStretch()
        self._recalc()

    def _recalc(self) -> None:
        if not self._komp_list:
            self.lbl_nilai.setText("-")
            self.lbl_predikat.setText("Predikat: -")
            self.lbl_status.setText("Belum ada komponen nilai aktif.")
            self.lbl_rumus.setText("")
            return

        nilai_dict: dict[str, list[float]] = {}
        komp_objs: list[Komponen] = []
        rincian_parts: list[str] = []

        for row in self._rows:
            k = row.komp
            vals, err = row.get_values()
            if err:
                self.lbl_nilai.setText("!")
                self.lbl_nilai.setStyleSheet(
                    "font-size: 52px; font-weight: bold; color: #DC2626; border: none; background: transparent;"
                )
                self.lbl_status.setText(f"Periksa {k['kode']}: {err}")
                return
            nilai_dict[k["kode"]] = vals
            komp_objs.append(
                Komponen(k["kode"], k["nama"], k["bobot"], k["metode"], bool(k["wajib"]))
            )
            skor = hitung_skor_komponen(vals, k["metode"], desimal=1)
            if skor is not None:
                rincian_parts.append(f"{k['kode']} {skor}×{k['bobot']:g}%")

        desimal = int(self.db.get_pengaturan("pembulatan", "0"))
        predikat_list = self.db.list_predikat()
        akhir = hitung_nilai_akhir(nilai_dict, komp_objs, desimal=desimal)

        if akhir is None:
            self.lbl_nilai.setText("-")
            self.lbl_nilai.setStyleSheet(
                "font-size: 52px; font-weight: bold; color: #64748B; border: none; background: transparent;"
            )
            self.lbl_predikat.setText("Predikat: -")
            self.lbl_status.setText("Lengkapi semua komponen wajib")
            self.lbl_rumus.setText(" + ".join(rincian_parts))
            return

        huruf, ket = tentukan_predikat(akhir, predikat_list)
        kkm = self.sp_kkm.value()
        tuntas = akhir >= Decimal(str(kkm))
        warna = "#16A34A" if tuntas else "#DC2626"

        self.lbl_nilai.setText(str(akhir))
        self.lbl_nilai.setStyleSheet(
            f"font-size: 52px; font-weight: bold; color: {warna}; border: none; background: transparent;"
        )
        self.lbl_predikat.setText(f"Predikat {huruf} — {ket}")
        self.lbl_status.setText(
            f"{'Tuntas' if tuntas else 'Belum Tuntas'} • KKM {kkm}"
        )
        self.lbl_status.setStyleSheet(
            f"font-size: 12px; font-weight: 600; color: {warna}; border: none; background: transparent;"
        )
        self.lbl_rumus.setText(" + ".join(rincian_parts))

    def _reset_all(self) -> None:
        for row in self._rows:
            row.reset()

    def _simpan_ke_siswa(self) -> None:
        ta_id = self.get_ta_id()
        mapel_id = self.cb_mapel.currentData()
        siswa_id = self.cb_siswa.currentData()
        if not ta_id:
            return
        if not mapel_id:
            QMessageBox.warning(
                self,
                "Pilih Mapel",
                "Pilih Mata Pelajaran terlebih dahulu (bukan Umum) untuk menyimpan ke siswa.",
            )
            return
        if not siswa_id:
            QMessageBox.warning(
                self, "Pilih Siswa", "Tambahkan dan pilih siswa terlebih dahulu."
            )
            return

        try:
            saved = 0
            for row in self._rows:
                k = row.komp
                vals, err = row.get_values()
                if err:
                    QMessageBox.warning(self, "Validasi", f"Periksa {k['kode']}: {err}")
                    return
                for idx, v in enumerate(vals, start=1):
                    label = f"{k['kode']}{idx}" if len(vals) > 1 else k["kode"]
                    self.db.upsert_nilai(
                        siswa_id=siswa_id,
                        mapel_id=mapel_id,
                        tahun_ajaran_id=ta_id,
                        komponen_id=k["id"],
                        label=label,
                        nilai=v,
                    )
                    saved += 1
        except Exception as exc:
            QMessageBox.critical(self, "Gagal Menyimpan", str(exc))
            return

        QMessageBox.information(
            self,
            "Tersimpan",
            f"{saved} isian nilai berhasil disimpan ke {self.cb_siswa.currentText()}.",
        )
        self.nilai_saved.emit()
