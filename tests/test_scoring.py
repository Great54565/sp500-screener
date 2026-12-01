from screener.scoring import payout_score, percentile_rank, score_all


def m(**over):
    base = {"sector": "Tech", "pe_rel": None, "upside": None, "fpe": None,
            "beats": None, "beats_n": 0, "eps_cagr": None, "eps_nondecline_years": None,
            "roe": None, "div_payer": False, "div_years": 0, "div_cagr5": None, "payout": None}
    base.update(over)
    return base


def test_percentile_basic():
    assert percentile_rank({"a": 1, "b": 2, "c": 3}, True) == {"a": 0.0, "b": 50.0, "c": 100.0}
    assert percentile_rank({"a": 1, "b": 2, "c": 3}, False) == {"a": 100.0, "b": 50.0, "c": 0.0}
    assert percentile_rank({"a": None, "b": 5}, True) == {"a": None, "b": 50.0}
    assert percentile_rank({"a": 1, "b": 1, "c": 2}, True) == {"a": 25.0, "b": 25.0, "c": 100.0}


def test_payout_score():
    assert payout_score(0.3) == 100.0
    assert payout_score(0.8) == 50.0
    assert payout_score(1.2) == 0.0
    assert payout_score(None) is None


def test_fpe_is_sector_relative():
    metrics = {
        "T1": m(sector="Tech", fpe=30.0, pe_rel=1.0, upside=0.1),
        "T2": m(sector="Tech", fpe=40.0, pe_rel=1.0, upside=0.1),
        "B1": m(sector="Bank", fpe=8.0, pe_rel=1.0, upside=0.1),
        "B2": m(sector="Bank", fpe=12.0, pe_rel=1.0, upside=0.1),
    }
    s = score_all(metrics)
    assert s["T1"]["v"] == s["B1"]["v"]
    assert s["T1"]["v"] > s["T2"]["v"]


def test_factor_null_when_less_than_half():
    metrics = {"A": m(upside=0.1), "B": m(upside=0.2, pe_rel=0.9), "C": m(upside=0.3, pe_rel=1.1)}
    s = score_all(metrics)
    assert s["A"]["v"] is None
    assert s["B"]["v"] == round((50.0 + 100.0) / 2, 1)


def test_non_payer_dividend_zero():
    s = score_all({"A": m(div_payer=False), "B": m(div_payer=True, div_years=10, div_cagr5=0.05, payout=0.4)})
    assert s["A"]["d"] == 0.0
    assert s["B"]["d"] is not None and s["B"]["d"] > 0


def test_negative_pe_not_ranked():
    base = {"A": m(pe_rel=0.8, upside=0.1), "B": m(pe_rel=1.2, upside=0.1)}
    with_null = dict(base, C=m(pe_rel=None, upside=0.1))
    assert score_all(base)["A"]["v"] == score_all(with_null)["A"]["v"]
    assert score_all(with_null)["C"]["v"] is None


def test_quality_uses_beat_ratio():
    s = score_all({"A": m(beats=8, beats_n=8, roe=0.3), "B": m(beats=2, beats_n=4, roe=0.1)})
    assert s["A"]["q"] == 100.0
    assert s["B"]["q"] == 0.0
