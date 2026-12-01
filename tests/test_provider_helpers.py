from datetime import date

from screener.provider import next_earnings_date


def test_next_earnings_is_first_future_date():
    rows = [{"date": "2024-02-01", "reported": None}, {"date": "2026-10-28", "reported": 1.1},
            {"date": "2027-01-28", "reported": None}, {"date": "2027-04-28", "reported": None}]
    assert next_earnings_date(rows, date(2026, 12, 1)) == "2027-01-28"
    assert next_earnings_date(rows[:2], date(2026, 12, 1)) is None
