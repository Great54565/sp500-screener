import json
from datetime import date
from pathlib import Path

from screener.cache import Cache
from screener.config import Settings
from screener.run import run
from tests.fakes import FakeProvider, good_raw

TODAY = date(2026, 12, 1)
SETTINGS = Settings(fundamentals_per_day=10, delay_min=0, delay_max=0)


def universe(*tickers):
    return [{"t": t, "name": f"{t} Inc.", "sector": "Information Technology"} for t in tickers]


def price(p=100.0):
    return {"price": p, "date": "2026-11-30"}


def do_run(tmp_path, provider, tickers, cache=None):
    cache = cache or Cache(tmp_path / "cache")
    out = tmp_path / "site"
    code = run(provider, cache, SETTINGS, out, TODAY, universe=universe(*tickers), dr={"AAA": ["AAA80"]},
               sleep=lambda s: None)
    scores = json.loads((out / "scores.json").read_text()) if (out / "scores.json").exists() else None
    return code, scores, out


def test_run_writes_scores_json(tmp_path: Path):
    tickers = ["AAA", "BBB", "CCC"]
    p = FakeProvider(prices={t: price(90 + i * 10) for i, t in enumerate(tickers)},
                     raws={"AAA": good_raw(5.0), "BBB": good_raw(4.0), "CCC": good_raw(6.0, payer=False)})
    code, scores, out = do_run(tmp_path, p, tickers)
    assert code == 0
    assert scores["count"] == 3
    assert scores["data_as_of"] == "2026-11-30"
    rows = {r["t"]: r for r in scores["rows"]}
    assert rows["AAA"]["status"] == "ok"
    assert rows["AAA"]["dr"] == ["AAA80"]
    assert rows["CCC"]["d"] == 0.0
    assert rows["CCC"]["div_payer"] is False and rows["AAA"]["div_payer"] is True
    assert all(rows[t]["v"] is not None and rows[t]["q"] is not None for t in tickers)
    detail = json.loads((out / "stocks" / "AAA.json").read_text())
    assert detail["targets"]["mean"] == 120.0
    assert detail["reasons"]


def test_rate_limit_midrun_uses_cache(tmp_path: Path):
    tickers = ["AAA", "BBB", "CCC", "DDD"]
    cache = Cache(tmp_path / "cache")
    for t in ["BBB", "CCC"]:
        cache.put(t, good_raw(), "2026-11-20T22:30:00Z")
    p = FakeProvider(prices={t: price() for t in tickers}, raws={"AAA": good_raw(), "DDD": good_raw()},
                     rate_limit_after=1)
    code, scores, _ = do_run(tmp_path, p, tickers, cache)
    assert code == 0
    assert len(p.calls) == 1 + SETTINGS.max_rate_limit_hits
    rows = {r["t"]: r for r in scores["rows"]}
    assert rows["BBB"]["status"] == "ok" and rows["CCC"]["status"] == "ok"
    assert scores["generated_at"]


def test_no_prices_fails(tmp_path: Path):
    p = FakeProvider(prices={}, raws={"AAA": good_raw()})
    code, scores, out = do_run(tmp_path, p, ["AAA"])
    assert code == 1
    assert scores is None


def test_empty_cache_pending(tmp_path: Path):
    p = FakeProvider(prices={"AAA": price(), "BBB": price()}, raws={"AAA": good_raw()}, rate_limit_after=1)
    code, scores, _ = do_run(tmp_path, p, ["AAA", "BBB"])
    rows = {r["t"]: r for r in scores["rows"]}
    assert rows["BBB"]["status"] == "pending"
    assert (rows["BBB"]["v"], rows["BBB"]["q"], rows["BBB"]["d"]) == (None, None, None)


def test_missing_factor_incomplete(tmp_path: Path):
    weak = good_raw()
    weak["info"] = {"trailingEps": -1.0, "sector": "Technology"}
    weak["targets"] = {}
    p = FakeProvider(prices={"AAA": price(), "BBB": price()}, raws={"AAA": good_raw(), "BBB": weak})
    code, scores, _ = do_run(tmp_path, p, ["AAA", "BBB"])
    rows = {r["t"]: r for r in scores["rows"]}
    assert rows["BBB"]["v"] is None
    assert rows["BBB"]["status"] == "incomplete"


def test_json_has_no_nan(tmp_path: Path):
    raw = good_raw()
    raw["info"]["payoutRatio"] = float("nan")
    p = FakeProvider(prices={"AAA": price()}, raws={"AAA": raw})
    _, _, out = do_run(tmp_path, p, ["AAA"])
    for f in [out / "scores.json", out / "stocks" / "AAA.json"]:
        assert "NaN" not in f.read_text()


def test_degraded_fetch_keeps_cached_dividends(tmp_path: Path):
    cache = Cache(tmp_path / "cache")
    cache.put("AAA", good_raw(), "2026-11-20T22:30:00Z")
    degraded = good_raw()
    degraded["dividends"] = []
    p = FakeProvider(prices={"AAA": price()}, raws={"AAA": degraded})
    _, scores, _ = do_run(tmp_path, p, ["AAA"], cache)
    assert scores["rows"][0]["div_payer"] is True
    assert cache.get("AAA")["raw"]["dividends"]


def test_empty_fetch_does_not_overwrite_cache(tmp_path: Path):
    cache = Cache(tmp_path / "cache")
    cache.put("AAA", good_raw(), "2026-11-20T22:30:00Z")
    p = FakeProvider(prices={"AAA": price()}, raws={"AAA": {"info": {}, "targets": {}, "earnings_dates": [],
                     "dividends": [], "annual_eps": [], "annual_close": [], "next_earnings": None}})
    do_run(tmp_path, p, ["AAA"], cache)
    assert cache.get("AAA")["fetched_at"] == "2026-11-20T22:30:00Z"


def test_degraded_fetch_keeps_cached_annual_eps(tmp_path: Path):
    cache = Cache(tmp_path / "cache")
    cache.put("AAA", good_raw(), "2026-11-20T22:30:00Z")
    degraded = good_raw()
    degraded["annual_eps"] = []
    p = FakeProvider(prices={"AAA": price()}, raws={"AAA": degraded})
    _, scores, _ = do_run(tmp_path, p, ["AAA"], cache)
    assert cache.get("AAA")["raw"]["annual_eps"]
    assert scores["rows"][0]["pe_hist"] is not None


def test_stocks_missing_annual_eps_are_refetched_first(tmp_path: Path):
    cache = Cache(tmp_path / "cache")
    old_ok = good_raw()
    missing = good_raw()
    missing["annual_eps"] = []
    cache.put("AAA", old_ok, "2026-11-01T22:30:00Z")      # oldest, complete
    cache.put("BBB", missing, "2026-11-30T22:30:00Z")     # newer, but missing annual EPS
    p = FakeProvider(prices={"AAA": price(), "BBB": price()}, raws={"AAA": good_raw(), "BBB": good_raw()})
    settings = Settings(fundamentals_per_day=1, delay_min=0, delay_max=0)
    run(p, cache, settings, tmp_path / "site", TODAY, universe=universe("AAA", "BBB"), dr={}, sleep=lambda s: None)
    assert p.calls == ["BBB"]
