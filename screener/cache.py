"""Per-stock JSON cache kept in the private data repo (spec §4)."""
from __future__ import annotations

import json
from pathlib import Path


class Cache:
    def __init__(self, root: Path):
        self.root = Path(root)

    def _fund(self, ticker: str) -> Path:
        return self.root / "fundamentals" / f"{ticker}.json"

    def _meta(self, name: str) -> Path:
        return self.root / "meta" / f"{name}.json"

    @staticmethod
    def _read(path: Path):
        if not path.exists():
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def _write(path: Path, obj) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, sort_keys=True), encoding="utf-8")

    def get(self, ticker: str) -> dict | None:
        return self._read(self._fund(ticker))

    def put(self, ticker: str, raw: dict, fetched_at: str) -> None:
        self._write(self._fund(ticker), {"fetched_at": fetched_at, "raw": raw})

    def get_meta(self, name: str):
        return self._read(self._meta(name))

    def put_meta(self, name: str, obj) -> None:
        self._write(self._meta(name), obj)
