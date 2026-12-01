from datetime import date

from screener.extract import (
    dividend_cagr,
    dividend_streak_years,
    eps_beats,
    extract_metrics,
)

TODAY = date(2026, 12, 1)


def quarterly(year_from, year_to, amount_by_year):
    return [
        {"date": f"{y}-{m:02d}-15", "amount": amount_by_year[y]}
        for y in range(year_from, year_to + 1)
        for m in (3, 6, 9, 12)
        if date(y, m, 15) <= TODAY
    ]


def raw(**over):
    base = {
        "info": {"trailingEps": 5.0, "forwardEps": 6.0, "numberOfAnalystOpinions": 10,
                 "returnOnEquity": 0.25, "payoutRatio": 0.3, "sector": "Technology",
                 "longName": "Acme Corp"},
        "targets": {"low": 80.0, "mean": 120.0, "median": 118.0, "high": 150.0},
        "earnings_dates": [],
        "dividends": [],
        "annual_eps": [],
        "annual_close": [],
        "next_earnings": None,
    }
    base.update(over)
    return base


def test_pe_null_when_eps_not_positive():
    for eps in (0.0, -1.2):
        m = extract_metrics(raw(info={"trailingEps": eps}), price=100.0, today=TODAY)
        assert m["pe"] is None
        assert m["pe_rel"] is None


def test_pe_hist_uses_available_years():
    r = raw(
        annual_eps=[{"year": y, "eps": e} for y, e in [(2022, 2.0), (2023, 4.0), (2024, 5.0), (2025, 5.0)]],
        annual_close=[{"year": y, "close": c} for y, c in [(2022, 40.0), (2023, 100.0), (2024, 100.0), (2025, 150.0)]],
    )
    m = extract_metrics(r, price=100.0, today=TODAY)
    assert m["pe_hist"] == round((20 + 25 + 20 + 30) / 4, 2)
    assert m["pe_hist_years"] == 4
    assert m["pe"] == 20.0
    assert m["pe_rel"] == round(20.0 / m["pe_hist"], 4)


def test_upside_requires_5_analysts():
    m = extract_metrics(raw(info={"trailingEps": 5.0, "numberOfAnalystOpinions": 4}), price=100.0, today=TODAY)
    assert m["upside"] is None
    m = extract_metrics(raw(info={"trailingEps": 5.0, "numberOfAnalystOpinions": 5}), price=100.0, today=TODAY)
    assert m["upside"] == 0.2


def test_eps_beats_last_8_reported():
    rows = [{"date": "2027-01-30", "estimate": 1.0, "reported": None},
            {"date": "2026-10-30", "estimate": 1.0, "reported": None}]
    rows += [{"date": f"20{24 + i // 4}-{(i % 4) * 3 + 1:02d}-28", "estimate": 1.0,
              "reported": 1.1 if i % 3 else 0.9} for i in range(10)]
    beats, n = eps_beats(rows, 8)
    assert n == 8
    newest8 = sorted(rows[2:], key=lambda r: r["date"], reverse=True)[:8]
    assert beats == sum(r["reported"] > r["estimate"] for r in newest8)
    assert eps_beats(rows[2:5], 8)[1] == 3


def test_dividend_streak_excludes_current_year():
    divs = quarterly(2018, 2026, {y: 0.5 + 0.05 * (y - 2018) for y in range(2018, 2027)})
    assert dividend_streak_years(divs, TODAY) == 8


def test_dividend_cut_breaks_streak():
    amounts = {2018: 1.0, 2019: 1.0, 2020: 0.5, 2021: 0.6, 2022: 0.7, 2023: 0.8, 2024: 0.9, 2025: 1.0, 2026: 1.0}
    assert dividend_streak_years(quarterly(2018, 2026, amounts), TODAY) == 6


def test_special_dividend_not_a_cut():
    divs = quarterly(2021, 2026, {y: 1.0 for y in range(2021, 2027)})
    divs.append({"date": "2023-07-01", "amount": 5.0})
    assert dividend_streak_years(divs, TODAY) == 5


def test_dividend_cagr_5y():
    annual = [{"year": y, "amount": a} for y, a in [(2020, 1.0), (2021, 1.1), (2025, 2.0)]]
    assert dividend_cagr(annual, 5) == round(2 ** (1 / 5) - 1, 4)
    assert dividend_cagr(annual[1:], 5) is None


def test_non_payer():
    m = extract_metrics(raw(), price=100.0, today=TODAY)
    assert m["div_payer"] is False
    assert m["div_years"] == 0
    assert m["div_cagr5"] is None
    assert m["div_yield"] == 0.0


def test_roe_out_of_range_is_null():
    for roe in (1.5, -1.2):
        m = extract_metrics(raw(info={"trailingEps": 5.0, "returnOnEquity": roe}), price=100.0, today=TODAY)
        assert m["roe"] is None


def test_eps_growth_metrics():
    r = raw(annual_eps=[{"year": y, "eps": e} for y, e in [(2022, 2.0), (2023, 1.8), (2024, 3.0), (2025, 4.0)]])
    m = extract_metrics(r, price=100.0, today=TODAY)
    assert m["eps_cagr"] == round(2 ** (1 / 3) - 1, 4)
    assert m["eps_nondecline_years"] == 2


def test_special_dividend_annual_payer_not_a_cut():
    divs = [{"date": f"{y}-06-10", "amount": a} for y, a in [(2021, 1.0), (2022, 1.0), (2023, 1.0), (2024, 1.0), (2025, 1.05)]]
    divs.append({"date": "2024-12-20", "amount": 3.0})
    assert dividend_streak_years(divs, TODAY) == 5


def test_ex_date_drift_not_a_cut():
    divs = quarterly(2021, 2026, {y: 0.5 for y in range(2021, 2027)})
    divs = [d for d in divs if d["date"] != "2024-12-15"] + [{"date": "2025-01-02", "amount": 0.5}]
    assert dividend_streak_years(divs, TODAY) == 5


def test_big_raise_is_not_special():
    divs = quarterly(2021, 2026, {2021: 1.0, 2022: 1.0, 2023: 1.0, 2024: 1.0, 2025: 2.5, 2026: 2.5})
    assert dividend_streak_years(divs, TODAY) == 5


def test_negative_roe_kept_when_loss_making():
    m = extract_metrics(raw(info={"trailingEps": -2.0, "returnOnEquity": -0.15}), price=100.0, today=TODAY)
    assert m["roe"] == -0.15
    m = extract_metrics(raw(info={"trailingEps": 3.0, "returnOnEquity": -0.4}), price=100.0, today=TODAY)
    assert m["roe"] is None


def test_annual_payer_still_payer_before_this_years_ex_date():
    divs = [{"date": f"{y}-12-05", "amount": 1.0} for y in range(2019, 2025)] + [{"date": "2025-12-02", "amount": 1.0}]
    assert extract_metrics(raw(dividends=divs), price=100.0, today=date(2026, 12, 3))["div_payer"] is True
