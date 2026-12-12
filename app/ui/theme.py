import tempfile
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QPushButton


def _ensure_arrow_icons(tema: str) -> tuple[str, str, str]:
    """Membuat file PNG panah atas, bawah, dan centang tajam untuk QSS image: url(...)."""
    out_dir = Path(tempfile.gettempdir()) / "raportku_ui_icons"
    out_dir.mkdir(parents=True, exist_ok=True)
    color = "#F1F5F9" if tema == "gelap" else "#0F172A"
    up_path = out_dir / f"arrow_up_{tema}.png"
    down_path = out_dir / f"arrow_down_{tema}.png"
    check_path = out_dir / "check_white.png"

    for path, direction in ((up_path, "up"), (down_path, "down")):
        pm = QPixmap(12, 12)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(QColor(color)))
        if direction == "up":
            poly = QPolygonF([QPointF(6.0, 2.5), QPointF(10.5, 9.0), QPointF(1.5, 9.0)])
        else:
            poly = QPolygonF([QPointF(1.5, 3.0), QPointF(10.5, 3.0), QPointF(6.0, 9.5)])
        p.drawPolygon(poly)
        p.end()
        pm.save(str(path), "PNG")

    pm_c = QPixmap(14, 14)
    pm_c.fill(Qt.GlobalColor.transparent)
    pc = QPainter(pm_c)
    pc.setRenderHint(QPainter.RenderHint.Antialiasing)
    pc.setPen(QPen(QColor("#FFFFFF"), 2.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    pc.drawLine(QPointF(2.5, 7.2), QPointF(5.5, 10.5))
    pc.drawLine(QPointF(5.5, 10.5), QPointF(11.5, 3.5))
    pc.end()
    pm_c.save(str(check_path), "PNG")

    return up_path.as_posix(), down_path.as_posix(), check_path.as_posix()


def make_icon(name: str, color: str = "#1E293B", size: int = 20) -> QIcon:
    """Membuat ikon vektor tebal dan jelas dengan QPainter (tanpa file eksternal)."""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    qcol = QColor(color)
    pen = QPen(
        qcol,
        2.2,
        Qt.PenStyle.SolidLine,
        Qt.PenCapStyle.RoundCap,
        Qt.PenJoinStyle.RoundJoin,
    )
    p.setPen(pen)

    s = float(size)
    m = s * 0.16
    c = s / 2.0

    if name == "add":
        p.drawLine(QPointF(c, m), QPointF(c, s - m))
        p.drawLine(QPointF(m, c), QPointF(s - m, c))
    elif name == "edit":
        p.drawLine(QPointF(m + 1, s - m - 2), QPointF(s - m - 2, m + 1))
        p.drawLine(QPointF(m, s - m), QPointF(m + 5, s - m))
        p.drawLine(QPointF(m, s - m), QPointF(m, s - m - 5))
    elif name == "delete":
        p.drawRoundedRect(QRectF(m + 2, m + 4, s - 2 * m - 4, s - 2 * m - 4), 1.5, 1.5)
        p.drawLine(QPointF(m, m + 4), QPointF(s - m, m + 4))
        p.drawLine(QPointF(c - 2.5, m + 1), QPointF(c + 2.5, m + 1))
    elif name == "save":
        p.drawRoundedRect(QRectF(m, m, s - 2 * m, s - 2 * m), 2, 2)
        p.drawRect(QRectF(m + 3.5, m, s - 2 * m - 7, s * 0.26))
        p.drawRect(QRectF(m + 3.5, s - m - s * 0.28, s - 2 * m - 7, s * 0.28))
    elif name == "refresh":
        p.drawArc(QRectF(m, m, s - 2 * m, s - 2 * m), 45 * 16, 280 * 16)
        p.drawLine(QPointF(s - m - 1, m), QPointF(s - m - 1, m + 5))
        p.drawLine(QPointF(s - m - 1, m + 5), QPointF(s - m - 6, m + 5))
    elif name == "upload":
        p.drawLine(QPointF(c, s - m - 3), QPointF(c, m + 1))
        p.drawLine(QPointF(c, m + 1), QPointF(c - 4.5, m + 5.5))
        p.drawLine(QPointF(c, m + 1), QPointF(c + 4.5, m + 5.5))
        p.drawLine(QPointF(m, s - m), QPointF(s - m, s - m))
    elif name == "download":
        p.drawLine(QPointF(c, m + 1), QPointF(c, s - m - 3))
        p.drawLine(QPointF(c, s - m - 3), QPointF(c - 4.5, s - m - 7.5))
        p.drawLine(QPointF(c, s - m - 3), QPointF(c + 4.5, s - m - 7.5))
        p.drawLine(QPointF(m, s - m), QPointF(s - m, s - m))
    elif name == "excel":
        # Ikon dokumen Excel dengan tanda X
        p.drawRoundedRect(QRectF(m + 1, m, s - 2 * m - 2, s - 2 * m), 2, 2)
        p.drawLine(QPointF(m + 4.5, m + 4.5), QPointF(s - m - 4.5, s - m - 4.5))
        p.drawLine(QPointF(s - m - 4.5, m + 4.5), QPointF(m + 4.5, s - m - 4.5))
    elif name == "print":
        p.drawRect(QRectF(m + 2.5, m, s - 2 * m - 5, s * 0.26))
        p.drawRoundedRect(QRectF(m, m + s * 0.25, s - 2 * m, s * 0.36), 2, 2)
        p.drawRect(QRectF(m + 2.5, s - m - s * 0.28, s - 2 * m - 5, s * 0.28))
    elif name == "up":
        p.drawLine(QPointF(c, m + 1.5), QPointF(c, s - m - 1.5))
        p.drawLine(QPointF(c, m + 1.5), QPointF(c - 4.5, m + 6))
        p.drawLine(QPointF(c, m + 1.5), QPointF(c + 4.5, m + 6))
    elif name == "down":
        p.drawLine(QPointF(c, m + 1.5), QPointF(c, s - m - 1.5))
        p.drawLine(QPointF(c, s - m - 1.5), QPointF(c - 4.5, s - m - 6))
        p.drawLine(QPointF(c, s - m - 1.5), QPointF(c + 4.5, s - m - 6))
    elif name == "copy":
        p.drawRect(QRectF(m + 3.5, m + 3.5, s - 2 * m - 3.5, s - 2 * m - 3.5))
        p.drawLine(QPointF(m, m + s * 0.55), QPointF(m, m))
        p.drawLine(QPointF(m, m), QPointF(m + s * 0.55, m))
    elif name == "lock":
        p.drawRoundedRect(QRectF(m + 1.5, c - 1, s - 2 * m - 3, s - c - m + 1), 2, 2)
        p.drawArc(QRectF(c - 3.5, m, 7, 8), 0, 180 * 16)
    elif name == "check":
        p.drawLine(QPointF(m + 1, c), QPointF(c - 1, s - m - 2))
        p.drawLine(QPointF(c - 1, s - m - 2), QPointF(s - m, m + 2))
    elif name == "sun":
        p.setBrush(QBrush(qcol))
        p.drawEllipse(QPointF(c, c), 3.3, 3.3)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawLine(QPointF(c, m - 1), QPointF(c, m + 1.8))
        p.drawLine(QPointF(c, s - m - 1.8), QPointF(c, s - m + 1))
        p.drawLine(QPointF(m - 1, c), QPointF(m + 1.8, c))
        p.drawLine(QPointF(s - m - 1.8, c), QPointF(s - m + 1, c))
    elif name == "moon":
        p.drawArc(QRectF(m + 1, m + 1, s - 2 * m - 2, s - 2 * m - 2), 45 * 16, 250 * 16)
    elif name == "balance":
        p.drawLine(QPointF(m, c), QPointF(s - m, c))
        p.drawLine(QPointF(c, m + 1), QPointF(c, s - m))
        p.drawLine(QPointF(m + 2, s - m), QPointF(s - m - 2, s - m))
    elif name == "folder":
        p.drawRoundedRect(QRectF(m, m + 3.5, s - 2 * m, s - 2 * m - 3.5), 2, 2)
        p.drawLine(QPointF(m + 1, m + 3.5), QPointF(m + 3.5, m + 1))
        p.drawLine(QPointF(m + 3.5, m + 1), QPointF(c + 1, m + 1))
    elif name == "help":
        p.drawEllipse(QRectF(m, m, s - 2 * m, s - 2 * m))
        p.drawArc(QRectF(c - 2.6, m + 2.6, 5.2, 4.6), 170 * 16, -210 * 16)
        p.drawLine(QPointF(c, c + 0.5), QPointF(c, c + 1.8))
        p.drawPoint(QPointF(c, s - m - 2.6))
    else:
        p.drawPolygon(
            QPolygonF([QPointF(c, m), QPointF(s - m, c), QPointF(c, s - m), QPointF(m, c)])
        )

    p.end()
    return QIcon(pm)


def set_btn_icon(btn: QPushButton, name: str, color: str, size: int = 18) -> None:
    """Memasang ikon dengan ukuran eksplisit agar selalu tampil jelas di tombol."""
    btn.setIcon(make_icon(name, color, size=20))
    btn.setIconSize(QSize(size, size))


LIGHT_QSS = """
QMainWindow, QWidget {
    background-color: #F8FAFC;
    color: #0F172A;
    font-family: "Segoe UI", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}
QTabWidget::pane {
    border: 1px solid #CBD5E1;
    background: #FFFFFF;
    border-radius: 6px;
}
QTabBar::tab {
    background: #E2E8F0;
    color: #334155;
    padding: 7px 13px;
    margin-right: 3px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 500;
}
QTabBar::tab:selected {
    background: #FFFFFF;
    color: #1E40AF;
    font-weight: 600;
    border: 1px solid #CBD5E1;
    border-bottom: none;
}
QTabBar::tab:hover:!selected {
    background: #CBD5E1;
}
QGroupBox {
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
    color: #1E293B;
    background: #FFFFFF;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
QPushButton {
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 11px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #F1F5F9;
    border-color: #94A3B8;
}
QPushButton:pressed {
    background-color: #E2E8F0;
}
QPushButton:disabled {
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}
QPushButton[primary="true"] {
    background-color: #1E40AF;
    color: #FFFFFF;
    border: 1px solid #1E3A8A;
    font-weight: 600;
}
QPushButton[primary="true"]:hover {
    background-color: #1D4ED8;
}
QPushButton[primary="true"]:disabled {
    background-color: #94A3B8;
    border-color: #94A3B8;
}
QPushButton::menu-indicator {
    image: url("__DOWN_ARROW__");
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 9px;
    height: 9px;
    right: 4px;
}
QPushButton[iconOnly="true"]::menu-indicator {
    image: none;
    width: 0px;
}
QCheckBox::indicator, QTableWidget::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #64748B;
    border-radius: 4px;
    background-color: #FFFFFF;
}
QCheckBox::indicator:hover, QTableWidget::indicator:hover {
    border-color: #2563EB;
}
QCheckBox::indicator:checked, QTableWidget::indicator:checked {
    background-color: #2563EB;
    border-color: #1D4ED8;
    image: url("__CHECK_ICON__");
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    padding: 5px 8px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #2563EB;
}
QSpinBox, QDoubleSpinBox {
    padding-right: 22px;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #CBD5E1;
    border-bottom: 1px solid #CBD5E1;
    border-top-right-radius: 5px;
    background: #F1F5F9;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid #CBD5E1;
    border-bottom-right-radius: 5px;
    background: #F1F5F9;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background: #E2E8F0;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("__UP_ARROW__");
    width: 10px;
    height: 10px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("__DOWN_ARROW__");
    width: 10px;
    height: 10px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: 1px solid #CBD5E1;
    border-top-right-radius: 5px;
    border-bottom-right-radius: 5px;
    background: #F1F5F9;
}
QComboBox::down-arrow {
    image: url("__DOWN_ARROW__");
    width: 10px;
    height: 10px;
}
QTableWidget {
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #0F172A;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 5px;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}
QHeaderView::section {
    background-color: #F1F5F9;
    color: #1E293B;
    padding: 6px;
    border: none;
    border-right: 1px solid #CBD5E1;
    border-bottom: 1px solid #CBD5E1;
    font-weight: 600;
}
QScrollArea {
    border: none;
    background: transparent;
}
"""

DARK_QSS = """
QMainWindow, QWidget {
    background-color: #0F172A;
    color: #F1F5F9;
    font-family: "Segoe UI", "Ubuntu", "Cantarell", sans-serif;
    font-size: 13px;
}
QTabWidget::pane {
    border: 1px solid #334155;
    background: #1E293B;
    border-radius: 6px;
}
QTabBar::tab {
    background: #1E293B;
    color: #94A3B8;
    padding: 7px 13px;
    margin-right: 3px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    font-weight: 500;
}
QTabBar::tab:selected {
    background: #334155;
    color: #60A5FA;
    font-weight: 600;
    border: 1px solid #475569;
    border-bottom: none;
}
QTabBar::tab:hover:!selected {
    background: #283548;
}
QGroupBox {
    border: 1px solid #334155;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 8px;
    font-weight: 600;
    color: #E2E8F0;
    background: #1E293B;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
}
QPushButton {
    background-color: #1E293B;
    color: #F1F5F9;
    border: 1px solid #475569;
    border-radius: 6px;
    padding: 6px 11px;
    font-weight: 500;
}
QPushButton:hover {
    background-color: #334155;
    border-color: #64748B;
}
QPushButton:pressed {
    background-color: #475569;
}
QPushButton:disabled {
    background-color: #1E293B;
    color: #64748B;
    border-color: #334155;
}
QPushButton[primary="true"] {
    background-color: #2563EB;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
    font-weight: 600;
}
QPushButton[primary="true"]:hover {
    background-color: #3B82F6;
}
QPushButton[primary="true"]:disabled {
    background-color: #475569;
    border-color: #475569;
}
QPushButton::menu-indicator {
    image: url("__DOWN_ARROW__");
    subcontrol-origin: padding;
    subcontrol-position: right center;
    width: 9px;
    height: 9px;
    right: 4px;
}
QPushButton[iconOnly="true"]::menu-indicator {
    image: none;
    width: 0px;
}
QCheckBox::indicator, QTableWidget::indicator {
    width: 16px;
    height: 16px;
    border: 1.5px solid #94A3B8;
    border-radius: 4px;
    background-color: #0F172A;
}
QCheckBox::indicator:hover, QTableWidget::indicator:hover {
    border-color: #60A5FA;
}
QCheckBox::indicator:checked, QTableWidget::indicator:checked {
    background-color: #2563EB;
    border-color: #3B82F6;
    image: url("__CHECK_ICON__");
}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {
    background-color: #0F172A;
    color: #F1F5F9;
    border: 1px solid #475569;
    border-radius: 5px;
    padding: 5px 8px;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border-color: #60A5FA;
}
QSpinBox, QDoubleSpinBox {
    padding-right: 22px;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border;
    subcontrol-position: top right;
    width: 20px;
    border-left: 1px solid #475569;
    border-bottom: 1px solid #475569;
    border-top-right-radius: 5px;
    background: #1E293B;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border;
    subcontrol-position: bottom right;
    width: 20px;
    border-left: 1px solid #475569;
    border-bottom-right-radius: 5px;
    background: #1E293B;
}
QSpinBox::up-button:hover, QDoubleSpinBox::up-button:hover,
QSpinBox::down-button:hover, QDoubleSpinBox::down-button:hover {
    background: #334155;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow {
    image: url("__UP_ARROW__");
    width: 10px;
    height: 10px;
}
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow {
    image: url("__DOWN_ARROW__");
    width: 10px;
    height: 10px;
}
QComboBox::drop-down {
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 22px;
    border-left: 1px solid #475569;
    border-top-right-radius: 5px;
    border-bottom-right-radius: 5px;
    background: #1E293B;
}
QComboBox::down-arrow {
    image: url("__DOWN_ARROW__");
    width: 10px;
    height: 10px;
}
QTableWidget {
    background-color: #0F172A;
    alternate-background-color: #1E293B;
    color: #F1F5F9;
    gridline-color: #334155;
    border: 1px solid #334155;
    border-radius: 5px;
    selection-background-color: #1D4ED8;
    selection-color: #FFFFFF;
}
QHeaderView::section {
    background-color: #1E293B;
    color: #E2E8F0;
    padding: 6px;
    border: none;
    border-right: 1px solid #334155;
    border-bottom: 1px solid #334155;
    font-weight: 600;
}
QScrollArea {
    border: none;
    background: transparent;
}
"""


def get_stylesheet(tema: str) -> str:
    up_url, down_url, check_url = _ensure_arrow_icons(tema)
    qss = DARK_QSS if tema == "gelap" else LIGHT_QSS
    return (
        qss.replace("__UP_ARROW__", up_url)
        .replace("__DOWN_ARROW__", down_url)
        .replace("__CHECK_ICON__", check_url)
    )


def icon_color_for_theme(tema: str) -> str:
    return "#F1F5F9" if tema == "gelap" else "#1E293B"
