from datetime import date
from pathlib import Path

from screener.cache import Cache
from screener.config import load_settings
from screener.scheduler import pick_batch
from screener.universe import fetch_sp500, load_dr_list, parse_sp500_table, to_yahoo_symbol

HTML = """<table id="constituents"><thead><tr><th>Symbol</th><th>Security</th><th>GICS Sector</th></tr></thead>
<tbody><tr><td>AAPL</td><td>Apple Inc.</td><td>Information Technology</td></tr>
<tr><td>BRK.B</td><td>Berkshire Hathaway</td><td>Financials</td></tr>
<tr><td>JNJ</td><td>Johnson &amp; Johnson</td><td>Health Care</td></tr></tbody></table>"""


def test_to_yahoo_symbol():
    assert to_yahoo_symbol("BRK.B") == "BRK-B"
    assert to_yahoo_symbol(" aapl ") == "AAPL"


def test_parse_sp500_table():
    rows = parse_sp500_table(HTML)
    assert [r["t"] for r in rows] == ["AAPL", "BRK-B", "JNJ"]
    assert rows[2] == {"t": "JNJ", "name": "Johnson & Johnson", "sector": "Health Care"}


def test_fetch_sp500_falls_back_to_cache(tmp_path: Path):
    cache = Cache(tmp_path)
    rows = fetch_sp500(cache, date(2026, 12, 1), fetch_html=lambda: HTML, min_rows=1)
    assert len(rows) == 3

    def boom():
        raise OSError("offline")

    assert fetch_sp500(cache, date(2026, 12, 20), fetch_html=boom, min_rows=1) == rows


def test_fetch_sp500_reuses_fresh_list(tmp_path: Path):
    cache = Cache(tmp_path)
    fetch_sp500(cache, date(2026, 12, 1), fetch_html=lambda: HTML, min_rows=1)
    calls = []
    fetch_sp500(cache, date(2026, 12, 5), fetch_html=lambda: calls.append(1) or HTML, min_rows=1)
    assert calls == []


def test_load_dr_list(tmp_path: Path):
    p = tmp_path / "dr.csv"
    p.write_text("ticker,dr_symbols\nGOOGL,GOOGL80;GOOGL01\nAAPL,AAPL80\n", encoding="utf-8")
    assert load_dr_list(p) == {"GOOGL": ["GOOGL80", "GOOGL01"], "AAPL": ["AAPL80"]}
    assert load_dr_list(tmp_path / "missing.csv") == {}


def test_cache_roundtrip(tmp_path: Path):
    cache = Cache(tmp_path)
    assert cache.get("AAPL") is None
    cache.put("AAPL", {"info": {"a": 1}}, "2026-12-01T22:30:00Z")
    assert cache.get("AAPL") == {"fetched_at": "2026-12-01T22:30:00Z", "raw": {"info": {"a": 1}}}
    cache.put_meta("prices", {"AAPL": 1})
    assert cache.get_meta("prices") == {"AAPL": 1}
    assert cache.get_meta("nope") is None


def test_pick_batch_order():
    universe = ["A", "B", "C", "D", "E"]
    last = {"A": "2026-11-20", "B": None, "C": "2026-11-10", "D": "2026-11-30"}
    assert pick_batch(universe, last, {"D"}, 3) == ["D", "B", "E"]
    assert pick_batch(universe, last, set(), 5) == ["B", "E", "C", "A", "D"]


def test_pick_batch_removed_tickers_ignored():
    assert pick_batch(["A"], {"A": "2026-11-01", "GONE": None}, {"GONE"}, 5) == ["A"]


def test_load_settings_defaults():
    s = load_settings("config/settings.yaml")
    assert s.fundamentals_per_day == 100
    assert (s.delay_min, s.delay_max) == (2, 4)
