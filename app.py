#!/usr/bin/env python3
"""
Stock Intrinsic Value Calculator — Graphical Interface (Streamlit)

Two modes:
  - Fetch from internet: enter a ticker/company name, data is pulled from
    Yahoo Finance and all five valuation methods are computed.
  - Manual input: type in every variable by hand and the same five methods
    (DCF, Comps, Asset-Based, DDM, Analyst Consensus) are computed from them.

Run with:  python3 -m streamlit run app.py
"""

import math

import numpy as np
import pandas as pd
import streamlit as st

import core

st.set_page_config(page_title="Stock Intrinsic Value Calculator", page_icon="📈", layout="wide")


# ═══════════════════════════════════════════════════════════════════════════════
#  CACHED DATA FETCHING
# ═══════════════════════════════════════════════════════════════════════════════

@st.cache_data(show_spinner=False, ttl=3600)
def cached_resolve_ticker(query: str) -> str | None:
    return core.resolve_ticker(query)


@st.cache_data(show_spinner=False, ttl=3600)
def cached_risk_free_rate() -> float:
    return core.fetch_risk_free_rate()


@st.cache_data(show_spinner=False, ttl=3600)
def cached_financial_data(ticker: str) -> dict:
    cached = core.load_from_cache(ticker)
    if cached:
        return cached
    data = core.get_financial_data(ticker)
    core.save_to_cache(ticker, data)
    return data


# ═══════════════════════════════════════════════════════════════════════════════
#  DISPLAY HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def pct_color(pct: float) -> str:
    if pct > 5:  return "#1a7f37"   # green
    if pct < -5: return "#cf222e"   # red
    return "#9a6700"                # amber


# ═══════════════════════════════════════════════════════════════════════════════
#  RESULTS RENDERING (shared by both modes)
# ═══════════════════════════════════════════════════════════════════════════════

def render_results(
    data: dict, results: list[dict], rf: float, weights: dict[str, float],
    years: int, show_sensitivity: bool = True, show_quality: bool = True,
) -> None:
    price = data.get("price")

    # ── Header ───────────────────────────────────────────────────────────────
    cols = st.columns([3, 1, 1, 1])
    cols[0].markdown(f"### {data['name']}  `{data['ticker']}`")
    cols[1].metric("Price", f"${price:,.2f}" if price else "—")
    cols[2].metric("Sector", data.get("sector", "—"))
    cols[3].metric("Risk-free rate", f"{rf:.2%}")

    if data.get("currency") and data.get("financial_currency") \
            and data["currency"] != data["financial_currency"]:
        if data.get("fx_converted") and data.get("fx_rate"):
            st.info(
                f"Financials converted from **{data['financial_currency']}** → "
                f"**{data['currency']}** at {data['fx_rate']:.4f} "
                f"{data['currency']}/{data['financial_currency']}."
            )
        else:
            st.error(
                f"**Currency mismatch** — price is in {data['currency']} but financials are "
                f"reported in {data['financial_currency']}. FX rate unavailable, so values "
                "were not converted and the comparison below is unreliable."
            )

    # ── Results table ────────────────────────────────────────────────────────
    rows = []
    for r in results:
        val = r["value"]
        if val is None or val <= 0:
            note = "; ".join(r["warnings"]) if r["warnings"] else "N/A"
            rows.append({
                "Method": r["method"], "Fair Value": np.nan,
                "Confidence": "—", "vs. Market": np.nan, "Notes": note,
            })
            continue
        conf = core.confidence_label(r, data)
        pct = (val - price) / price * 100 if price else np.nan
        items = [(k, v) for k, v in r["assumptions"].items()
                 if k not in ("Source", "Sector", "Projection years")]
        notes = "  |  ".join(f"{k}: {v}" for k, v in items[:3])
        rows.append({
            "Method": r["method"], "Fair Value": val,
            "Confidence": conf, "vs. Market": pct, "Notes": notes,
        })

    df = pd.DataFrame(rows)

    def style_row(row):
        styles = [""] * len(row)
        if pd.notna(row["vs. Market"]):
            styles[df.columns.get_loc("vs. Market")] = (
                f"color: {pct_color(row['vs. Market'])}; font-weight: 600"
            )
        return styles

    fmt = {
        "Fair Value": lambda v: f"${v:,.2f}" if pd.notna(v) else "N/A",
        "vs. Market": lambda v: f"{v:+.1f}%" if pd.notna(v) else "—",
    }
    st.subheader("Valuation Results")
    st.dataframe(
        df.style.apply(style_row, axis=1).format(fmt),
        use_container_width=True, hide_index=True,
    )

    chart_df = df.dropna(subset=["Fair Value"])[["Method", "Fair Value"]].set_index("Method")
    if not chart_df.empty:
        if price:
            # Draw the market price as an actual series so the caption isn't lying —
            # it previously promised a "dashed reference" line that was never rendered.
            chart_df = chart_df.assign(**{"Market price": price})
        st.bar_chart(chart_df)
        if price:
            st.caption(f"Current market price: **${price:,.2f}** (second series)")

    # ── DCF sensitivity ──────────────────────────────────────────────────────
    if show_sensitivity:
        dcf_res = next((r for r in results if r["method"] == "DCF" and r["value"]), None)
        if dcf_res:
            sg = dcf_res.get("_growth", 0.05)
            sd = dcf_res.get("_disc", 0.09)
            sens = core.dcf_sensitivity(data, sg, sd, years)
            if not sens.empty:
                st.subheader("DCF Sensitivity — fair value per share")
                st.caption("Rows = FCF growth rate, columns = WACC. "
                           "Green = above current price, red = below, amber = within ±5%.")

                def style_cell(v):
                    if v is None or (isinstance(v, float) and math.isnan(v)) or v <= 0:
                        return "color: #999"
                    if not price:
                        return ""
                    pct = (v - price) / price * 100
                    return f"color: {pct_color(pct)}; font-weight: 600"

                sens_styler = sens.style.map(style_cell).format(
                    lambda v: f"${v:,.0f}" if v and not (isinstance(v, float) and math.isnan(v)) else "—"
                )
                st.dataframe(sens_styler, use_container_width=True)

    # ── Assumptions ──────────────────────────────────────────────────────────
    with st.expander("Assumptions by method"):
        for r in results:
            if not r.get("assumptions"):
                continue
            st.markdown(f"**{r['method']}**")
            assump_df = pd.DataFrame(
                [(k, v) for k, v in r["assumptions"].items() if not k.startswith("_")],
                columns=["Assumption", "Value"],
            )
            st.dataframe(assump_df, use_container_width=True, hide_index=True)

    # ── Quality metrics ──────────────────────────────────────────────────────
    if show_quality:
        w_rate = next(
            (r.get("_disc", 0.09) for r in results if r["method"] == "DCF" and r.get("_disc")),
            core.calc_wacc(data, rf),
        )
        metrics = core.compute_quality_metrics(data, w_rate)
        if metrics:
            st.subheader("Quality Metrics")
            if "roic" in metrics:
                roic, spread = metrics["roic"], metrics["roic_spread"]
                desc = "value creation" if spread > 0 else "value destruction"
                st.write(f"**ROIC:** {roic:.1%}  (WACC spread: {spread:+.1%} — {desc})")
            if "gross_margin_latest" in metrics:
                gm, trend = metrics["gross_margin_latest"], metrics["gross_margin_trend"]
                sym = "↑" if trend > 0.005 else ("↓" if trend < -0.005 else "→")
                st.write(f"**Gross margin:** {gm:.1%}  ({sym} {trend:+.1%} trend)")
            if "piotroski" in metrics:
                p = metrics["piotroski"]
                note = (f" — {p['missing']} of 9 signal(s) not computable from the "
                        "available statements") if p["missing"] else ""
                st.write(f"**Piotroski F-Score:** {p['score']}/{p['max']} "
                         f"({core.piotroski_label(p)}){note}")
                sig_df = pd.DataFrame(p["signals"].items(), columns=["Signal", "Result"])
                st.dataframe(sig_df, use_container_width=True, hide_index=True)
            if "pct_institutional" in metrics:
                st.write(f"**Institutional ownership:** {metrics['pct_institutional']:.1%}")
            if "pct_insider" in metrics:
                st.write(f"**Insider ownership:** {metrics['pct_insider']:.1%}")

    # ── Summary & verdict ────────────────────────────────────────────────────
    s = core.summarize(results, price=price, weights=weights)
    if s["methods_used"]:
        low, high = s["low"], s["high"]

        st.subheader("Summary")
        m = st.columns(4)
        m[0].metric("Methods used", str(s["methods_used"]))
        m[1].metric("Fair value estimate", f"${s['center']:,.2f}",
                    help="Weighted average of the methods that survived the outlier "
                         "filter. This is what the verdict is measured against.")
        m[2].metric("Simple average", f"${s['simple_average']:,.2f}",
                    help="Unweighted mean of every method, including any excluded as "
                         "outliers. Shown for reference; not used for the verdict.")
        m[3].metric(f"Fair value range (±{s['band_pct']:.0%})", f"${low:,.2f} – ${high:,.2f}")

        if s["excluded"]:
            dropped = ", ".join(f"**{e['method']}** (${e['value']:,.2f})" for e in s["excluded"])
            st.caption(
                f"Excluded from the estimate as structurally inapplicable to this company: "
                f"{dropped}. They sit more than {core.OUTLIER_RATIO:g}× away from the median "
                "of the other methods. Their values are still shown in the table above."
            )
        if s["band_pct"] > core.FAIR_VALUE_BAND + 1e-9:
            st.caption(f"Band widened from ±{core.FAIR_VALUE_BAND:.0%} to "
                       f"±{s['band_pct']:.0%} because the remaining methods disagree — "
                       "the verdict below is correspondingly weak.")

        if price:
            if s["verdict"] == "UNDERVALUED":
                margin = (low / price - 1) * 100
                st.success(f"**UNDERVALUED** — price (${price:,.2f}) is {margin:.1f}% below "
                            f"the fair value floor (${low:,.2f}).")
            elif s["verdict"] == "OVERVALUED":
                premium = (price / high - 1) * 100
                st.error(f"**OVERVALUED** — price (${price:,.2f}) is {premium:.1f}% above "
                         f"the fair value ceiling (${high:,.2f}).")
            else:
                st.warning(f"**FAIRLY VALUED** — price (${price:,.2f}) is within the estimated "
                           f"range (${low:,.2f} – ${high:,.2f}).")
        else:
            st.info(f"Estimated fair value range: ${low:,.2f} – ${high:,.2f}")
    else:
        st.error("Not enough valid results to produce a fair value range.")

    # ── Warnings ─────────────────────────────────────────────────────────────
    all_warnings = data.get("warnings", []) + [w for r in results for w in r.get("warnings", [])]
    if all_warnings:
        with st.expander(f"⚠️ Warnings ({len(all_warnings)})"):
            for w in all_warnings:
                st.write(f"- {w}")


def render_batch_table(batch: list[dict]) -> None:
    methods = ["DCF", "Comps", "Asset-Based", "DDM", "Analyst"]
    rows = []
    for item in batch:
        d, res = item["data"], item["results"]
        price = d.get("price") or 0
        row: dict = {"Ticker": d["ticker"], "Price": price}
        for m in methods:
            r = next((r for r in res if r["method"] == m), None)
            row[m] = r["value"] if r and r["value"] and r["value"] > 0 else np.nan
        s = core.summarize(res, price=price)
        row["Estimate"] = s["center"] if s["center"] else np.nan
        row["Verdict"] = {"UNDERVALUED": "UNDER", "OVERVALUED": "OVER",
                          "FAIRLY VALUED": "FAIR"}.get(s["verdict"], "—")
        rows.append(row)

    df = pd.DataFrame(rows)
    fmt = {c: (lambda v: f"${v:,.2f}" if pd.notna(v) else "—") for c in ["Price", *methods, "Estimate"]}
    st.subheader("Batch Comparison")
    st.dataframe(df.style.format(fmt), use_container_width=True, hide_index=True)
    st.caption("**Estimate** is the weighted average of the methods that survived the "
               "outlier filter, which is what **Verdict** is measured against.")


def render_log_export(batch: list[dict], rf: float, weights: dict[str, float], key: str) -> None:
    """Append-to-CSV control: a path input + button that adds one row per company
    in `batch` to the shared, growing log file (see core.append_export_csv)."""
    st.markdown("**Append to running log** — adds one row per company to a single CSV that grows over time.")
    c1, c2 = st.columns([3, 1])
    path = c1.text_input("Log file path", value=str(core.default_log_path()),
                         key=f"logpath_{key}",
                         help="A single CSV that accumulates a new line every time you export. "
                              "Override the default with the STOCK_VALUE_LOG env var.")
    if c2.button("➕ Append to log", key=f"logbtn_{key}", use_container_width=True):
        try:
            target = core.append_export_csv(batch, rf, path=path or None, weights=weights)
            st.success(f"Appended {len(batch)} row(s) to `{target}`.")
        except Exception as exc:
            st.error(f"Could not write log: {exc}")


# ═══════════════════════════════════════════════════════════════════════════════
#  SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════════

st.sidebar.title("📈 Stock Valuation")
mode = st.sidebar.radio("Mode", ["Fetch from internet", "Manual input"])

st.sidebar.divider()
st.sidebar.subheader("Display settings")
years = st.sidebar.number_input("DCF projection years", min_value=1, max_value=30, value=core.DCF_YEARS)
show_sensitivity = st.sidebar.checkbox("Show DCF sensitivity table", value=True)
show_quality = st.sidebar.checkbox("Show quality metrics", value=True)

with st.sidebar.expander("Method weights (weighted average)"):
    st.caption("Analyst defaults to 0 — street targets are shown but excluded from the fair-value center unless you raise this.")
    weights = {
        "DCF":         st.slider("DCF",          0.0, 1.0, core.DEFAULT_WEIGHTS["DCF"], 0.05),
        "Comps":       st.slider("Comps",        0.0, 1.0, core.DEFAULT_WEIGHTS["Comps"], 0.05),
        "Asset-Based": st.slider("Asset-Based",  0.0, 1.0, core.DEFAULT_WEIGHTS["Asset-Based"], 0.05),
        "DDM":         st.slider("DDM",          0.0, 1.0, core.DEFAULT_WEIGHTS["DDM"], 0.05),
        "Analyst":     st.slider("Analyst",      0.0, 1.0, float(core.DEFAULT_WEIGHTS["Analyst"]), 0.05),
    }


# ═══════════════════════════════════════════════════════════════════════════════
#  MODE 1 — FETCH FROM INTERNET
# ═══════════════════════════════════════════════════════════════════════════════

if mode == "Fetch from internet":
    st.title("📈 Stock Intrinsic Value Calculator")
    st.caption("Fetches live market & financial data from Yahoo Finance and estimates fair value "
               "with five methods: DCF, Comps, Asset-Based, DDM, Analyst Consensus.")

    query = st.text_input(
        "Ticker symbol(s) or company name(s)",
        placeholder="e.g. AAPL  or  AAPL, MSFT, GOOGL",
    )

    c1, c2, c3 = st.columns([1, 1, 2])
    use_cache = c1.checkbox("Use cached data (24h)", value=True)
    override_growth_on = c2.checkbox("Override FCF growth")
    growth_override = None
    wacc_override = None
    if override_growth_on:
        growth_override = c2.number_input("FCF growth rate (%)", value=8.0, step=0.5) / 100
    override_wacc_on = c3.checkbox("Override WACC")
    if override_wacc_on:
        wacc_override = c3.number_input("WACC (%)", value=9.0, step=0.5) / 100

    analyze = st.button("Analyze", type="primary")

    if analyze:
        queries = [q.strip() for q in query.replace(",", " ").split() if q.strip()]
        if not queries:
            st.warning("Enter at least one ticker symbol or company name.")
        else:
            with st.spinner("Fetching risk-free rate…"):
                rf = cached_risk_free_rate()
            st.caption(f"Risk-free rate: {rf:.2%}")

            batch = []
            for q in queries:
                with st.spinner(f"Resolving '{q}'…"):
                    ticker = cached_resolve_ticker(q)
                if not ticker:
                    st.error(f"Could not resolve '{q}' — skipped.")
                    continue
                with st.spinner(f"Fetching data for {ticker}…"):
                    if use_cache:
                        data = cached_financial_data(ticker)
                    else:
                        data = core.get_financial_data(ticker)
                        core.save_to_cache(ticker, data)
                if not data.get("price"):
                    st.error(f"No price data for {ticker} — skipped.")
                    continue
                results = core.run_all_methods(
                    data, rf,
                    override_growth=growth_override,
                    override_wacc=wacc_override,
                    years=years,
                )
                batch.append({"data": data, "results": results})

            for item in batch:
                st.divider()
                render_results(item["data"], item["results"], rf, weights, years,
                                show_sensitivity, show_quality)

            if len(batch) > 1:
                st.divider()
                render_batch_table(batch)

            if batch:
                st.divider()
                d1, d2 = st.columns(2)
                d1.download_button("Download JSON", core.export_json(batch),
                                    file_name="valuation.json", mime="application/json")
                d2.download_button("Download CSV", core.export_csv(batch),
                                    file_name="valuation.csv", mime="text/csv")
                render_log_export(batch, rf, weights, key="fetch")


# ═══════════════════════════════════════════════════════════════════════════════
#  MODE 2 — MANUAL INPUT
# ═══════════════════════════════════════════════════════════════════════════════

else:
    st.title("📈 Stock Intrinsic Value Calculator — Manual Input")
    st.caption("Enter every input by hand. All five methods (DCF, Comps, Asset-Based, DDM, "
               "Analyst Consensus) are computed from these values, exactly as in the "
               "fetch-from-internet mode.")

    sector_options = [s for s in core.SECTOR_MEDIANS if s != "default"] + ["Custom"]

    with st.form("manual_form"):
        st.subheader("Company & market data")
        c1, c2, c3 = st.columns(3)
        name = c1.text_input("Company name (optional)", value="")
        sector = c2.selectbox("Sector", sector_options,
                               index=sector_options.index("Technology"))
        price = c3.number_input("Current share price ($)", min_value=0.0, value=100.0, step=1.0)

        c1, c2, c3 = st.columns(3)
        shares_m = c1.number_input("Shares outstanding (millions)", min_value=0.0, value=1000.0, step=1.0)
        beta = c2.number_input("Beta", value=1.0, step=0.05,
                                help="Used for Cost of Equity via CAPM (DCF and DDM)")
        rf_pct = c3.number_input("Risk-free rate (%)", value=core.RF_FALLBACK * 100, step=0.1,
                                  help="10-year Treasury yield is ~4.5%")

        c1, c2 = st.columns(2)
        debt_m = c1.number_input("Total debt ($M)", min_value=0.0, value=0.0, step=10.0)
        cash_m = c2.number_input("Cash & equivalents ($M)", min_value=0.0, value=0.0, step=10.0)

        st.divider()
        st.subheader("1. Discounted Cash Flow (DCF)")
        c1, c2 = st.columns(2)
        fcf_m = c1.number_input("Base annual Free Cash Flow ($M)", value=0.0, step=10.0,
                                 help="Operating cash flow minus capital expenditure, most recent year")
        growth_pct = c2.number_input("FCF growth rate (%)", value=5.0, step=0.5,
                                      help="Projected annual FCF growth for the projection period")

        wacc_override_on = st.checkbox("Override WACC (otherwise computed via CAPM from beta, "
                                        "risk-free rate, debt and market cap)")
        wacc_pct = None
        if wacc_override_on:
            wacc_pct = st.number_input("WACC (%)", value=9.0, step=0.5)

        st.divider()
        st.subheader("2. Comparable Company Analysis (Comps)")
        c1, c2, c3, c4 = st.columns(4)
        eps  = c1.number_input("Trailing EPS ($)", value=0.0, step=0.1)
        feps = c2.number_input("Forward EPS ($)", value=0.0, step=0.1)
        revenue_m = c3.number_input("Revenue ($M)", value=0.0, step=10.0)
        ebitda_m  = c4.number_input("EBITDA ($M)", value=0.0, step=10.0)

        custom_medians = None
        if sector == "Custom":
            st.markdown("**Custom valuation multiples**")
            c1, c2, c3, c4, c5 = st.columns(5)
            custom_medians = {
                "pe":        c1.number_input("P/E", value=18.0, step=0.5),
                "fpe":       c2.number_input("Forward P/E", value=15.0, step=0.5),
                "ev_ebitda": c3.number_input("EV/EBITDA", value=12.0, step=0.5),
                "ps":        c4.number_input("P/S", value=2.0, step=0.1),
                "pb":        c5.number_input("P/B", value=2.5, step=0.1),
            }
        else:
            med = core.SECTOR_MEDIANS[sector]
            st.caption("Sector median multiples used for Comps: " +
                       ", ".join(f"{k.upper()} {v:.1f}×" for k, v in med.items()))

        st.divider()
        st.subheader("3. Asset-Based Valuation")
        c1, c2 = st.columns(2)
        bvps  = c1.number_input("Book value per share ($)", value=0.0, step=0.5)
        tbvps = c2.number_input("Tangible book value per share ($, optional)", value=0.0, step=0.5,
                                 help="Book value minus goodwill/intangibles per share. "
                                      "Leave at 0 to use book value for both.")

        st.divider()
        st.subheader("4. Dividend Discount Model (DDM)")
        c1, c2 = st.columns(2)
        div_rate = c1.number_input("Trailing annual dividend per share ($)", value=0.0, step=0.05)
        div_growth_pct = c2.number_input("Dividend growth rate (%)", value=4.0, step=0.5)

        st.divider()
        st.subheader("5. Analyst Consensus")
        c1, c2, c3, c4 = st.columns(4)
        analyst_mean  = c1.number_input("Mean target price ($)", value=0.0, step=1.0)
        analyst_high  = c2.number_input("High target ($)", value=0.0, step=1.0)
        analyst_low   = c3.number_input("Low target ($)", value=0.0, step=1.0)
        analyst_count = c4.number_input("# analysts", min_value=0, value=0, step=1)

        with st.expander("Optional — ownership (used in quality metrics)"):
            c1, c2 = st.columns(2)
            pct_inst    = c1.number_input("Institutional ownership (%)", min_value=0.0, max_value=100.0, value=0.0, step=1.0)
            pct_insider = c2.number_input("Insider ownership (%)", min_value=0.0, max_value=100.0, value=0.0, step=1.0)

        submitted = st.form_submit_button("Calculate", type="primary")

    if submitted:
        data = core.blank_manual_data()
        data["name"]     = name or "Manual Entry"
        data["sector"]   = sector if sector != "Custom" else "default"
        data["price"]    = price or None
        data["shares"]   = shares_m * 1e6 if shares_m else None
        data["mktcap"]   = price * shares_m * 1e6 if price and shares_m else None
        data["beta"]     = beta
        data["total_debt"] = debt_m * 1e6
        data["cash"]       = cash_m * 1e6
        data["eps"]      = eps or None
        data["feps"]     = feps or None
        data["revenue"]  = revenue_m * 1e6 or None
        data["ebitda"]   = ebitda_m * 1e6 or None
        data["bvps"]     = bvps or None
        data["tangible_bvps"] = tbvps or None
        data["div_rate"] = div_rate or 0.0
        data["manual_div_growth"] = div_growth_pct / 100
        data["manual_fcf"] = fcf_m * 1e6 if fcf_m else None
        data["analyst_mean"]  = analyst_mean or None
        data["analyst_high"]  = analyst_high or None
        data["analyst_low"]   = analyst_low or None
        data["analyst_count"] = int(analyst_count)
        data["pct_institutional"] = pct_inst / 100 if pct_inst else None
        data["pct_insider"]       = pct_insider / 100 if pct_insider else None
        if custom_medians:
            data["custom_medians"] = custom_medians

        rf = rf_pct / 100
        results = core.run_all_methods(
            data, rf,
            override_growth=growth_pct / 100,
            override_wacc=(wacc_pct / 100 if wacc_pct is not None else None),
            years=years,
        )

        st.divider()
        render_results(data, results, rf, weights, years, show_sensitivity, show_quality)

        st.divider()
        d1, d2 = st.columns(2)
        batch = [{"data": data, "results": results}]
        d1.download_button("Download JSON", core.export_json(batch),
                            file_name="valuation.json", mime="application/json")
        d2.download_button("Download CSV", core.export_csv(batch),
                            file_name="valuation.csv", mime="text/csv")
        render_log_export(batch, rf, weights, key="manual")
