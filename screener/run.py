"""Daily pipeline: prices for all, fundamentals for today's batch, scores, site JSON.

Usage (GitHub Actions): python -m screener.run
"""
from __future__ import annotations

import random
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

from screener.cache import Cache
from screener.config import Settings, load_settings
from screener.extract import extract_metrics
from screener.provider import Provider, RateLimited
from screener.scheduler import pick_batch
from screener.scoring import score_all
from screener.site_data import build_site_data
from screener.universe import fetch_sp500, load_dr_list


def _recent_reporters(cache: Cache, tickers: list[str], today: date, days: int) -> set[str]:
    since = (today - timedelta(days=days)).isoformat()
    out = set()
    for t in tickers:
        entry = cache.get(t)
        nxt = entry and entry["raw"].get("next_earnings")
        if nxt and since <= nxt <= today.isoformat():
            out.add(t)
    return out


def _looks_empty(raw: dict) -> bool:
    info = raw.get("info") or {}
    return not (info.get("longName") or info.get("shortName") or info.get("sector")) \
        and not raw.get("earnings_dates") and not raw.get("annual_eps")


def _merge_degraded(new: dict, old: dict | None, today: date) -> dict:
    """Yahoo sometimes returns empty pieces; keep the cached ones instead of losing them."""
    if old and not new.get("annual_eps") and old["raw"].get("annual_eps"):
        new = {**new, "annual_eps": old["raw"]["annual_eps"]}
    if old and not new.get("dividends"):
        cutoff = (today - timedelta(days=400)).isoformat()
        if any(d["date"] >= cutoff for d in old["raw"].get("dividends") or []):
            return {**new, "dividends": old["raw"]["dividends"]}
    return new


def run(provider: Provider, cache: Cache, settings: Settings, out_dir: Path, today: date,
        universe: list[dict] | None = None, dr: dict[str, list[str]] | None = None,
        sleep: Callable[[float], None] = time.sleep) -> int:
    universe = universe if universe is not None else fetch_sp500(cache, today)
    dr = dr if dr is not None else load_dr_list("config/dr_list.csv")
    tickers = [u["t"] for u in universe]
    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    fresh = provider.fetch_prices(tickers)
    if not fresh:
        print("error: no prices fetched; keeping yesterday's site")
        return 1
    prices = {**(cache.get_meta("prices") or {}), **fresh}
    cache.put_meta("prices", prices)

    last = {t: (cache.get(t) or {}).get("fetched_at") for t in tickers}
    recent = _recent_reporters(cache, tickers, today, settings.recent_earnings_days)
    # stocks whose cached annual EPS is empty go first, so a Yahoo gap heals quickly
    recent |= {t for t in tickers if (cache.get(t) or {}).get("raw", {}).get("annual_eps") == []}
    batch = pick_batch(tickers, last, recent, settings.fundamentals_per_day)

    fetched, failed, hits = 0, [], 0
    for i, t in enumerate(batch):
        if i:
            sleep(random.uniform(settings.delay_min, settings.delay_max))
        try:
            raw = provider.fetch_fundamentals(t)
            if _looks_empty(raw):
                raise ValueError("empty response (likely throttled)")
            cache.put(t, _merge_degraded(raw, cache.get(t), today), now)
            fetched += 1
        except RateLimited:
            hits += 1
            failed.append(t)
            if hits >= settings.max_rate_limit_hits:
                print(f"warning: rate-limited {hits} times; stopping fundamentals for today")
                break
            sleep(30 * 2 ** hits)
        except Exception as e:  # one bad stock must not stop the run
            failed.append(t)
            print(f"warning: {t}: {type(e).__name__}: {e}")

    metrics = {}
    for t in tickers:
        entry, p = cache.get(t), prices.get(t)
        if entry and p:
            metrics[t] = extract_metrics(entry["raw"], p["price"], today)
    scores = score_all(metrics)
    build_site_data(universe, prices, metrics, scores, dr, out_dir, now)

    pending = len(tickers) - len(metrics)
    print(f"summary: prices {len(fresh)}/{len(tickers)} · fundamentals fetched {fetched}"
          f" · failed {len(failed)} · scored {len(metrics)} · pending {pending}")
    return 0


if __name__ == "__main__":
    from screener.provider import YahooProvider

    sys.exit(run(YahooProvider(), Cache(Path("data-repo/cache")), load_settings(),
                 Path("site/data"), datetime.now(timezone.utc).date()))
