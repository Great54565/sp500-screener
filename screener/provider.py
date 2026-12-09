"""Data sources. YahooProvider is the only code that imports yfinance (spec §5.4)."""
from __future__ import annotations

import math
from datetime import date
from typing import Protocol


class RateLimited(Exception):
    """The data source refused the request because we asked too often."""


class Provider(Protocol):
    def fetch_prices(self, tickers: list[str]) -> dict[str, dict]: ...
    def fetch_fundamentals(self, ticker: str) -> dict: ...


def _num(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def _is_rate_limit(e: Exception) -> bool:
    return type(e).__name__ == "YFRateLimitError" or "Too Many Requests" in str(e)


def eps_row_label(labels) -> str | None:
    """The income-statement row holding EPS; yfinance spells it 'Diluted EPS' or 'DilutedEPS'."""
    norm = {str(l).replace(" ", "").lower(): l for l in labels}
    for want in ("dilutedeps", "basiceps"):
        if want in norm:
            return norm[want]
    return None


def _row(df, names: tuple[str, ...]):
    norm = {str(l).replace(" ", "").lower(): l for l in df.index}
    for n in names:
        if n in norm:
            return df.loc[norm[n]]
    return None


def annual_eps_from_statement(inc, balance_sheet=None) -> list[dict]:
    """Annual EPS from yfinance's income_stmt.

    Uses the EPS row when Yahoo sends it; otherwise net income / diluted shares,
    because Yahoo sometimes drops the EPS rows for days at a time. When the income
    statement has no share count either, year-end shares come from the balance sheet.
    """
    if inc is None or inc.empty:
        return []
    label = eps_row_label(inc.index)
    if label is not None:
        return [{"year": col.year, "eps": float(v)} for col, v in inc.loc[label].items() if _num(v) is not None]
    ni = _row(inc, ("netincomecommonstockholders", "netincome", "dilutednitoavailtocomstockholders"))
    sh = _row(inc, ("dilutedaverageshares", "basicaverageshares"))
    if sh is None and balance_sheet is not None and not balance_sheet.empty:
        sh = _row(balance_sheet, ("ordinarysharesnumber", "shareissued"))
    if ni is None or sh is None:
        return []
    out = []
    for col in inc.columns:
        n, d = _num(ni.get(col)), _num(sh.get(col))
        if n is not None and d:
            out.append({"year": col.year, "eps": round(n / d, 4)})
    return out


def next_earnings_date(rows: list[dict], today: date) -> str | None:
    """First earnings date on or after today (past rows with missing EPS are not 'next')."""
    future = [r["date"] for r in rows if r["date"] >= today.isoformat()]
    return min(future) if future else None


class YahooProvider:
    def fetch_prices(self, tickers: list[str]) -> dict[str, dict]:
        import yfinance as yf

        try:
            df = yf.download(tickers, period="5d", group_by="ticker", threads=False,
                             progress=False, auto_adjust=False)
        except Exception as e:
            if _is_rate_limit(e):
                return {}
            raise
        out: dict[str, dict] = {}
        for t in tickers:
            try:
                close = df[t]["Close"].dropna()
            except KeyError:
                continue
            if len(close):
                out[t] = {"price": round(float(close.iloc[-1]), 4),
                          "date": close.index[-1].date().isoformat()}
        return out

    def fetch_fundamentals(self, ticker: str) -> dict:
        import yfinance as yf

        try:
            return self._fundamentals(yf.Ticker(ticker))
        except Exception as e:
            if _is_rate_limit(e):
                raise RateLimited(str(e)) from e
            raise

    @staticmethod
    def _fundamentals(tk) -> dict:
        info = tk.info or {}
        targets = tk.analyst_price_targets or {}

        earnings_dates = []
        ed = tk.get_earnings_dates(limit=12)
        if ed is not None and not ed.empty:
            for idx, row in ed.iterrows():
                earnings_dates.append({"date": idx.date().isoformat(),
                                       "estimate": _num(row.get("EPS Estimate")),
                                       "reported": _num(row.get("Reported EPS"))})
        next_earnings = next_earnings_date(earnings_dates, date.today())

        dividends = [{"date": idx.date().isoformat(), "amount": float(v)}
                     for idx, v in tk.dividends.items() if _num(v)]

        annual_eps = annual_eps_from_statement(tk.income_stmt, tk.balance_sheet)

        annual_close = []
        hist = tk.history(period="6y", interval="1mo", auto_adjust=False)
        if hist is not None and not hist.empty:
            last = hist["Close"].dropna().groupby(hist["Close"].dropna().index.year).last()
            annual_close = [{"year": int(y), "close": float(c)} for y, c in last.items()]

        return {
            "info": {k: info.get(k) for k in (
                "trailingEps", "forwardEps", "numberOfAnalystOpinions", "returnOnEquity",
                "payoutRatio", "sector", "longName", "shortName")},
            "targets": {k: _num(targets.get(k)) for k in ("low", "mean", "median", "high")},
            "earnings_dates": earnings_dates,
            "dividends": dividends,
            "annual_eps": annual_eps,
            "annual_close": annual_close,
            "next_earnings": next_earnings,
        }
