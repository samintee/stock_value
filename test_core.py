#!/usr/bin/env python3
"""
Regression tests for core.py — run with:  python3 test_core.py

Deliberately dependency-free (no pytest): plain asserts and a tiny runner, so the
suite works in whatever environment the tool itself already runs in. Everything is
driven by synthetic data dicts, so nothing here touches the network.

Every test names the defect it pins down. If you are adding a valuation change,
add the case that would have caught the bug you are fixing.
"""

import json
import math
import sys
import tempfile
import warnings
from pathlib import Path

import pandas as pd

import core

# ═══════════════════════════════════════════════════════════════════════════════
#  FIXTURES
# ═══════════════════════════════════════════════════════════════════════════════

def cashflow(values, label="Free Cash Flow"):
    """Cash-flow DataFrame, newest column first (yfinance's usual orientation)."""
    cols = [pd.Timestamp(f"{2025 - i}-09-30") for i in range(len(values))]
    return pd.DataFrame({c: [v] for c, v in zip(cols, values)}, index=[label])


def tech_company():
    """Asset-light company: strong cash flow, negligible book value, token dividend.
    This is the shape that used to produce a bogus OVERVALUED verdict."""
    d = core.blank_manual_data()
    d.update(dict(
        ticker="TECH", name="Techy", sector="Technology", price=200.0,
        shares=1.5e10, mktcap=3.0e12, beta=1.2, eps=6.5, feps=7.2,
        revenue=4.0e11, ebitda=1.4e11, bvps=4.5, total_debt=1.0e11,
        cash=6.0e10, div_rate=1.0, analyst_mean=240.0, analyst_count=30,
        cashflow_df=cashflow([1.00e11, 0.90e11, 0.80e11, 0.70e11]),
    ))
    return d


def results_from(values: dict) -> list[dict]:
    return [{"method": m, "value": v, "assumptions": {}, "warnings": []}
            for m, v in values.items()]


# ═══════════════════════════════════════════════════════════════════════════════
#  CACHE  — pandas 3 removed to_numeric(errors="ignore"), which killed every read
# ═══════════════════════════════════════════════════════════════════════════════

def _with_temp_cache():
    """Context manager: point core.CACHE_DIR at a fresh temp directory."""
    class _Ctx:
        def __enter__(self):
            self._td = tempfile.TemporaryDirectory()
            self._old = core.CACHE_DIR
            core.CACHE_DIR = Path(self._td.name)
            return core.CACHE_DIR
        def __exit__(self, *exc):
            core.CACHE_DIR = self._old
            self._td.cleanup()
    return _Ctx()


def test_cache_roundtrip_preserves_dataframes():
    d = tech_company()
    d["ticker"] = "ZZTESTCACHE"
    with _with_temp_cache():
        core.save_to_cache("ZZTESTCACHE", d)
        back = core.load_from_cache("ZZTESTCACHE")
        assert back is not None, "cache round-trip returned None — cache is unreadable"
        cf = back["cashflow_df"]
        assert isinstance(cf, pd.DataFrame)
        assert cf.loc["Free Cash Flow"].max() == 1.00e11
        # Numeric dtypes matter: valuation math on object columns silently misbehaves.
        assert all(str(t).startswith("float") for t in cf.dtypes), cf.dtypes


def test_unreadable_cache_warns_and_self_heals():
    with _with_temp_cache() as cache_dir:
        p = core._cache_path("ZZTESTBAD")
        p.write_text("{ this is not valid json")
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            assert core.load_from_cache("ZZTESTBAD") is None
        assert caught, "a corrupt cache file must warn, not fail silently"
        assert not p.exists(), "corrupt cache file should be removed so it self-heals"
        assert cache_dir.exists()


def test_save_prunes_other_dates():
    with _with_temp_cache():
        stale = core.CACHE_DIR / "ZZTESTPRUNE_2001-01-01.json"
        stale.write_text("{}")
        core.save_to_cache("ZZTESTPRUNE", core.blank_manual_data())
        assert not stale.exists(), "stale cache entries should be pruned, not accumulate"


# ═══════════════════════════════════════════════════════════════════════════════
#  CURRENCY — quote vs reporting currency were never compared
# ═══════════════════════════════════════════════════════════════════════════════

def test_currency_mismatch_warns():
    d = core.blank_manual_data()
    d.update(currency="USD", financial_currency="EUR", fx_converted=False)
    core._warn_currency_mismatch(d)
    assert any("USD" in w and "EUR" in w for w in d["warnings"]), d["warnings"]


def test_matching_currency_is_silent():
    d = core.blank_manual_data()
    d.update(currency="USD", financial_currency="USD")
    core._warn_currency_mismatch(d)
    assert d["warnings"] == []


def test_fx_conversion_scales_financials():
    d = core.blank_manual_data()
    d.update(
        currency="USD", financial_currency="EUR",
        revenue=100.0, ebitda=40.0, total_debt=50.0, cash=10.0,
        eps=2.0, bvps=5.0,
        cashflow_df=cashflow([100.0, 90.0]),
    )
    real_fetch = core.fetch_fx_rate
    core.fetch_fx_rate = lambda f, t: 1.10  # type: ignore
    try:
        core._convert_financials_to_quote_currency(d)
    finally:
        core.fetch_fx_rate = real_fetch
    assert d["fx_converted"] is True
    assert abs(d["fx_rate"] - 1.10) < 1e-9
    assert abs(d["revenue"] - 110.0) < 1e-9
    assert abs(d["cashflow_df"].loc["Free Cash Flow"].iloc[0] - 110.0) < 1e-9
    assert not any("NOT comparable" in w for w in d["warnings"])
    core._warn_currency_mismatch(d)
    assert not any("NOT comparable" in w for w in d["warnings"])


def test_fx_conversion_failure_still_warns():
    d = core.blank_manual_data()
    d.update(currency="USD", financial_currency="EUR", revenue=100.0)
    real_fetch = core.fetch_fx_rate
    core.fetch_fx_rate = lambda f, t: None  # type: ignore
    try:
        core._convert_financials_to_quote_currency(d)
    finally:
        core.fetch_fx_rate = real_fetch
    assert d["fx_converted"] is False
    assert d["revenue"] == 100.0
    core._warn_currency_mismatch(d)
    assert any("NOT comparable" in w or "Could not fetch" in w for w in d["warnings"])


def test_blank_manual_data_covers_financial_data_contract():
    # blank_manual_data() must define every key on FinancialData / that
    # get_financial_data() sets, or the manual-entry and TUI paths raise KeyError.
    blank = core.blank_manual_data()
    for key in core.FinancialData.__annotations__:
        assert key in blank, f"blank_manual_data() is missing {key}"


def test_cost_of_debt_from_interest_expense():
    d = core.blank_manual_data()
    d["total_debt"] = 200.0
    # yfinance orientation: index = line items, columns = period dates
    d["income_stmt_df"] = pd.DataFrame(
        {pd.Timestamp("2024-12-31"): [10.0]},
        index=["Interest Expense"],
    )
    kd, src = core.estimate_cost_of_debt(d)
    assert src == "interest/debt"
    assert abs(kd - 0.05) < 1e-9


def test_cost_of_debt_falls_back_without_interest():
    d = core.blank_manual_data()
    d["total_debt"] = 200.0
    kd, src = core.estimate_cost_of_debt(d)
    assert kd == core.COST_OF_DEBT_FALLBACK
    assert "fallback" in src


def test_sector_medians_file_override():
    payload = {
        "as_of": "2026-07",
        "sectors": {"Technology": {"pe": 99.0}},
    }
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(payload, f)
        path = f.name
    try:
        medians, src = core.load_sector_medians(path)
        assert medians["Technology"]["pe"] == 99.0
        assert medians["Technology"]["fpe"] == 24.0  # inherited from builtin
        assert "2026-07" in src
        assert medians["default"]["pe"] == core._BUILTIN_SECTOR_MEDIANS["default"]["pe"]
    finally:
        Path(path).unlink(missing_ok=True)


def test_analyst_default_weight_excluded_from_center():
    assert core.DEFAULT_WEIGHTS["Analyst"] == 0.0
    # Three survivors within the outlier band; Analyst must not pull the center.
    res = results_from({"DCF": 80.0, "Comps": 120.0, "Analyst": 100.0})
    s = core.summarize(res, price=100.0)
    assert "Analyst" in s["kept"]
    expected = (0.35 * 80.0 + 0.25 * 120.0) / 0.60
    assert abs(s["center"] - expected) < 1e-6, s


# ═══════════════════════════════════════════════════════════════════════════════
#  AGGREGATION — the verdict used to be dragged by inapplicable methods
# ═══════════════════════════════════════════════════════════════════════════════

def test_inapplicable_methods_excluded_from_estimate():
    res = results_from({"DCF": 186.0, "Comps": 138.0, "Asset-Based": 4.5,
                        "DDM": 16.5, "Analyst": 240.0})
    s = core.summarize(res, price=200.0)
    assert set(s["kept"]) == {"DCF", "Comps", "Analyst"}
    assert {e["method"] for e in s["excluded"]} == {"Asset-Based", "DDM"}
    # The whole point: $4.50 book value must not flip an otherwise fair price.
    # With Analyst weight 0, center is weighted DCF+Comps only → still fairly valued.
    assert s["verdict"] == "FAIRLY VALUED", s


def test_agreeing_methods_are_all_kept_at_floor_band():
    res = results_from({"DCF": 100, "Comps": 104, "Asset-Based": 96,
                        "DDM": 98, "Analyst": 102})
    s = core.summarize(res, price=100.0)
    assert s["excluded"] == [], "tightly-clustered methods must not be filtered"
    assert abs(s["band_pct"] - core.FAIR_VALUE_BAND) < 1e-9, "band should sit at the floor"


def test_asset_based_kept_when_it_is_the_right_method():
    # A bank / deep-value name where book value genuinely tracks the other methods.
    res = results_from({"DCF": 55, "Comps": 60, "Asset-Based": 58,
                        "DDM": 62, "Analyst": 65})
    s = core.summarize(res, price=80.0)
    assert "Asset-Based" in s["kept"], "the filter must not blanket-penalise Asset-Based"
    assert s["verdict"] == "OVERVALUED"


def test_outlier_filter_is_symmetric():
    res = results_from({"DCF": 900, "Comps": 110, "Asset-Based": 90,
                        "DDM": 100, "Analyst": 120})
    s = core.summarize(res, price=100.0)
    assert [e["method"] for e in s["excluded"]] == ["DCF"], "a runaway DCF is an outlier too"


def test_band_widens_with_disagreement():
    tight = core.summarize(results_from({"DCF": 100, "Comps": 102, "Analyst": 98}), price=100)
    wide  = core.summarize(results_from({"DCF": 100, "Comps": 160, "Analyst": 210}), price=100)
    assert wide["band_pct"] > tight["band_pct"], "disagreement must widen the band"
    assert wide["band_pct"] <= core.FAIR_VALUE_BAND_MAX


def test_weights_move_the_verdict():
    # Previously the verdict came off the simple average, so --weights did nothing.
    res = results_from({"DCF": 60.0, "Comps": 140.0})
    dcf_heavy   = core.summarize(res, price=100.0, weights={"DCF": 0.95, "Comps": 0.05})
    comps_heavy = core.summarize(res, price=100.0, weights={"DCF": 0.05, "Comps": 0.95})
    assert dcf_heavy["center"] < comps_heavy["center"], "weights must move the estimate"


def test_summarize_handles_no_valid_results():
    s = core.summarize(results_from({"DCF": None, "Comps": None}), price=100.0)
    assert s["methods_used"] == 0 and s["verdict"] == "" and s["center"] is None


def test_filter_converges_when_median_is_dragged_by_outliers():
    # Real AAPL shape: two near-zero estimates pull the median down onto the DCF, so
    # a single pass against that median flags four of five values as outliers and has
    # to abandon the filter. Iterative removal must still isolate the real cluster.
    res = results_from({"DCF": 68.78, "Comps": 182.00, "Asset-Based": 5.02,
                        "DDM": 17.54, "Analyst": 318.81})
    s = core.summarize(res, price=333.02)
    assert set(s["kept"]) == {"DCF", "Comps", "Analyst"}, s["kept"]
    assert {e["method"] for e in s["excluded"]} == {"Asset-Based", "DDM"}


def test_filter_never_excludes_more_than_half():
    res = results_from({"DCF": 1.0, "Comps": 2.0, "Asset-Based": 100.0,
                        "DDM": 5000.0, "Analyst": 90000.0})
    s = core.summarize(res, price=100.0)
    assert len(s["excluded"]) <= len(res) // 2, "the filter must not discard the picture"


def test_filter_never_leaves_fewer_than_two():
    # Three mutually distant values: filtering would strand a single survivor, so
    # summarize() should keep them all and let the wide band express the doubt.
    s = core.summarize(results_from({"DCF": 1.0, "Comps": 100.0, "Analyst": 10000.0}), price=100)
    assert len(s["kept"]) >= 2


# ═══════════════════════════════════════════════════════════════════════════════
#  DCF — flat growth then a cliff to terminal growth inflated every valuation
# ═══════════════════════════════════════════════════════════════════════════════

def test_growth_fades_to_terminal_rate():
    path = core.growth_path(0.20, 10)
    assert len(path) == 10
    assert abs(path[0] - 0.20) < 1e-9, "year 1 grows at the input rate"
    assert abs(path[-1] - core.TERMINAL_GROWTH_RATE) < 1e-9, "final year meets terminal growth"
    assert all(a >= b for a, b in zip(path, path[1:])), "fade must be monotonic"


def test_growth_path_degenerate_horizons():
    assert core.growth_path(0.12, 1) == [0.12]
    assert len(core.growth_path(0.12, 2)) == 2


def test_fade_lowers_value_versus_flat_growth():
    d = tech_company()
    faded = core.dcf_valuation(d, 0.043)["value"]
    # Reconstruct the old flat-growth projection for comparison.
    r = core.dcf_valuation(d, 0.043)
    g, disc, yrs = r["_growth"], r["_disc"], r["_years"]
    fcf, pv = 1.00e11, 0.0
    for yr in range(1, yrs + 1):
        fcf *= (1 + g)
        pv += fcf / (1 + disc) ** yr
    tv = fcf * (1 + core.TERMINAL_GROWTH_RATE) / (disc - core.TERMINAL_GROWTH_RATE)
    flat = (pv + tv / (1 + disc) ** yrs + (d["cash"] - d["total_debt"])) / d["shares"]
    assert faded < flat, "fading growth must be more conservative than flat growth"


def test_terminal_value_dominance_warns():
    # Terminal value dominates when the horizon is short and the discount rate sits
    # close to terminal growth — then the perpetuity, not the projection, is the
    # valuation. (Counter-intuitively a *high* growth rate does not trigger this:
    # fading the rate keeps the final-year cash flow, and so the perpetuity, small.)
    d = core.blank_manual_data()
    d.update(shares=1e9, price=10.0, manual_fcf=1e8, total_debt=0.0, cash=0.0, beta=1.0)
    r = core.dcf_valuation(d, 0.043, override_growth=0.02, override_wacc=0.065, years=5)
    assert r["_terminal_share"] > core.TERMINAL_SHARE_WARN, r["_terminal_share"]
    assert any("terminal value" in w for w in r["warnings"]), r["warnings"]


def test_terminal_warning_stays_quiet_on_a_normal_horizon():
    d = tech_company()
    r = core.dcf_valuation(d, 0.043)
    assert r["_terminal_share"] < core.TERMINAL_SHARE_WARN
    assert not any("terminal value" in w for w in r["warnings"]), \
        "the terminal warning must not fire on every ordinary company"


def test_assumed_growth_is_flagged_not_presented_as_measured():
    d = core.blank_manual_data()
    d.update(shares=1e9, price=10.0, manual_fcf=1e8, total_debt=0.0, cash=0.0, beta=1.0)
    r = core.dcf_valuation(d, 0.043)
    assert r["_growth"] == core.CAGR_FALLBACK
    assert r["_growth_fallback"] is True
    assert any("placeholder" in w for w in r["warnings"]), r["warnings"]
    assert "[assumed]" in r["assumptions"]["FCF growth rate"]


def test_safe_cagr_flags_fallback_only_when_it_fired():
    assert core.safe_cagr_flagged([]) == (core.CAGR_FALLBACK, True)
    assert core.safe_cagr_flagged([1e9]) == (core.CAGR_FALLBACK, True)
    rate, fallback = core.safe_cagr_flagged([100.0, 110.0, 121.0])
    assert not fallback and abs(rate - 0.10) < 1e-6


def test_dcf_projection_computed_once_and_consistently():
    d = tech_company()
    r = core.dcf_valuation(d, 0.043)
    enterprise = r["_pv_fcfs"] + r["_pv_terminal"]
    recomputed = (enterprise + r["_net_cash"]) / d["shares"]
    assert abs(recomputed - r["value"]) < 1e-6, "reported internals must reproduce the value"


def test_sensitivity_axis_stays_distinct_for_declining_growth():
    # A negative base CAGR used to clamp all five offsets onto the floor, producing a
    # 5x5 grid of five identical rows.
    axis = core._sensitivity_axis(-0.039, [-0.04, -0.02, 0.0, 0.02, 0.04], floor=-0.20)
    assert len(set(axis)) == 5, axis
    assert min(axis) >= -0.20


def test_sensitivity_axis_shifts_rather_than_clips_at_the_floor():
    axis = core._sensitivity_axis(-0.19, [-0.04, -0.02, 0.0, 0.02, 0.04], floor=-0.20)
    assert len(set(axis)) == 5, axis
    assert abs(min(axis) - (-0.20)) < 1e-9, "window should start exactly at the floor"


def test_sensitivity_grid_has_distinct_rows_for_declining_company():
    d = core.blank_manual_data()
    d.update(shares=1e9, price=10.0, total_debt=0.0, cash=0.0, beta=1.0,
             cashflow_df=cashflow([7.0e8, 8.0e8, 9.0e8, 1.0e9]))   # FCF falling
    r = core.dcf_valuation(d, 0.043)
    assert r["_growth"] < 0, "fixture should produce a negative CAGR"
    grid = core.dcf_sensitivity(d, r["_growth"], r["_disc"], 10)
    assert len(set(grid.index)) == 5, f"collapsed growth axis: {list(grid.index)}"
    assert grid.iloc[0].tolist() != grid.iloc[-1].tolist(), "rows must actually differ"


# ═══════════════════════════════════════════════════════════════════════════════
#  STATEMENT HELPERS — _first trusted column order, _col_at sorted it
# ═══════════════════════════════════════════════════════════════════════════════

def test_first_and_col_at_agree_on_most_recent():
    ascending = pd.DataFrame(
        {pd.Timestamp("2022-09-30"): [50.0], pd.Timestamp("2025-09-30"): [100.0]},
        index=["Total Assets"])
    assert core._first(ascending, ["Total Assets"]) == 100.0
    assert core._col_at(ascending, ["Total Assets"], 0) == 100.0
    assert core._col_at(ascending, ["Total Assets"], 1) == 50.0


def test_label_aliases_are_tried_in_order():
    df = pd.DataFrame({pd.Timestamp("2025-09-30"): [42.0]}, index=["Total Liabilities"])
    assert core._first(df, ["Total Liabilities Net Minority Interest", "Total Liabilities"]) == 42.0
    assert core._first(df, ["Nonexistent Label"]) is None


# ═══════════════════════════════════════════════════════════════════════════════
#  PIOTROSKI — missing inputs were silently scored as failures
# ═══════════════════════════════════════════════════════════════════════════════

def test_piotroski_scores_against_computable_signals():
    inc = pd.DataFrame({pd.Timestamp("2025-09-30"): [3.0e10, 1.7e11, 4.0e11],
                        pd.Timestamp("2024-09-30"): [2.5e10, 1.6e11, 3.8e11]},
                       index=["Net Income", "Gross Profit", "Total Revenue"])
    bs = pd.DataFrame({pd.Timestamp("2025-09-30"): [3.5e11],
                       pd.Timestamp("2024-09-30"): [3.4e11]}, index=["Total Assets"])
    cf = pd.DataFrame({pd.Timestamp("2025-09-30"): [1.0e11],
                       pd.Timestamp("2024-09-30"): [9.0e10]}, index=["Operating Cash Flow"])
    p = core._piotroski({"income_stmt_df": inc, "balance_sheet_df": bs, "cashflow_df": cf})
    assert p["max"] == len(p["signals"]), "denominator must be the computable signals"
    assert p["max"] < p["possible"], "this fixture deliberately omits some inputs"
    assert p["missing"] == p["possible"] - p["max"]
    assert p["score"] <= p["max"]


def test_piotroski_label_scales_with_denominator():
    assert core.piotroski_label({"score": 6, "max": 6}) == "strong"
    assert core.piotroski_label({"score": 3, "max": 6}) == "weak"
    assert core.piotroski_label({"score": 7, "max": 9}) == "strong"
    assert core.piotroski_label({}) == "n/a"


def test_piotroski_returns_none_without_statements():
    assert core._piotroski({"income_stmt_df": None, "balance_sheet_df": None,
                            "cashflow_df": None}) is None


# ═══════════════════════════════════════════════════════════════════════════════
#  COMPS — a flat mean gave earnings two votes and let one multiple dominate
# ═══════════════════════════════════════════════════════════════════════════════

def test_comps_does_not_double_count_earnings():
    d = core.blank_manual_data()
    d.update(sector="Technology", price=100.0, shares=1e9,
             eps=5.0, feps=5.0, revenue=2e10, ebitda=6e9, bvps=20.0,
             total_debt=0.0, cash=0.0)
    r = core.comps_valuation(d)
    buckets = r["_bucket_values"]
    assert set(buckets) == {"Earnings", "EBITDA", "Sales", "Book"}
    # Both P/E variants collapse into the single Earnings bucket.
    assert len(r["component_values"]) == 5 and len(buckets) == 4


def test_comps_headline_resists_one_extreme_multiple():
    d = core.blank_manual_data()
    d.update(sector="Technology", price=100.0, shares=1e9, eps=5.0, feps=5.0,
             ebitda=6e9, bvps=20.0, total_debt=0.0, cash=0.0,
             revenue=5e11)                       # absurd revenue -> huge P/S value
    r = core.comps_valuation(d)
    mean_of_all = sum(r["component_values"].values()) / len(r["component_values"])
    assert r["value"] < mean_of_all, "median must resist the outlying P/S estimate"


def test_comps_skipped_without_inputs():
    d = core.blank_manual_data()
    d.update(price=100.0, shares=1e9)
    r = core.comps_valuation(d)
    assert r["value"] is None and r["warnings"]


# ═══════════════════════════════════════════════════════════════════════════════
#  EXPORT
# ═══════════════════════════════════════════════════════════════════════════════

def test_export_csv_keeps_legitimate_zeros():
    batch = [{"data": {"ticker": "X", "name": "X", "price": 0.0, "sector": "default"},
              "results": results_from({m: 0.0 for m in
                                       ["DCF", "Comps", "Asset-Based", "DDM", "Analyst"]})}]
    row = core.export_csv(batch).splitlines()[1]
    assert ",,," not in row, f"0.0 was written as an empty cell: {row}"
    assert row.count("0.0000") == 6


def test_export_record_matches_displayed_summary():
    d = tech_company()
    res = core.run_all_methods(d, 0.043)
    rec = core.build_export_record(d, res, 0.043)
    s = core.summarize(res, price=d["price"])
    assert rec["verdict"] == s["verdict"], "logged verdict must match the displayed one"
    assert abs(rec["fair_value_center"] - round(s["center"], 4)) < 1e-6
    assert rec["methods_excluded"] == "; ".join(e["method"] for e in s["excluded"])


def test_append_log_aligns_to_existing_header():
    d = tech_company()
    res = core.run_all_methods(d, 0.043)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "log.csv"
        core.append_export_csv([{"data": d, "results": res}], 0.043, path=path)
        core.append_export_csv([{"data": d, "results": res}], 0.043, path=path)
        lines = path.read_text().splitlines()
        assert len(lines) == 3, "one header + two appended rows"
        assert lines[1].count(",") == lines[2].count(",") == lines[0].count(",")


def test_append_log_warns_when_old_header_drops_columns():
    d = tech_company()
    res = core.run_all_methods(d, 0.043)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "old.csv"
        path.write_text("ticker,price\n")          # header from an older version
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always")
            core.append_export_csv([{"data": d, "results": res}], 0.043, path=path)
        assert caught, "dropping columns to fit an old header must warn"


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD CONTRACT — methods report missing inputs, they never raise
# ═══════════════════════════════════════════════════════════════════════════════

def test_all_methods_survive_a_fully_empty_data_dict():
    d = core.blank_manual_data()
    for r in core.run_all_methods(d, 0.043):
        assert r["value"] is None, f"{r['method']} invented a value from nothing"
        assert r["warnings"], f"{r['method']} gave no reason for skipping"


def test_confidence_label_covers_every_method():
    d = tech_company()
    for r in core.run_all_methods(d, 0.043):
        assert core.confidence_label(r, d) in {"HIGH", "MED", "LOW", "—", "MANUAL INPUT"}


def test_manual_data_is_graded_as_manual():
    d = core.blank_manual_data()
    d.update(shares=1e9, price=10.0, manual_fcf=1e8, beta=1.0)
    r = core.dcf_valuation(d, 0.043)
    assert core.confidence_label(r, d) == "MANUAL INPUT"


def test_ddm_excludes_partial_current_year():
    # A stub year-to-date payment must not drag the CAGR negative.
    idx = pd.to_datetime([f"{y}-03-01" for y in range(2019, 2027)])
    divs = pd.Series([1.0, 1.1, 1.2, 1.3, 1.4, 1.5, 1.6, 0.1], index=idx)
    d = core.blank_manual_data()
    d.update(div_rate=1.6, beta=1.0, dividends=divs)
    r = core.ddm_valuation(d, 0.043)
    assert r["_g"] > 0, "the partial current year should be excluded from dividend growth"


# ═══════════════════════════════════════════════════════════════════════════════
#  RUNNER
# ═══════════════════════════════════════════════════════════════════════════════

def main() -> int:
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failures = []
    for name, fn in tests:
        try:
            fn()
            print(f"  \033[32m✔\033[0m {name}")
        except AssertionError as exc:
            failures.append((name, f"assertion failed: {exc}"))
            print(f"  \033[31m✘\033[0m {name}")
        except Exception as exc:                       # noqa: BLE001 - report, don't mask
            failures.append((name, f"{type(exc).__name__}: {exc}"))
            print(f"  \033[31m✘\033[0m {name}  ({type(exc).__name__})")

    print(f"\n{len(tests) - len(failures)}/{len(tests)} passed")
    for name, why in failures:
        print(f"\n\033[31mFAIL\033[0m {name}\n     {why}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
