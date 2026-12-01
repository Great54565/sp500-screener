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
