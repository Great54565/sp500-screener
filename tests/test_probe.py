import pandas as pd

from screener.probe import coverage


def test_coverage_counts_non_empty():
    results = {
        "AAA": {"targets": {"mean": 10.0}, "dividends": pd.Series([1.0]), "info": None},
        "BBB": {"targets": {}, "dividends": pd.Series([], dtype=float), "info": {"a": 1}},
    }
    cov = coverage(results)
    assert cov["targets"] == 0.5
    assert cov["dividends"] == 0.5
    assert cov["info"] == 0.5


def test_coverage_error_counts_missing():
    results = {"AAA": {"targets": RuntimeError("boom")}}
    assert coverage(results)["targets"] == 0.0


def test_label_checks_report_missing_columns():
    from screener.probe import label_checks
    good = {"earnings_dates": pd.DataFrame({"EPS Estimate": [1.0, 1.0], "Reported EPS": [1.1, None]}),
            "income_stmt": pd.DataFrame({pd.Timestamp("2025-12-31"): [2.0]}, index=["Diluted EPS"])}
    bad = {"earnings_dates": pd.DataFrame({"Estimate": [1.0]}), "income_stmt": pd.DataFrame({"2025": [2.0]}, index=["Net Income"])}
    checks = label_checks({"AAA": good, "BBB": bad})
    assert checks["earnings_dates has 'Reported EPS'"] == 0.5
    assert checks["income_stmt has Diluted/Basic EPS"] == 0.5
    assert checks["share of earnings rows with Reported EPS"] == 0.5
    assert checks["annual EPS available (row or net income / shares)"] == 0.5


def test_label_checks_accept_unspaced_eps_label():
    from screener.probe import label_checks
    r = {"earnings_dates": pd.DataFrame({"EPS Estimate": [1.0], "Reported EPS": [1.0]}),
         "income_stmt": pd.DataFrame({"2025": [2.0]}, index=["DilutedEPS"])}
    assert label_checks({"AAA": r})["income_stmt has Diluted/Basic EPS"] == 1.0
