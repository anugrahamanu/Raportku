import json
import re
import urllib.request
from dataclasses import dataclass

from PySide6.QtCore import QThread, Signal

from app.settings import APP_VERSION


@dataclass(frozen=True)
class UpdateInfo:
    version: str
    url: str
    notes: str = ""


def parse_version(v: str) -> tuple[int, ...]:
    nums = re.findall(r"\d+", str(v))
    return tuple(int(n) for n in nums) if nums else (0,)


def is_newer_version(latest: str, current: str = APP_VERSION) -> bool:
    return parse_version(latest) > parse_version(current)


def check_for_update(
    url: str, current_version: str = APP_VERSION, timeout: float = 4.0
) -> UpdateInfo | None:
    """
    Mengecek file version.json di URL yang diberikan.
    Aman saat offline: mengembalikan None bila gagal koneksi atau sudah versi terbaru.
    """
    if not url or not url.strip().startswith(("http://", "https://")):
        return None
    try:
        req = urllib.request.Request(
            url.strip(), headers={"User-Agent": f"RaportKu/{current_version}"}
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        latest = str(data.get("version", "")).strip()
        dl_url = str(data.get("url", "")).strip()
        notes = str(data.get("notes", "")).strip()
        if latest and dl_url and is_newer_version(latest, current_version):
            return UpdateInfo(version=latest, url=dl_url, notes=notes)
    except Exception:
        return None
    return None


class UpdateCheckThread(QThread):
    update_available = Signal(object)  # emits UpdateInfo

    def __init__(self, url: str, current_version: str = APP_VERSION, parent=None):
        super().__init__(parent)
        self.url = url
        self.current_version = current_version

    def run(self) -> None:
        info = check_for_update(self.url, self.current_version)
        if info is not None:
            self.update_available.emit(info)
