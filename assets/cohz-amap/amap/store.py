"""SQLite storage: found places plus the crawl queue, so runs can resume."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from .models import BBox, Cell, CellStatus, Poi

_SCHEMA = """
CREATE TABLE IF NOT EXISTS pois (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    lng REAL,
    lat REAL,
    address TEXT NOT NULL,
    typecode TEXT NOT NULL,
    adcode TEXT NOT NULL,
    raw TEXT NOT NULL,
    detail TEXT,
    detail_error TEXT
);
CREATE INDEX IF NOT EXISTS pois_without_detail ON pois (id) WHERE detail IS NULL;
CREATE TABLE IF NOT EXISTS cells (
    id INTEGER PRIMARY KEY,
    keyword TEXT NOT NULL,
    west REAL NOT NULL,
    south REAL NOT NULL,
    east REAL NOT NULL,
    north REAL NOT NULL,
    depth INTEGER NOT NULL,
    status INTEGER NOT NULL DEFAULT 0,
    total INTEGER,
    error TEXT,
    UNIQUE (keyword, west, south, east, north)
);
CREATE INDEX IF NOT EXISTS cells_queue ON cells (status, depth DESC, id);
"""

_ADD_CELL = """
INSERT OR IGNORE INTO cells (keyword, west, south, east, north, depth)
VALUES (?, ?, ?, ?, ?, ?)
"""

_SAVE_POI = """
INSERT INTO pois (id, name, lng, lat, address, typecode, adcode, raw)
VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT (id) DO UPDATE SET
    name = excluded.name, lng = excluded.lng, lat = excluded.lat,
    address = excluded.address, typecode = excluded.typecode,
    adcode = excluded.adcode, raw = excluded.raw
"""


class CrawlStore:
    """One crawl process at a time per database file."""

    def __init__(self, path: str | Path) -> None:
        self._db = sqlite3.connect(path)
        self._db.execute("PRAGMA journal_mode = WAL")
        self._db.execute("PRAGMA synchronous = NORMAL")
        self._db.executescript(_SCHEMA)

    def __enter__(self) -> CrawlStore:
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        self._db.close()

    # ------------------------------------------------------------------ queue
    def add_cells(self, keyword: str, boxes: Iterable[BBox], depth: int = 0) -> None:
        """Queue boxes; ones already known keep their status."""
        with self._db:
            self._insert_cells(keyword, boxes, depth)

    def _insert_cells(self, keyword: str, boxes: Iterable[BBox], depth: int) -> None:
        self._db.executemany(
            _ADD_CELL,
            ((keyword, b.west, b.south, b.east, b.north, depth) for b in boxes),
        )

    def requeue_unfinished(self) -> None:
        """Queue cells that an earlier run left running or failed."""
        with self._db:
            self._db.execute(
                "UPDATE cells SET status = ?, error = NULL WHERE status IN (?, ?)",
                (CellStatus.PENDING, CellStatus.RUNNING, CellStatus.FAILED),
            )

    def claim(self) -> Cell | None:
        """Take the next cell, smallest first so the queue stays short."""
        row = self._db.execute(
            "SELECT id, keyword, west, south, east, north, depth FROM cells"
            " WHERE status = ? ORDER BY depth DESC, id LIMIT 1",
            (CellStatus.PENDING,),
        ).fetchone()
        if row is None:
            return None
        with self._db:
            self._set_status(row[0], CellStatus.RUNNING)
        return Cell(id=row[0], keyword=row[1], box=BBox(*row[2:6]), depth=row[6])

    def release(self, cell: Cell) -> None:
        with self._db:
            self._set_status(cell.id, CellStatus.PENDING)

    def finish(
        self, cell: Cell, status: CellStatus, total: int, pois: Iterable[Poi]
    ) -> None:
        """Save a cell's places and its new status in one transaction."""
        with self._db:
            self._save_pois(pois)
            if status is CellStatus.SPLIT:
                self._insert_cells(cell.keyword, cell.box.split(), cell.depth + 1)
            self._set_status(cell.id, status, total)

    def fail(self, cell: Cell, error: str) -> None:
        with self._db:
            self._set_status(cell.id, CellStatus.FAILED, error=error)

    def _set_status(
        self,
        cell_id: int,
        status: CellStatus,
        total: int | None = None,
        error: str | None = None,
    ) -> None:
        self._db.execute(
            "UPDATE cells SET status = ?, total = ?, error = ? WHERE id = ?",
            (status, total, error, cell_id),
        )

    # ----------------------------------------------------------------- places
    def _save_pois(self, pois: Iterable[Poi]) -> None:
        self._db.executemany(
            _SAVE_POI,
            (
                (
                    p.id,
                    p.name,
                    p.location.lng if p.location else None,
                    p.location.lat if p.location else None,
                    p.address,
                    p.typecode,
                    p.adcode,
                    json.dumps(p.raw, ensure_ascii=False),
                )
                for p in pois
            ),
        )

    def ids_without_detail(self, after: str = "", limit: int = 500) -> list[str]:
        rows = self._db.execute(
            "SELECT id FROM pois WHERE detail IS NULL AND id > ? ORDER BY id LIMIT ?",
            (after, limit),
        )
        return [row[0] for row in rows]

    def save_detail(self, poi_id: str, detail: dict[str, Any]) -> None:
        with self._db:
            self._db.execute(
                "UPDATE pois SET detail = ?, detail_error = NULL WHERE id = ?",
                (json.dumps(detail, ensure_ascii=False), poi_id),
            )

    def fail_detail(self, poi_id: str, error: str) -> None:
        with self._db:
            self._db.execute(
                "UPDATE pois SET detail_error = ? WHERE id = ?", (error, poi_id)
            )

    # ------------------------------------------------------------------ stats
    def count_pois(self) -> int:
        return self._db.execute("SELECT COUNT(*) FROM pois").fetchone()[0]

    def count_cells(self) -> dict[CellStatus, int]:
        rows = self._db.execute("SELECT status, COUNT(*) FROM cells GROUP BY status")
        return {CellStatus(status): count for status, count in rows}
