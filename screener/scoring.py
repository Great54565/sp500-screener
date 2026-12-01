"""Factor scores (Value / Quality / Dividend, each 0–100) across the whole universe.

Each metric becomes a percentile rank within the S&P 500; a factor is the mean of its
available metrics, or None when fewer than half are available (spec §6).
The browser combines the three factors with the user's weights.
"""
from __future__ import annotations


def percentile_rank(values: dict[str, float | None], higher_is_better: bool) -> dict[str, float | None]:
    present = [v for v in values.values() if v is not None]
    n = len(present)
    out: dict[str, float | None] = {}
    for key, v in values.items():
        if v is None:
            out[key] = None
            continue
        if n == 1:
            pct = 50.0
        else:
            below = sum(p < v for p in present)
            equal = sum(p == v for p in present)
            pct = (below + 0.5 * (equal - 1)) / (n - 1) * 100
        out[key] = round(pct if higher_is_better else 100 - pct, 4)
    return out


def payout_score(payout: float | None) -> float | None:
    """0–60 % payout: 100; 60–100 %: falls linearly to 0; above 100 %: 0."""
    if payout is None:
        return None
    if payout <= 0.6:
        return 100.0
    if payout >= 1.0:
        return 0.0
    return round((1.0 - payout) / 0.4 * 100, 4)


def _sector_rank(metrics: dict[str, dict], key: str, higher_is_better: bool) -> dict[str, float | None]:
    groups: dict[object, dict[str, float | None]] = {}
    for t, m in metrics.items():
        groups.setdefault(m.get("sector"), {})[t] = m.get(key)
    out: dict[str, float | None] = {}
    for vals in groups.values():
        out.update(percentile_rank(vals, higher_is_better))
    return out


def _factor(parts: list[float | None]) -> float | None:
    have = [p for p in parts if p is not None]
    if len(have) * 2 < len(parts):
        return None
    return round(sum(have) / len(have), 1)


def _col(metrics: dict[str, dict], fn) -> dict[str, float | None]:
    return {t: fn(m) for t, m in metrics.items()}


def score_all(metrics: dict[str, dict]) -> dict[str, dict[str, float | None]]:
    def pos_fpe(m):
        f = m.get("fpe")
        return f if f is not None and f > 0 else None

    def beat_ratio(m):
        n = m.get("beats_n") or 0
        return m["beats"] / n if n and m.get("beats") is not None else None

    v_pe = percentile_rank(_col(metrics, lambda m: m.get("pe_rel")), False)
    v_up = percentile_rank(_col(metrics, lambda m: m.get("upside")), True)
    v_fpe = _sector_rank({t: dict(m, fpe=pos_fpe(m)) for t, m in metrics.items()}, "fpe", False)

    q_beat = percentile_rank(_col(metrics, beat_ratio), True)
    q_cagr = percentile_rank(_col(metrics, lambda m: m.get("eps_cagr")), True)
    q_steady = percentile_rank(_col(metrics, lambda m: m.get("eps_nondecline_years")), True)
    q_roe = percentile_rank(_col(metrics, lambda m: m.get("roe")), True)

    payers = {t: m for t, m in metrics.items() if m.get("div_payer")}
    d_years = percentile_rank(_col(payers, lambda m: m.get("div_years")), True)
    d_cagr = percentile_rank(_col(payers, lambda m: m.get("div_cagr5")), True)

    out = {}
    for t, m in metrics.items():
        if m.get("div_payer"):
            d = _factor([d_years[t], d_cagr[t], payout_score(m.get("payout"))])
        else:
            d = 0.0
        out[t] = {
            "v": _factor([v_pe[t], v_up[t], v_fpe[t]]),
            "q": _factor([q_beat[t], q_cagr[t], q_steady[t], q_roe[t]]),
            "d": d,
        }
    return out
