"""Turn the raw fundamentals of one stock into the metrics used by scoring and the site.

Every function here is pure. Missing or meaningless values come back as None,
never as 0 (spec §6, "กฎเมื่อข้อมูลขาด").
"""
from __future__ import annotations

from datetime import date, timedelta
from statistics import median

MIN_ANALYSTS = 5
SPECIAL_DIVIDEND_FACTOR = 2.0


def _pos(x) -> float | None:
    return float(x) if isinstance(x, (int, float)) and x > 0 else None


def _r(x: float | None, nd: int) -> float | None:
    return None if x is None else round(x, nd)


def eps_beats(earnings_dates: list[dict], n: int = 8) -> tuple[int, int]:
    """(quarters where reported EPS beat the estimate, quarters counted) over the last n reported."""
    rows = _reported(earnings_dates)[:n]
    return sum(r["reported"] > r["estimate"] for r in rows), len(rows)


def _reported(earnings_dates: list[dict]) -> list[dict]:
    rows = [r for r in earnings_dates
            if r.get("reported") is not None and r.get("estimate") is not None]
    return sorted(rows, key=lambda r: r["date"], reverse=True)


def regular_payments(dividends: list[dict]) -> list[dict]:
    """Drop one-off special dividends.

    A payment is special when it exceeds SPECIAL_DIVIDEND_FACTOR × the median of up to the
    8 payments before it AND the payment after it falls back below that line (a raise that
    sticks is not special).
    """
    pays = sorted((d for d in dividends if d["amount"] > 0), key=lambda d: d["date"])
    out = []
    for i, d in enumerate(pays):
        trailing = [p["amount"] for p in pays[max(0, i - 8):i]]
        if trailing:
            line = SPECIAL_DIVIDEND_FACTOR * median(trailing)
            nxt = pays[i + 1]["amount"] if i + 1 < len(pays) else None
            if d["amount"] > line and (nxt is None or nxt <= line):
                continue
        out.append(d)
    return out


def _completed_years(dividends: list[dict], today: date) -> dict[int, list[float]]:
    by_year: dict[int, list[float]] = {}
    for d in regular_payments(dividends):
        year = int(d["date"][:4])
        if year < today.year:
            by_year.setdefault(year, []).append(float(d["amount"]))
    return by_year


def annual_regular_dividends(dividends: list[dict], today: date) -> list[dict]:
    """Per completed calendar year, total regular dividends (for display)."""
    return [{"year": y, "amount": round(sum(p), 4)} for y, p in sorted(_completed_years(dividends, today).items())]


def _annual_levels(dividends: list[dict], today: date) -> dict[int, float]:
    """Per completed year, the median regular payment.

    Comparing levels instead of totals keeps an ex-date that slips into the next
    January (5 payments one year, 3 the next) from looking like a cut.
    """
    return {y: median(p) for y, p in _completed_years(dividends, today).items()}


def dividend_streak_years(dividends: list[dict], today: date) -> int:
    """Consecutive completed years, ending last year, of regular dividends that did not fall."""
    levels = _annual_levels(dividends, today)
    year = today.year - 1
    if levels.get(year, 0) <= 0:
        return 0
    streak = 1
    while levels.get(year - 1, 0) > 0 and levels[year] >= levels[year - 1] * 0.99:
        streak += 1
        year -= 1
    return streak


def dividend_cagr(annual: list[dict], years: int = 5) -> float | None:
    if not annual:
        return None
    amounts = {a["year"]: a["amount"] for a in annual}
    last = max(amounts)
    first = amounts.get(last - years)
    if not first or first <= 0 or amounts[last] <= 0:
        return None
    return round((amounts[last] / first) ** (1 / years) - 1, 4)


def _eps_growth(annual_eps: list[dict]) -> tuple[float | None, int | None]:
    rows = sorted(annual_eps, key=lambda r: r["year"])
    if len(rows) < 2:
        return None, None
    nondecline = sum(b["eps"] >= a["eps"] for a, b in zip(rows, rows[1:]))
    first, last = rows[0], rows[-1]
    span = last["year"] - first["year"]
    cagr = None
    if first["eps"] > 0 and last["eps"] > 0 and span >= 2:
        cagr = round((last["eps"] / first["eps"]) ** (1 / span) - 1, 4)
    return cagr, nondecline


def _pe_hist(annual_eps: list[dict], annual_close: list[dict]) -> tuple[float | None, int]:
    close = {c["year"]: c["close"] for c in annual_close}
    pes = [close[e["year"]] / e["eps"] for e in annual_eps
           if e["eps"] > 0 and close.get(e["year"])]
    if not pes:
        return None, 0
    return round(sum(pes) / len(pes), 2), len(pes)


def extract_metrics(raw: dict, price: float, today: date) -> dict:
    info = raw.get("info") or {}
    targets = raw.get("targets") or {}
    annual_eps = raw.get("annual_eps") or []
    dividends = raw.get("dividends") or []

    eps_ttm = info.get("trailingEps")
    pe = _r(price / eps_ttm, 2) if _pos(eps_ttm) and price else None
    fwd_eps = _pos(info.get("forwardEps"))
    fpe = _r(price / fwd_eps, 2) if fwd_eps and price else None
    pe_hist, pe_hist_years = _pe_hist(annual_eps, raw.get("annual_close") or [])
    pe_rel = _r(pe / pe_hist, 4) if pe and pe_hist else None

    n_analysts = info.get("numberOfAnalystOpinions")
    mean_target = _pos(targets.get("mean"))
    upside = None
    if mean_target and price and isinstance(n_analysts, int) and n_analysts >= MIN_ANALYSTS:
        upside = round(mean_target / price - 1, 4)

    beats, beats_n = eps_beats(raw.get("earnings_dates") or [], 8)
    eps_quarters = [
        {"date": r["date"], "est": r["estimate"], "act": r["reported"],
         "surprise_pct": _r((r["reported"] - r["estimate"]) / abs(r["estimate"]) * 100, 1)
         if r["estimate"] else None}
        for r in _reported(raw.get("earnings_dates") or [])[:8]
    ]
    eps_cagr, eps_nondecline = _eps_growth(annual_eps)

    roe = info.get("returnOnEquity")
    if not isinstance(roe, (int, float)) or roe != roe or roe == 0 or not -1 <= roe <= 1:
        roe = None
    elif roe < 0 and not (isinstance(eps_ttm, (int, float)) and eps_ttm < 0):
        roe = None  # negative only because equity is negative, not because of losses
    else:
        roe = float(roe)

    cutoff = (today - timedelta(days=365)).isoformat()
    payer_cutoff = (today - timedelta(days=400)).isoformat()  # annual payers whose ex-date slipped
    last_year_divs = sum(d["amount"] for d in dividends if d["date"] >= cutoff)
    is_payer = any(d["amount"] > 0 and d["date"] >= payer_cutoff for d in dividends)
    annual = annual_regular_dividends(dividends, today)
    if is_payer and not last_year_divs and annual:
        last_year_divs = annual[-1]["amount"]
    levels = [{"year": y, "amount": v} for y, v in sorted(_annual_levels(dividends, today).items())]
    payout = info.get("payoutRatio")

    return {
        "name": info.get("longName") or info.get("shortName"),
        "sector": info.get("sector"),
        "pe": pe, "pe_hist": pe_hist, "pe_hist_years": pe_hist_years, "pe_rel": pe_rel,
        "fpe": fpe,
        "upside": upside, "n_analysts": n_analysts,
        "targets": {k: targets.get(k) for k in ("low", "mean", "median", "high")},
        "beats": beats if beats_n else None, "beats_n": beats_n,
        "eps_quarters": eps_quarters,
        "eps_cagr": eps_cagr, "eps_nondecline_years": eps_nondecline,
        "eps_ttm": eps_ttm,
        "roe": roe,
        "div_payer": is_payer,
        "div_years": dividend_streak_years(dividends, today),
        "div_cagr5": dividend_cagr(levels, 5),
        "dividends_annual": annual,
        "div_yield": round(last_year_divs / price, 4) if price else None,
        "payout": float(payout) if isinstance(payout, (int, float)) and payout >= 0 else None,
        "next_earnings": raw.get("next_earnings"),
    }
