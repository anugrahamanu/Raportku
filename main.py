import sys
from pathlib import Path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from app.database import init_db
from app.ui.main_window import MainWindow


def _resource_path(rel_path: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / rel_path


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("RaportKu")
    app.setOrganizationName("RaportKu")

    icon_path = _resource_path("resources/icons/app.png")
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))

    db = init_db()
    window = MainWindow(db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
