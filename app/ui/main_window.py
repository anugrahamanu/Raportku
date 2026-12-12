from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from app.database import Database
from app.settings import APP_VERSION
from app.ui.kalkulator_view import KalkulatorView
from app.ui.legger_view import LeggerView
from app.ui.settings_view import SettingsView
from app.ui.theme import get_stylesheet, icon_color_for_theme, set_btn_icon
from app.updater import UpdateCheckThread, UpdateInfo

PANDUAN_HTML = """
<h2 style="margin-top:0; color:#1E40AF;">Panduan Singkat RaportKu</h2>
<p>Aplikasi ini membantu Anda menghitung nilai akhir raport secara otomatis dan cepat.</p>

<h3>1. Memulai di Tab Legger Nilai</h3>
<ul>
  <li><b>Pilih / Tambah Kelas &amp; Mapel:</b> Pilih dari daftar di atas, atau klik tombol <b>+</b> di sebelahnya untuk menambah atau menghapus kelas/mapel.</li>
  <li><b>Atur KKM:</b> Ubah angka di kotak <b>KKM</b> sesuai mata pelajaran Anda.</li>
  <li><b>Tambah Siswa:</b> Klik <b>Tambah Siswa</b> (bisa ketik banyak nama sekaligus, pisahkan dengan tanda koma).</li>
</ul>

<h3>2. Mengisi &amp; Mengedit Nilai</h3>
<ul>
  <li><b>Ketik nilai langsung di tabel</b> (angka 0–100). Nilai Raport, Predikat, dan Status (Tuntas/Belum Tuntas) akan <b>langsung terhitung otomatis</b>.</li>
  <li><b>Hijau</b> berarti Tuntas (≥ KKM), <b>Merah</b> berarti Belum Tuntas (&lt; KKM).</li>
  <li><b>Ubah nama siswa:</b> Klik 2 kali pada nama siswa di tabel, lalu tekan Enter.</li>
  <li><b>Tambah / Hapus Kolom Nilai (mis. NH2, NH3, UH2):</b> Klik tombol <b>Kelola ▾</b>.</li>
  <li><b>Hapus banyak siswa sekaligus:</b> Centang kotak di sebelah kiri nama siswa, lalu klik <b>Kelola ▾ → Hapus Siswa Terpilih</b>.</li>
</ul>

<h3>3. Memasukkan Data dari Excel (Otomatis)</h3>
<ul>
  <li>Cukup <b>seret &amp; jatuhkan file Excel (.xlsx)</b> ke dalam tabel Legger, atau klik <b>Excel ▾ → Import Otomatis</b>.</li>
  <li>Jika file Excel memiliki kolom <b>Kelas</b> atau berisi <b>banyak sheet per kelas</b> (mis. sheet <i>VII-A</i>, <i>VII-B</i>), kelasnya akan <b>otomatis dibuatkan</b>.</li>
  <li>Belum punya format Excel? Klik <b>Excel ▾ → Unduh Template Excel</b>.</li>
</ul>

<h3>4. Mengambil Nilai untuk Raport / e-Rapor</h3>
<ul>
  <li>Klik tombol biru <b>Salin Nilai Raport</b> di pojok kanan atas.</li>
  <li>Buka e-Rapor atau Excel raport Anda, lalu tekan <b>Ctrl + V (Paste)</b>.</li>
  <li>Atau klik <b>Excel ▾ → Export Legger ke Excel</b> untuk menyimpan seluruh tabel.</li>
</ul>

<h3>5. Kalkulator Cepat &amp; Pengaturan Bobot</h3>
<ul>
  <li><b>Kalkulator Cepat:</b> Cocok untuk hitung cepat 1 siswa. Ketik 1 atau banyak nilai dipisah koma/spasi (contoh: <code>80, 85, 90</code>), hasilnya langsung muncul dan bisa disimpan ke siswa.</li>
  <li><b>Pengaturan Bobot:</b> Ubah bobot komponen (mis. NH, UH, UTS, UAS) sesuai kebijakan sekolah. Pastikan <b>total bobot = 100%</b> sebelum menyimpan.</li>
</ul>
"""


class _PanduanDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Panduan Penggunaan RaportKu")
        self.resize(580, 520)
        layout = QVBoxLayout(self)
        browser = QTextBrowser()
        browser.setHtml(PANDUAN_HTML)
        layout.addWidget(browser)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("Tutup")
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.setWindowTitle("RaportKu — Legger & Kalkulator Nilai Otomatis")
        self._apply_responsive_geometry()

        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(8)

        # Bar atas: judul, pemilih semester, dan tombol Mode Terang/Gelap
        bar = QHBoxLayout()
        bar.setSpacing(8)
        self.lbl_app = QLabel("RaportKu — Legger Nilai")
        self.lbl_app.setStyleSheet("font-size: 16px; font-weight: bold; color: #2563EB;")
        bar.addWidget(self.lbl_app)
        bar.addStretch()

        bar.addWidget(QLabel("Semester:"))
        self.cb_ta = QComboBox()
        self.cb_ta.setMinimumWidth(170)
        self.cb_ta.setMaximumWidth(250)
        self.cb_ta.currentIndexChanged.connect(self._on_ta_changed)
        bar.addWidget(self.cb_ta)

        self.btn_panduan = QPushButton("Panduan")
        self.btn_panduan.setToolTip("Buka panduan cara penggunaan aplikasi")
        self.btn_panduan.clicked.connect(self._buka_panduan)
        bar.addWidget(self.btn_panduan)

        self.btn_tema = QPushButton()
        self.btn_tema.setToolTip("Ganti antara Mode Terang dan Mode Gelap")
        self.btn_tema.clicked.connect(self._toggle_tema)
        bar.addWidget(self.btn_tema)
        root.addLayout(bar)

        # 3 Tab utama yang fokus & ringkas
        self.tabs = QTabWidget()
        self.tabs.setUsesScrollButtons(True)
        self.legger_view = LeggerView(self.db, self.current_ta_id)
        self.kalkulator_view = KalkulatorView(self.db, self.current_ta_id)
        self.settings_view = SettingsView(self.db, self.current_ta_id)

        self.tabs.addTab(self.legger_view, "Legger Nilai")
        self.tabs.addTab(self.kalkulator_view, "Kalkulator Cepat")
        self.tabs.addTab(self.settings_view, "Pengaturan Bobot")

        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.legger_view.data_changed.connect(self._on_data_changed)
        self.kalkulator_view.nilai_saved.connect(self.refresh_all)
        self.settings_view.settings_changed.connect(self._on_settings_changed)

        root.addWidget(self.tabs)

        self.lbl_footer = QLabel(
            f'Dibuat dengan <span style="color:#EF4444;">&#10084;</span> dev by <b>Anugh Studio</b> &nbsp;&bull;&nbsp; v{APP_VERSION}'
        )
        self.lbl_footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.lbl_footer)

        self.setCentralWidget(central)

        self._tema = self.db.get_pengaturan("tema", "terang")
        self._apply_theme(self._tema)
        self._load_ta_combo()
        self.refresh_all()

        # Cek update otomatis di background (aman saat offline)
        self._update_thread: UpdateCheckThread | None = None
        QTimer.singleShot(1500, self._start_update_check)

    def _apply_responsive_geometry(self) -> None:
        self.setMinimumSize(820, 520)
        screen = QGuiApplication.primaryScreen()
        if screen:
            avail = screen.availableGeometry()
            w = min(1120, max(840, avail.width() - 48))
            h = min(680, max(540, avail.height() - 64))
            self.resize(w, h)
        else:
            self.resize(1024, 640)

    def _toggle_tema(self) -> None:
        self._tema = "gelap" if self._tema == "terang" else "terang"
        self.db.set_pengaturan("tema", self._tema)
        self._apply_theme(self._tema)

    def _apply_theme(self, tema: str) -> None:
        app = QApplication.instance()
        if app:
            app.setStyleSheet(get_stylesheet(tema))
        fg = icon_color_for_theme(tema)
        set_btn_icon(self.btn_panduan, "help", fg)
        if tema == "terang":
            self.btn_tema.setText("Mode Gelap")
            set_btn_icon(self.btn_tema, "moon", fg)
        else:
            self.btn_tema.setText("Mode Terang")
            set_btn_icon(self.btn_tema, "sun", fg)

        footer_col = "#94A3B8" if tema == "gelap" else "#64748B"
        self.lbl_footer.setStyleSheet(f"font-size: 11px; color: {footer_col}; padding-top: 2px;")

        for view in (self.legger_view, self.kalkulator_view, self.settings_view):
            if hasattr(view, "apply_theme"):
                view.apply_theme(tema)

    def _buka_panduan(self) -> None:
        dlg = _PanduanDialog(self)
        dlg.exec()

    def _start_update_check(self) -> None:
        url = self.db.get_pengaturan("update_url", "").strip()
        if not url:
            return
        self._update_thread = UpdateCheckThread(url, APP_VERSION, self)
        self._update_thread.update_available.connect(self._on_update_available)
        self._update_thread.start()

    def _on_update_available(self, info: UpdateInfo) -> None:
        msg = (
            f"Versi baru <b>RaportKu v{info.version}</b> sudah tersedia "
            f"(saat ini v{APP_VERSION}).\n\n"
        )
        if info.notes:
            msg += f"Catatan pembaruan:\n{info.notes}\n\n"
        msg += "Data database Anda tetap aman dan tidak akan hilang saat update.\nBuka halaman unduh sekarang?"

        box = QMessageBox(self)
        box.setWindowTitle("Pembaruan Aplikasi Tersedia")
        box.setIcon(QMessageBox.Icon.Information)
        box.setTextFormat(Qt.TextFormat.RichText)
        box.setText(msg.replace("\n", "<br>"))
        btn_dl = box.addButton("Unduh Update", QMessageBox.ButtonRole.AcceptRole)
        box.addButton("Nanti", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() == btn_dl:
            QDesktopServices.openUrl(QUrl(info.url))

    def current_ta_id(self) -> int | None:
        return self.cb_ta.currentData()

    def _load_ta_combo(self) -> None:
        cur = self.cb_ta.currentData()
        self.cb_ta.blockSignals(True)
        self.cb_ta.clear()
        ta_list = self.db.list_tahun_ajaran()
        aktif_id = None
        for ta in ta_list:
            sem = "Ganjil" if ta["semester"] == 1 else "Genap"
            lock = " [Terkunci]" if ta["terkunci"] else ""
            self.cb_ta.addItem(f"{ta['nama']} - {sem}{lock}", ta["id"])
            if ta["aktif"]:
                aktif_id = ta["id"]
        target = cur if (cur and self.cb_ta.findData(cur) >= 0) else aktif_id
        if target is not None:
            idx = self.cb_ta.findData(target)
            if idx >= 0:
                self.cb_ta.setCurrentIndex(idx)
        self.cb_ta.blockSignals(False)

    def _on_ta_changed(self) -> None:
        self.refresh_all()

    def _on_settings_changed(self) -> None:
        self._load_ta_combo()
        self.refresh_all()

    def _on_data_changed(self) -> None:
        self.kalkulator_view.refresh()

    def _on_tab_changed(self, index: int) -> None:
        widget = self.tabs.widget(index)
        if hasattr(widget, "refresh"):
            widget.refresh()

    def refresh_all(self) -> None:
        self.legger_view.refresh()
        self.kalkulator_view.refresh()
        self.settings_view.refresh()
