"""Data-coverage probe: checks which Yahoo fields yfinance returns for a few tickers.

Run on GitHub Actions: python -m screener.probe AAPL MSFT ...
Writes probe-report.md (git-ignored) and prints it.
"""
from __future__ import annotations

import sys
import time

FIELDS = [
    "targets",
    "n_analysts",
    "earnings_estimate",
    "earnings_dates",
    "calendar",
    "dividends",
    "income_stmt",
    "balance_sheet",
    "trailingPE",
    "forwardPE",
    "returnOnEquity",
    "payoutRatio",
    "sector",
]


def _present(value: object) -> bool:
    if value is None or isinstance(value, Exception):
        return False
    empty = getattr(value, "empty", None)
    if isinstance(empty, bool):
        return not empty
    try:
        return len(value) > 0  # type: ignore[arg-type]
    except TypeError:
        return True


def coverage(results: dict[str, dict[str, object]]) -> dict[str, float]:
    """Share of tickers for which each field is present and non-empty."""
    fields: list[str] = []
    for per_ticker in results.values():
        for name in per_ticker:
            if name not in fields:
                fields.append(name)
    n = len(results) or 1
    return {
        f: sum(_present(r.get(f)) for r in results.values()) / n for f in fields
    }


def label_checks(results: dict[str, dict[str, object]]) -> dict[str, float]:
    """Do the exact column/row labels screener/provider.py reads exist? (share of tickers)"""
    n = len(results) or 1
    from screener.provider import annual_eps_from_statement
    has_rep = has_est = has_eps = has_any_eps = 0
    rows = rows_rep = 0
    for r in results.values():
        ed, inc = r.get("earnings_dates"), r.get("income_stmt")
        cols = list(getattr(ed, "columns", []))
        has_rep += "Reported EPS" in cols
        has_est += "EPS Estimate" in cols
        if "Reported EPS" in cols:
            rows += len(ed)
            rows_rep += int(ed["Reported EPS"].notna().sum())
        from screener.provider import eps_row_label
        has_eps += eps_row_label(list(getattr(inc, "index", []))) is not None
        try:
            has_any_eps += bool(annual_eps_from_statement(inc, r.get("balance_sheet")))
        except Exception:
            pass
    return {
        "earnings_dates has 'Reported EPS'": has_rep / n,
        "earnings_dates has 'EPS Estimate'": has_est / n,
        "income_stmt has Diluted/Basic EPS": has_eps / n,
        "share of earnings rows with Reported EPS": rows_rep / rows if rows else 0.0,
        "annual EPS available (row or net income / shares)": has_any_eps / n,
    }


def _fetch(ticker: str) -> dict[str, object]:
    import yfinance as yf

    t = yf.Ticker(ticker)
    out: dict[str, object] = {}

    def grab(name, fn):
        try:
            out[name] = fn()
        except Exception as e:  # record the failure, keep probing
            out[name] = e

    grab("info_raw", lambda: t.info)
    info = out["info_raw"] if isinstance(out["info_raw"], dict) else {}
    grab("targets", lambda: t.analyst_price_targets)
    grab("n_analysts", lambda: info.get("numberOfAnalystOpinions"))
    grab("earnings_estimate", lambda: t.earnings_estimate)
    grab("earnings_dates", lambda: t.get_earnings_dates(limit=12))
    grab("calendar", lambda: t.calendar)
    grab("dividends", lambda: t.dividends)
    grab("income_stmt", lambda: t.income_stmt)
    grab("balance_sheet", lambda: t.balance_sheet)
    for key in ("trailingPE", "forwardPE", "returnOnEquity", "payoutRatio", "sector"):
        grab(key, lambda key=key: info.get(key))
    out.pop("info_raw")
    return out


def main(tickers: list[str]) -> int:
    results: dict[str, dict[str, object]] = {}
    for i, ticker in enumerate(tickers):
        if i:
            time.sleep(3)
        results[ticker] = _fetch(ticker)

    cov = coverage(results)
    lines = ["# Probe report", "", f"Tickers: {', '.join(tickers)}", "",
             "| field | coverage | missing for |", "|---|---|---|"]
    for f in FIELDS:
        missing = [t for t, r in results.items() if not _present(r.get(f))]
        lines.append(f"| {f} | {cov.get(f, 0):.0%} | {', '.join(missing) or '-'} |")
    lines += ["", "## Labels the pipeline reads", "", "| check | value |", "|---|---|"]
    lines += [f"| {k} | {v:.0%} |" for k, v in label_checks(results).items()]
    eps_like = sorted({str(l) for r in results.values() for l in getattr(r.get("income_stmt"), "index", [])
                       if "eps" in str(l).lower()})
    lines += ["", f"income_stmt EPS-like labels: {', '.join(eps_like) or '(none)'}"]
    first = next(iter(results.values()), {}).get("income_stmt")
    lines += [f"income_stmt of {next(iter(results), '-')}: shape {getattr(first, 'shape', None)}; rows: "
              + ", ".join(map(str, list(getattr(first, 'index', []))[:60]))]
    errors = [
        f"- {t}.{f}: {type(v).__name__}: {v}"
        for t, r in results.items() for f, v in r.items() if isinstance(v, Exception)
    ]
    if errors:
        lines += ["", "## Errors", *errors]
    report = "\n".join(lines) + "\n"
    with open("probe-report.md", "w", encoding="utf-8") as fh:
        fh.write(report)
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or ["AAPL", "MSFT"]))
