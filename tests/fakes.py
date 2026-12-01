from screener.provider import RateLimited


def good_raw(eps=5.0, payer=True):
    divs = []
    if payer:
        divs = [{"date": f"{y}-{m:02d}-15", "amount": 0.5 + 0.05 * (y - 2019)}
                for y in range(2019, 2027) for m in (3, 6, 9) ]
    return {
        "info": {"trailingEps": eps, "forwardEps": eps * 1.1, "numberOfAnalystOpinions": 12,
                 "returnOnEquity": 0.2, "payoutRatio": 0.35, "sector": "Technology",
                 "longName": "Fake Co"},
        "targets": {"low": 80.0, "mean": 120.0, "median": 118.0, "high": 150.0},
        "earnings_dates": [{"date": f"2026-{m:02d}-28", "estimate": 1.0, "reported": 1.1}
                           for m in (1, 4, 7, 10)],
        "dividends": divs,
        "annual_eps": [{"year": y, "eps": eps * (0.8 + 0.05 * (y - 2022))} for y in range(2022, 2026)],
        "annual_close": [{"year": y, "close": 100.0} for y in range(2022, 2026)],
        "next_earnings": "2027-01-28",
    }


class FakeProvider:
    def __init__(self, prices=None, raws=None, rate_limit_after=None):
        self.prices = prices if prices is not None else {}
        self.raws = raws or {}
        self.rate_limit_after = rate_limit_after
        self.calls: list[str] = []

    def fetch_prices(self, tickers):
        return {t: p for t, p in self.prices.items() if t in tickers}

    def fetch_fundamentals(self, t):
        self.calls.append(t)
        if self.rate_limit_after is not None and len(self.calls) > self.rate_limit_after:
            raise RateLimited("429")
        return self.raws[t]
