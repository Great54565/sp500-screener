"""The S&P 500 list (from Wikipedia, refreshed weekly) and the Thai DR list."""
from __future__ import annotations

import csv
import urllib.request
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from typing import Callable

import pandas as pd

from screener.cache import Cache

WIKI_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
REFRESH_DAYS = 7


def to_yahoo_symbol(symbol: str) -> str:
    return symbol.strip().upper().replace(".", "-")


def parse_sp500_table(html: str) -> list[dict]:
    table = pd.read_html(StringIO(html), attrs={"id": "constituents"})[0]
    return [
        {"t": to_yahoo_symbol(str(r["Symbol"])), "name": str(r["Security"]), "sector": str(r["GICS Sector"])}
        for _, r in table.iterrows()
    ]


def _download_wiki() -> str:
    req = urllib.request.Request(WIKI_URL, headers={"User-Agent": "sp500-screener/1.0 (personal use)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def fetch_sp500(cache: Cache, today: date, fetch_html: Callable[[], str] = _download_wiki,
                min_rows: int = 400) -> list[dict]:
    """Current constituents; re-downloads at most weekly and falls back to the cached list on error.

    A parse that yields fewer than min_rows rows counts as an error, so a broken page
    never shrinks the universe.
    """
    cached = cache.get_meta("universe")
    if cached and date.fromisoformat(cached["fetched"]) > today - timedelta(days=REFRESH_DAYS):
        return cached["rows"]
    try:
        rows = parse_sp500_table(fetch_html())
        if len(rows) < min_rows:
            raise ValueError(f"only {len(rows)} rows parsed")
    except Exception as e:
        if not cached:
            raise
        print(f"warning: S&P 500 list refresh failed ({e}); using cached list")
        return cached["rows"]
    cache.put_meta("universe", {"fetched": today.isoformat(), "rows": rows})
    return rows


def load_dr_list(path: Path | str) -> dict[str, list[str]]:
    path = Path(path)
    if not path.exists():
        return {}
    out: dict[str, list[str]] = {}
    with path.open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            t = to_yahoo_symbol(row.get("ticker") or "")
            drs = [s.strip() for s in (row.get("dr_symbols") or "").split(";") if s.strip()]
            if t and drs:
                out[t] = drs
    return out
