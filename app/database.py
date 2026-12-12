import shutil
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from app.calculator import (
    KOMPONEN_DEFAULT,
    PREDIKAT_DEFAULT,
    Komponen,
    Predikat,
    komponen_untuk_mapel,
    validasi_komponen,
)
from app.settings import PENGATURAN_DEFAULT, get_default_db_path

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS tahun_ajaran (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama TEXT NOT NULL,
    semester INTEGER NOT NULL CHECK (semester IN (1, 2)),
    aktif INTEGER DEFAULT 0,
    terkunci INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS kelas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama TEXT NOT NULL,
    wali_kelas TEXT DEFAULT '',
    tahun_ajaran_id INTEGER REFERENCES tahun_ajaran(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS siswa (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nis TEXT DEFAULT '',
    nisn TEXT DEFAULT '',
    nama TEXT NOT NULL,
    jenis_kelamin TEXT CHECK (jenis_kelamin IN ('L','P')),
    kelas_id INTEGER REFERENCES kelas(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS mapel (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nama TEXT NOT NULL,
    kkm INTEGER DEFAULT 70,
    urutan INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS komponen (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tahun_ajaran_id INTEGER NOT NULL REFERENCES tahun_ajaran(id) ON DELETE CASCADE,
    mapel_id INTEGER REFERENCES mapel(id) ON DELETE CASCADE,
    kode TEXT NOT NULL,
    nama TEXT NOT NULL,
    bobot REAL NOT NULL CHECK (bobot > 0 AND bobot <= 100),
    metode TEXT NOT NULL DEFAULT 'RATA2'
        CHECK (metode IN ('RATA2','TERTINGGI','TERENDAH')),
    wajib INTEGER NOT NULL DEFAULT 1,
    aktif INTEGER NOT NULL DEFAULT 1,
    urutan INTEGER NOT NULL DEFAULT 0
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_komponen
    ON komponen(tahun_ajaran_id, COALESCE(mapel_id, 0), kode);

CREATE TABLE IF NOT EXISTS predikat (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    batas_min REAL NOT NULL,
    huruf TEXT NOT NULL,
    keterangan TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS nilai (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    siswa_id INTEGER NOT NULL REFERENCES siswa(id) ON DELETE CASCADE,
    mapel_id INTEGER NOT NULL REFERENCES mapel(id) ON DELETE CASCADE,
    tahun_ajaran_id INTEGER NOT NULL REFERENCES tahun_ajaran(id) ON DELETE CASCADE,
    komponen_id INTEGER NOT NULL REFERENCES komponen(id),
    label TEXT DEFAULT '',
    nilai REAL NOT NULL CHECK (nilai BETWEEN 0 AND 100),
    keterangan TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS pengaturan (
    kunci TEXT PRIMARY KEY,
    nilai TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_nilai_siswa
    ON nilai(siswa_id, mapel_id, tahun_ajaran_id);
"""


class Database:
    def __init__(self, db_path: str | Path | None = None):
        self.db_path = Path(db_path) if db_path else get_default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        with self.connect() as conn:
            conn.executescript(SCHEMA_SQL)
            self._seed_defaults(conn)

    def _seed_defaults(self, conn: sqlite3.Connection) -> None:
        # Pengaturan default
        for kunci, nilai in PENGATURAN_DEFAULT.items():
            conn.execute(
                "INSERT OR IGNORE INTO pengaturan (kunci, nilai) VALUES (?, ?)",
                (kunci, nilai),
            )

        # Predikat default
        count_pred = conn.execute("SELECT COUNT(*) FROM predikat").fetchone()[0]
        if count_pred == 0:
            for p in PREDIKAT_DEFAULT:
                conn.execute(
                    "INSERT INTO predikat (batas_min, huruf, keterangan) VALUES (?, ?, ?)",
                    (p.batas_min, p.huruf, p.keterangan),
                )

        # Tahun ajaran default jika kosong
        count_ta = conn.execute("SELECT COUNT(*) FROM tahun_ajaran").fetchone()[0]
        if count_ta == 0:
            cur = conn.execute(
                "INSERT INTO tahun_ajaran (nama, semester, aktif, terkunci) VALUES (?, ?, 1, 0)",
                ("2026/2027", 1),
            )
            ta_id = cur.lastrowid
            for idx, k in enumerate(KOMPONEN_DEFAULT):
                conn.execute(
                    """
                    INSERT INTO komponen
                        (tahun_ajaran_id, mapel_id, kode, nama, bobot, metode, wajib, aktif, urutan)
                    VALUES (?, NULL, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (ta_id, k.kode, k.nama, k.bobot, k.metode, int(k.wajib), idx),
                )

    # ------------------------------------------------------------------
    # Backup & Restore
    # ------------------------------------------------------------------
    def backup(self, dest_path: str | Path) -> Path:
        dest = Path(dest_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as src:
            with sqlite3.connect(dest) as dst:
                src.backup(dst)
        return dest

    def restore(self, src_path: str | Path) -> None:
        src = Path(src_path)
        if not src.exists():
            raise FileNotFoundError(f"File backup tidak ditemukan: {src}")
        # Validasi bahwa file adalah SQLite yang valid
        with sqlite3.connect(src) as check:
            tables = {
                r[0]
                for r in check.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            required = {"tahun_ajaran", "kelas", "siswa", "mapel", "komponen", "nilai"}
            if not required.issubset(tables):
                raise ValueError("File backup tidak valid atau bukan database RaportKu.")
        shutil.copy2(src, self.db_path)

    # ------------------------------------------------------------------
    # Pengaturan
    # ------------------------------------------------------------------
    def get_pengaturan(self, kunci: str, default: str = "") -> str:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT nilai FROM pengaturan WHERE kunci = ?", (kunci,)
            ).fetchone()
            return row["nilai"] if row else default

    def get_all_pengaturan(self) -> dict[str, str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT kunci, nilai FROM pengaturan").fetchall()
            return {r["kunci"]: r["nilai"] for r in rows}

    def set_pengaturan(self, kunci: str, nilai: str) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO pengaturan (kunci, nilai) VALUES (?, ?)
                ON CONFLICT(kunci) DO UPDATE SET nilai = excluded.nilai
                """,
                (kunci, str(nilai)),
            )

    # ------------------------------------------------------------------
    # Tahun Ajaran
    # ------------------------------------------------------------------
    def list_tahun_ajaran(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM tahun_ajaran ORDER BY nama DESC, semester DESC"
            ).fetchall()
            return [dict(r) for r in rows]

    def get_tahun_ajaran_aktif(self) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM tahun_ajaran WHERE aktif = 1 LIMIT 1"
            ).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT * FROM tahun_ajaran ORDER BY id DESC LIMIT 1"
                ).fetchone()
            return dict(row) if row else None

    def get_tahun_ajaran(self, ta_id: int) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM tahun_ajaran WHERE id = ?", (ta_id,)
            ).fetchone()
            return dict(row) if row else None

    def add_tahun_ajaran(
        self, nama: str, semester: int, aktif: bool = False, salin_default: bool = True
    ) -> int:
        with self.connect() as conn:
            if aktif:
                conn.execute("UPDATE tahun_ajaran SET aktif = 0")
            cur = conn.execute(
                "INSERT INTO tahun_ajaran (nama, semester, aktif, terkunci) VALUES (?, ?, ?, 0)",
                (nama.strip(), int(semester), int(aktif)),
            )
            ta_id = cur.lastrowid
            if salin_default:
                for idx, k in enumerate(KOMPONEN_DEFAULT):
                    conn.execute(
                        """
                        INSERT INTO komponen
                            (tahun_ajaran_id, mapel_id, kode, nama, bobot, metode, wajib, aktif, urutan)
                        VALUES (?, NULL, ?, ?, ?, ?, ?, 1, ?)
                        """,
                        (ta_id, k.kode, k.nama, k.bobot, k.metode, int(k.wajib), idx),
                    )
            return ta_id

    def set_tahun_ajaran_aktif(self, ta_id: int) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE tahun_ajaran SET aktif = 0")
            conn.execute("UPDATE tahun_ajaran SET aktif = 1 WHERE id = ?", (ta_id,))

    def update_tahun_ajaran(self, ta_id: int, nama: str, semester: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE tahun_ajaran SET nama = ?, semester = ? WHERE id = ?",
                (nama.strip(), int(semester), ta_id),
            )

    def delete_tahun_ajaran(self, ta_id: int) -> None:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM tahun_ajaran").fetchone()[0]
            if total <= 1:
                raise ValueError(
                    "Minimal harus ada 1 tahun ajaran/semester. Tambahkan semester lain sebelum menghapus ini."
                )
            row = conn.execute(
                "SELECT aktif FROM tahun_ajaran WHERE id = ?", (ta_id,)
            ).fetchone()
            conn.execute("DELETE FROM tahun_ajaran WHERE id = ?", (ta_id,))
            if row and row["aktif"]:
                first = conn.execute(
                    "SELECT id FROM tahun_ajaran ORDER BY id DESC LIMIT 1"
                ).fetchone()
                if first:
                    conn.execute(
                        "UPDATE tahun_ajaran SET aktif = 1 WHERE id = ?", (first["id"],)
                    )

    def set_tahun_ajaran_terkunci(self, ta_id: int, terkunci: bool) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE tahun_ajaran SET terkunci = ? WHERE id = ?",
                (int(terkunci), ta_id),
            )

    def is_tahun_ajaran_terkunci(self, ta_id: int) -> bool:
        ta = self.get_tahun_ajaran(ta_id)
        return bool(ta and ta["terkunci"])

    def _cek_tidak_terkunci(self, ta_id: int) -> None:
        if self.is_tahun_ajaran_terkunci(ta_id):
            raise PermissionError(
                "Semester ini sudah dikunci. Buka kunci di Pengaturan untuk mengubah data."
            )

    # ------------------------------------------------------------------
    # Kelas
    # ------------------------------------------------------------------
    def list_kelas(self, tahun_ajaran_id: int | None = None) -> list[dict]:
        with self.connect() as conn:
            if tahun_ajaran_id is not None:
                rows = conn.execute(
                    "SELECT * FROM kelas WHERE tahun_ajaran_id = ? ORDER BY nama",
                    (tahun_ajaran_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM kelas ORDER BY nama").fetchall()
            return [dict(r) for r in rows]

    def add_kelas(self, nama: str, wali_kelas: str, tahun_ajaran_id: int) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO kelas (nama, wali_kelas, tahun_ajaran_id) VALUES (?, ?, ?)",
                (nama.strip(), wali_kelas.strip(), tahun_ajaran_id),
            )
            return cur.lastrowid

    def update_kelas(self, kelas_id: int, nama: str, wali_kelas: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE kelas SET nama = ?, wali_kelas = ? WHERE id = ?",
                (nama.strip(), wali_kelas.strip(), kelas_id),
            )

    def delete_kelas(self, kelas_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM kelas WHERE id = ?", (kelas_id,))

    # ------------------------------------------------------------------
    # Siswa
    # ------------------------------------------------------------------
    def list_siswa(self, kelas_id: int | None = None) -> list[dict]:
        with self.connect() as conn:
            if kelas_id is not None:
                rows = conn.execute(
                    """
                    SELECT s.*, COALESCE(k.nama, '') AS nama_kelas
                    FROM siswa s
                    LEFT JOIN kelas k ON k.id = s.kelas_id
                    WHERE s.kelas_id = ?
                    ORDER BY s.nama
                    """,
                    (kelas_id,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT s.*, COALESCE(k.nama, '') AS nama_kelas
                    FROM siswa s
                    LEFT JOIN kelas k ON k.id = s.kelas_id
                    ORDER BY k.nama, s.nama
                    """
                ).fetchall()
            return [dict(r) for r in rows]

    def get_siswa_by_nis(self, nis: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM siswa WHERE nis = ?", (nis.strip(),)
            ).fetchone()
            return dict(row) if row else None

    def get_siswa_by_nama(self, kelas_id: int, nama: str) -> dict | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM siswa WHERE kelas_id = ? AND LOWER(TRIM(nama)) = LOWER(TRIM(?)) LIMIT 1",
                (kelas_id, nama),
            ).fetchone()
            return dict(row) if row else None

    def add_siswa(
        self,
        nis: str = "",
        nisn: str = "",
        nama: str = "",
        jenis_kelamin: str = "L",
        kelas_id: int | None = None,
    ) -> int:
        nis_val = nis.strip() if nis and nis.strip() else f"S-{uuid.uuid4().hex[:8]}"
        with self.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO siswa (nis, nisn, nama, jenis_kelamin, kelas_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                (nis_val, nisn.strip(), nama.strip(), jenis_kelamin, kelas_id),
            )
            return cur.lastrowid

    def update_siswa(
        self,
        siswa_id: int,
        nis: str,
        nisn: str,
        nama: str,
        jenis_kelamin: str,
        kelas_id: int | None,
    ) -> None:
        nis_val = nis.strip() if nis and nis.strip() else f"S-{uuid.uuid4().hex[:8]}"
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE siswa
                SET nis = ?, nisn = ?, nama = ?, jenis_kelamin = ?, kelas_id = ?
                WHERE id = ?
                """,
                (nis_val, nisn.strip(), nama.strip(), jenis_kelamin, kelas_id, siswa_id),
            )

    def delete_siswa(self, siswa_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM siswa WHERE id = ?", (siswa_id,))

    def delete_siswa_massal(self, siswa_ids: list[int]) -> int:
        if not siswa_ids:
            return 0
        placeholders = ",".join("?" for _ in siswa_ids)
        with self.connect() as conn:
            cur = conn.execute(
                f"DELETE FROM siswa WHERE id IN ({placeholders})", siswa_ids
            )
            return cur.rowcount

    def rename_siswa(self, siswa_id: int, nama_baru: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE siswa SET nama = ? WHERE id = ?",
                (nama_baru.strip(), siswa_id),
            )

    # ------------------------------------------------------------------
    # Mata Pelajaran
    # ------------------------------------------------------------------
    def list_mapel(self) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM mapel ORDER BY urutan, nama"
            ).fetchall()
            return [dict(r) for r in rows]

    def add_mapel(self, nama: str, kkm: int = 70, urutan: int = 0) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "INSERT INTO mapel (nama, kkm, urutan) VALUES (?, ?, ?)",
                (nama.strip(), int(kkm), int(urutan)),
            )
            return cur.lastrowid

    def update_mapel(self, mapel_id: int, nama: str, kkm: int, urutan: int) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE mapel SET nama = ?, kkm = ?, urutan = ? WHERE id = ?",
                (nama.strip(), int(kkm), int(urutan), mapel_id),
            )

    def delete_mapel(self, mapel_id: int) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM mapel WHERE id = ?", (mapel_id,))

    # ------------------------------------------------------------------
    # Komponen Nilai Kustom
    # ------------------------------------------------------------------
    def list_komponen(
        self,
        tahun_ajaran_id: int,
        mapel_id: int | None = None,
        hanya_aktif: bool = True,
        semua_lingkup: bool = False,
    ) -> list[dict]:
        """
        Jika semua_lingkup=True: kembalikan semua komponen di semester itu.
        Jika semua_lingkup=False: kembalikan komponen untuk mapel_id tertentu
        (atau mapel_id IS NULL jika mapel_id=None).
        """
        with self.connect() as conn:
            clauses = ["tahun_ajaran_id = ?"]
            params: list[Any] = [tahun_ajaran_id]
            if not semua_lingkup:
                if mapel_id is None:
                    clauses.append("mapel_id IS NULL")
                else:
                    clauses.append("mapel_id = ?")
                    params.append(mapel_id)
            if hanya_aktif:
                clauses.append("aktif = 1")
            sql = f"SELECT * FROM komponen WHERE {' AND '.join(clauses)} ORDER BY urutan, id"
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]

    def get_komponen_efektif(self, tahun_ajaran_id: int, mapel_id: int) -> list[dict]:
        """Mengembalikan set komponen aktif yang berlaku untuk mapel tertentu."""
        semua = self.list_komponen(
            tahun_ajaran_id, hanya_aktif=True, semua_lingkup=True
        )
        return komponen_untuk_mapel(semua, mapel_id)

    def count_nilai_komponen(self, komponen_id: int) -> int:
        with self.connect() as conn:
            return conn.execute(
                "SELECT COUNT(*) FROM nilai WHERE komponen_id = ?", (komponen_id,)
            ).fetchone()[0]

    def save_komponen_set(
        self,
        tahun_ajaran_id: int,
        mapel_id: int | None,
        items: list[dict],
    ) -> None:
        """
        Menyimpan daftar komponen untuk (tahun_ajaran_id, mapel_id).
        items: list of dict {id?, kode, nama, bobot, metode, wajib, aktif, urutan}
        Aturan:
        - Semester tidak boleh terkunci.
        - Komponen aktif harus valid (total bobot = 100%, kode unik, min 1 aktif).
        - Komponen lama yang dihapus dari daftar akan dihapus permanen bila belum punya nilai,
          atau dinonaktifkan (aktif=0) bila sudah punya nilai.
        """
        self._cek_tidak_terkunci(tahun_ajaran_id)

        aktif_items = [it for it in items if it.get("aktif", True)]
        if not aktif_items:
            # Jika mapel khusus dikosongkan total (hapus semua override), boleh jika tidak ada item aktif
            # dan mapel_id is not None -> berarti kembali pakai komponen umum.
            if mapel_id is None:
                raise ValueError("Minimal harus ada satu komponen aktif untuk set umum.")
        else:
            komp_objs = [
                Komponen(
                    kode=str(it["kode"]).strip().upper(),
                    nama=str(it["nama"]).strip(),
                    bobot=float(it["bobot"]),
                    metode=str(it.get("metode", "RATA2")),
                    wajib=bool(it.get("wajib", True)),
                )
                for it in aktif_items
            ]
            validasi_komponen(komp_objs)

        with self.connect() as conn:
            if mapel_id is None:
                existing_rows = conn.execute(
                    "SELECT * FROM komponen WHERE tahun_ajaran_id = ? AND mapel_id IS NULL",
                    (tahun_ajaran_id,),
                ).fetchall()
            else:
                existing_rows = conn.execute(
                    "SELECT * FROM komponen WHERE tahun_ajaran_id = ? AND mapel_id = ?",
                    (tahun_ajaran_id, mapel_id),
                ).fetchall()
            existing_by_id = {r["id"]: dict(r) for r in existing_rows}

            kept_ids = set()
            for idx, it in enumerate(items):
                kid = it.get("id")
                kode = str(it["kode"]).strip().upper()
                nama = str(it["nama"]).strip()
                bobot = float(it["bobot"])
                metode = str(it.get("metode", "RATA2"))
                wajib = int(bool(it.get("wajib", True)))
                aktif = int(bool(it.get("aktif", True)))
                urutan = int(it.get("urutan", idx))

                if kid and kid in existing_by_id:
                    kept_ids.add(kid)
                    conn.execute(
                        """
                        UPDATE komponen
                        SET kode = ?, nama = ?, bobot = ?, metode = ?,
                            wajib = ?, aktif = ?, urutan = ?
                        WHERE id = ?
                        """,
                        (kode, nama, bobot, metode, wajib, aktif, urutan, kid),
                    )
                else:
                    cur = conn.execute(
                        """
                        INSERT INTO komponen
                            (tahun_ajaran_id, mapel_id, kode, nama, bobot, metode, wajib, aktif, urutan)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            tahun_ajaran_id,
                            mapel_id,
                            kode,
                            nama,
                            bobot,
                            metode,
                            wajib,
                            aktif,
                            urutan,
                        ),
                    )
                    kept_ids.add(cur.lastrowid)

            # Tangani komponen lama yang tidak ada di daftar baru
            for old_id in existing_by_id:
                if old_id not in kept_ids:
                    cnt = conn.execute(
                        "SELECT COUNT(*) FROM nilai WHERE komponen_id = ?", (old_id,)
                    ).fetchone()[0]
                    if cnt > 0:
                        conn.execute(
                            "UPDATE komponen SET aktif = 0 WHERE id = ?", (old_id,)
                        )
                    else:
                        conn.execute("DELETE FROM komponen WHERE id = ?", (old_id,))

    def salin_komponen_dari_semester(
        self, sumber_ta_id: int, target_ta_id: int
    ) -> int:
        """Menyalin semua komponen aktif dari semester sumber ke semester target."""
        self._cek_tidak_terkunci(target_ta_id)
        sumber = self.list_komponen(sumber_ta_id, hanya_aktif=True, semua_lingkup=True)
        if not sumber:
            return 0
        with self.connect() as conn:
            # Nonaktifkan/hapus komponen lama di target yang belum punya nilai
            existing = conn.execute(
                "SELECT id FROM komponen WHERE tahun_ajaran_id = ?", (target_ta_id,)
            ).fetchall()
            for r in existing:
                cnt = conn.execute(
                    "SELECT COUNT(*) FROM nilai WHERE komponen_id = ?", (r["id"],)
                ).fetchone()[0]
                if cnt > 0:
                    conn.execute("UPDATE komponen SET aktif = 0 WHERE id = ?", (r["id"],))
                else:
                    conn.execute("DELETE FROM komponen WHERE id = ?", (r["id"],))

            copied = 0
            for k in sumber:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO komponen
                        (tahun_ajaran_id, mapel_id, kode, nama, bobot, metode, wajib, aktif, urutan)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        target_ta_id,
                        k["mapel_id"],
                        k["kode"],
                        k["nama"],
                        k["bobot"],
                        k["metode"],
                        k["wajib"],
                        k["urutan"],
                    ),
                )
                copied += 1
            return copied

    # ------------------------------------------------------------------
    # Predikat
    # ------------------------------------------------------------------
    def list_predikat(self) -> list[Predikat]:
        with self.connect() as conn:
            rows = conn.execute(
                "SELECT * FROM predikat ORDER BY batas_min DESC"
            ).fetchall()
            return [
                Predikat(r["batas_min"], r["huruf"], r["keterangan"] or "")
                for r in rows
            ]

    def save_predikat(self, daftar: list[Predikat]) -> None:
        if not daftar:
            raise ValueError("Minimal harus ada satu predikat.")
        with self.connect() as conn:
            conn.execute("DELETE FROM predikat")
            for p in daftar:
                conn.execute(
                    "INSERT INTO predikat (batas_min, huruf, keterangan) VALUES (?, ?, ?)",
                    (float(p.batas_min), p.huruf.strip(), p.keterangan.strip()),
                )

    # ------------------------------------------------------------------
    # Nilai
    # ------------------------------------------------------------------
    def get_nilai_mapel(
        self, tahun_ajaran_id: int, kelas_id: int, mapel_id: int
    ) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT n.*, k.kode AS komponen_kode
                FROM nilai n
                JOIN siswa s ON s.id = n.siswa_id
                JOIN komponen k ON k.id = n.komponen_id
                WHERE n.tahun_ajaran_id = ? AND s.kelas_id = ? AND n.mapel_id = ?
                ORDER BY n.siswa_id, n.komponen_id, n.id
                """,
                (tahun_ajaran_id, kelas_id, mapel_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_nilai_siswa_semester(
        self, tahun_ajaran_id: int, siswa_id: int
    ) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT n.*, k.kode AS komponen_kode
                FROM nilai n
                JOIN komponen k ON k.id = n.komponen_id
                WHERE n.tahun_ajaran_id = ? AND n.siswa_id = ?
                ORDER BY n.mapel_id, n.komponen_id, n.id
                """,
                (tahun_ajaran_id, siswa_id),
            ).fetchall()
            return [dict(r) for r in rows]

    def upsert_nilai(
        self,
        siswa_id: int,
        mapel_id: int,
        tahun_ajaran_id: int,
        komponen_id: int,
        label: str,
        nilai: float | None,
        keterangan: str = "",
    ) -> None:
        """
        Menyimpan atau memperbarui satu isian nilai berdasarkan (siswa, mapel, ta, komponen, label).
        Jika nilai is None, menghapus isian tersebut (kosong != 0).
        """
        self._cek_tidak_terkunci(tahun_ajaran_id)
        if nilai is not None and (nilai < 0 or nilai > 100):
            raise ValueError("Nilai harus di antara 0 dan 100")

        with self.connect() as conn:
            existing = conn.execute(
                """
                SELECT id FROM nilai
                WHERE siswa_id = ? AND mapel_id = ? AND tahun_ajaran_id = ?
                  AND komponen_id = ? AND label = ?
                """,
                (siswa_id, mapel_id, tahun_ajaran_id, komponen_id, label),
            ).fetchone()

            if nilai is None:
                if existing:
                    conn.execute("DELETE FROM nilai WHERE id = ?", (existing["id"],))
                return

            if existing:
                conn.execute(
                    "UPDATE nilai SET nilai = ?, keterangan = ? WHERE id = ?",
                    (float(nilai), keterangan, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO nilai
                        (siswa_id, mapel_id, tahun_ajaran_id, komponen_id, label, nilai, keterangan)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        siswa_id,
                        mapel_id,
                        tahun_ajaran_id,
                        komponen_id,
                        label,
                        float(nilai),
                        keterangan,
                    ),
                )

    def delete_nilai_kolom(
        self,
        tahun_ajaran_id: int,
        kelas_id: int,
        mapel_id: int,
        komponen_id: int,
        label: str,
    ) -> int:
        """Menghapus seluruh nilai pada satu kolom (label) untuk kelas & mapel tertentu."""
        self._cek_tidak_terkunci(tahun_ajaran_id)
        with self.connect() as conn:
            cur = conn.execute(
                """
                DELETE FROM nilai
                WHERE tahun_ajaran_id = ? AND mapel_id = ?
                  AND komponen_id = ? AND label = ?
                  AND siswa_id IN (SELECT id FROM siswa WHERE kelas_id = ?)
                """,
                (tahun_ajaran_id, mapel_id, komponen_id, label, kelas_id),
            )
            return cur.rowcount


def init_db(db_path: str | Path | None = None) -> Database:
    return Database(db_path)
