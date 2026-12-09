from datetime import date

from screener.provider import eps_row_label, next_earnings_date


def test_next_earnings_is_first_future_date():
    rows = [{"date": "2024-02-01", "reported": None}, {"date": "2026-10-28", "reported": 1.1},
            {"date": "2027-01-28", "reported": None}, {"date": "2027-04-28", "reported": None}]
    assert next_earnings_date(rows, date(2026, 12, 1)) == "2027-01-28"
    assert next_earnings_date(rows[:2], date(2026, 12, 1)) is None


def test_eps_row_label_matches_variants():
    assert eps_row_label(["Total Revenue", "Diluted EPS", "Basic EPS"]) == "Diluted EPS"
    assert eps_row_label(["BasicEPS", "DilutedEPS"]) == "DilutedEPS"
    assert eps_row_label(["Net Income"]) is None


def test_annual_eps_uses_eps_row_when_present():
    import pandas as pd
    from screener.provider import annual_eps_from_statement
    cols = [pd.Timestamp("2025-01-31"), pd.Timestamp("2024-01-31")]
    df = pd.DataFrame({cols[0]: [2.9, 72.9e9], cols[1]: [1.2, 29.8e9]}, index=["Diluted EPS", "Net Income"])
    assert annual_eps_from_statement(df) == [{"year": 2025, "eps": 2.9}, {"year": 2024, "eps": 1.2}]


def test_annual_eps_falls_back_to_net_income_over_shares():
    import pandas as pd
    from screener.provider import annual_eps_from_statement
    cols = [pd.Timestamp("2025-12-31"), pd.Timestamp("2024-12-31")]
    df = pd.DataFrame({cols[0]: [100.0, 50.0], cols[1]: [80.0, float("nan")]},
                      index=["Net Income Common Stockholders", "Diluted Average Shares"])
    assert annual_eps_from_statement(df) == [{"year": 2025, "eps": 2.0}]
    assert annual_eps_from_statement(pd.DataFrame()) == []


def test_annual_eps_uses_balance_sheet_shares_when_income_has_none():
    import pandas as pd
    from screener.provider import annual_eps_from_statement
    cols = [pd.Timestamp("2025-09-30"), pd.Timestamp("2024-09-30")]
    inc = pd.DataFrame({cols[0]: [110.0], cols[1]: [90.0]}, index=["Net Income Common Stockholders"])
    bs = pd.DataFrame({cols[0]: [10.0], cols[1]: [12.0]}, index=["Ordinary Shares Number"])
    assert annual_eps_from_statement(inc, bs) == [{"year": 2025, "eps": 11.0}, {"year": 2024, "eps": 7.5}]
    assert annual_eps_from_statement(inc) == []
