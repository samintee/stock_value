# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A stock intrinsic value calculator with three front ends (a Rich CLI, an interactive
Textual TUI, and a Streamlit GUI) sharing one valuation engine. Given a ticker or company
name, it fetches financials from Yahoo Finance
(`yfinance`) and computes fair value five different ways: DCF, Comparable Company Analysis
(Comps), Asset-Based, Dividend Discount Model (DDM), and Analyst Consensus.

See `USER_GUIDE.md` for the full user-facing explanation of every method, formula, and
hardcoded assumption — it's the canonical reference for *what the numbers mean*.
`business_valuation_guide.md` is a standalone education guide to the valuation methods
themselves (theory, worked examples, data sources) — its SteadyBrew worked example is
verified against `core.run_all_methods`, so keep its numbers in sync if valuation
behaviour changes. This file covers how to work on the code itself.

## Commands

```bash
pip install -r requirements.txt        # deps: yfinance, rich, numpy, pandas, streamlit, textual

python3 valuation.py                   # CLI, interactive prompt
python3 valuation.py AAPL              # CLI, single ticker
python3 valuation.py AAPL MSFT GOOGL   # CLI, batch comparison
python3 valuation.py AAPL --json       # machine-readable output
python3 valuation.py AAPL --csv
python3 valuation.py AAPL KO --log     # append a row per ticker to the shared CSV log

python3 tui.py                         # interactive TUI (live-editable fields)
python3 tui.py AAPL                    # TUI, load a ticker on start

python3 -m streamlit run app.py        # GUI (localhost:8501)
```

```bash
python3 test_core.py                   # regression suite — no pytest, no network
```

`test_core.py` is the first check for any change to `core.py`. It is deliberately
dependency-free (plain asserts + a small runner) and driven entirely by synthetic data
dicts, so it runs anywhere the tool does. Each test names the defect it pins down —
**add a case when you change valuation behaviour**, especially in `summarize`,
`_split_outliers`, `growth_path`, or `_piotroski`. Cache tests isolate
`core.CACHE_DIR` to a tempfile so they never touch `~/.stock_value_cache`.

`test_tui.py` drives `tui.py` headlessly via Textual's `App.run_test()` pilot.

There is no linter or type-checker configured. Beyond the suite, verify changes by running
the CLI against a real ticker (e.g. `AAPL`) and a dividend payer (e.g. `KO`) to exercise
DDM, plus `--no-cache` to confirm live-fetch paths still work — and an ADR (e.g. `SAP`)
to exercise FX conversion.

## Architecture

**`core.py`** — all data fetching and valuation math, with zero CLI/UI code. All three
front ends (`valuation.py`, `app.py`, `tui.py`) import from it and must stay in sync with
any signature changes.
Structure, top to bottom:

- **Cache** — `load_from_cache`/`save_to_cache` serialize the fetched data dict (including
  raw `DataFrame`/`Series` objects like the cash flow statement) to
  `~/.stock_value_cache/{TICKER}_{DATE}.json`, TTL 24h (`CACHE_TTL`).
- **Data fetching** — `get_financial_data(ticker)` returns one dict with every field every
  valuation method needs (price, shares, sector, EPS, debt/cash, the three financial
  statement DataFrames, dividends, analyst targets, ownership %). This dict shape is the
  central contract in the codebase — `blank_manual_data()` / `FinancialData` (used by
  both the GUI's manual-entry mode and `tui.py`) must mirror every key `get_financial_data`
  defines; `test_blank_manual_data_covers_financial_data_contract` enforces that.
- **Five valuation methods** — `dcf_valuation`, `comps_valuation`, `asset_based_valuation`,
  `ddm_valuation`, `analyst_valuation`. Each takes the data dict (+ `rf` where needed) and
  returns `{"method", "value", "assumptions", "warnings", ...}`. A method sets `value = None`
  and appends to `warnings` rather than raising when required inputs are missing — callers
  never need to catch exceptions from these, just check `value`.
- **Quality metrics** — `compute_quality_metrics` (ROIC vs WACC spread, gross margin trend,
  Piotroski F-Score, ownership %) — informational only, not part of the fair-value average.
  `_piotroski` scores against the signals it could actually compute (`score`/`max`, with
  `possible: 9` and `missing`), never a hardcoded 9 — grade it via `piotroski_label`.
- **Aggregation** — `run_all_methods` runs all five, then **`summarize(results, price, weights)`
  is the single source of truth** for the headline estimate, band and verdict. All three
  front ends *and* `build_export_record` call it, so a logged row can't disagree with what
  was on screen — put any change to how methods are combined here, not in a front end.
  It (1) drops methods whose estimate is >`OUTLIER_RATIO`× from the median, iteratively and
  worst-first, capped at half the methods; (2) takes a weighted average of the survivors, so
  `--weights` now moves the verdict; (3) widens the band from `FAIR_VALUE_BAND` toward
  `FAIR_VALUE_BAND_MAX` in proportion to how much the survivors disagree.
- **Confidence** — `confidence_label(result, data)` returns a bare HIGH/MED/LOW/`—`/
  `MANUAL INPUT` string; front ends add their own colouring. It lived duplicated verbatim
  in `valuation.py` and `app.py` before; keep it here.
- **Export** — `export_json`/`export_csv` produce a fresh string per call (CLI `--json`/`--csv`,
  GUI download buttons). Separately, `append_export_csv(batch, rf, path=, weights=)` maintains a
  single **append-only** log: `build_export_record` flattens one company's inputs + all five
  method values + every assumption + quality metrics into a fixed 65-column row (raw numbers,
  not formatted strings), and the writer aligns to the file's existing header so columns never
  shift as the file grows. Path precedence: explicit arg → `$STOCK_VALUE_LOG` → `./valuations_log.csv`
  (`default_log_path`). Wired into all three front ends: CLI `--log`/`--log-path`, GUI "Append to
  log" button, TUI `Ctrl+E`. The raw numbers come from `_`-prefixed internal keys each valuation
  method now stashes on its result dict (e.g. DCF `_base_fcf`/`_growth`/`_disc`, Comps `_medians`,
  Asset `_bvps`, DDM `_d1`/`_g`) — these are ignored everywhere assumptions are displayed/exported
  (all such code filters `k.startswith("_")`), so add more freely but keep that filter in mind.

**`valuation.py`** — Rich-based CLI. Parses args, resolves tickers via `resolve_ticker`,
calls `core.run_all_methods`, renders tables/panels with `rich`.

**`tui.py`** — Textual full-screen TUI (`ValuationApp`). Persistent single-screen app: a
ticker `Input` (Enter → `resolve_ticker` + `get_financial_data` in a `@work(thread=True)`
worker) plus a column of live-editable fields. Every keystroke on a driver field calls
`recompute()` → `core.run_all_methods()` and re-renders the results `Static`. Two kinds of
editable fields, see `DATA_FIELDS`/`OVERRIDE_FIELDS`: driver fields write straight into the
`self.data` dict (same shape as `blank_manual_data()`); the DCF-override fields (growth,
WACC, years, risk-free) are held on the app and passed to `run_all_methods` — blank means
"auto" (let `core` compute). `_parse`/`_fmt` handle $/%/T-B-M-K suffixes and the
percent-as-whole-number convention (type `12` → `0.12`). Fetching merges the fetched dict
over a `blank_manual_data()` template so the manual-only keys always exist. Runs headless in
tests via `App.run_test()` (see how it was verified).

**`app.py`** — Streamlit GUI with two modes sharing `render_results()`:
- *Fetch from internet* — same live pipeline as the CLI.
- *Manual input* — builds a data dict from `core.blank_manual_data()` filled in via form
  fields (for private companies, offline use, or stress-testing), then runs the exact same
  `core.run_all_methods()` path. Confidence always reads "MANUAL INPUT" since there's no
  live data to grade.

The GUI has a second, separate in-memory cache layer (`@st.cache_data(ttl=3600)`) on top of
the file cache in `core.py`, for ticker resolution, risk-free rate, and financial data —
restarting Streamlit is required for a fully clean slate.

### Data quirks worth knowing before touching valuation logic

- yfinance provides a pre-computed `Free Cash Flow` row on the cash flow statement; only
  fall back to `Operating Cash Flow − Capital Expenditure` if that row is absent
  (`_extract_fcf`). Note it does *not* deduct stock-based compensation, so FCF is
  overstated for share-heavy payers.
- **Currency:** when quote ≠ reporting currency, `_convert_financials_to_quote_currency`
  multiplies statement DataFrames and filing scalars by Yahoo FX; `_warn_currency_mismatch`
  only fires if conversion failed. Dividends / analyst targets stay in quote currency.
- The DCF fades growth from the initial rate to `TERMINAL_GROWTH_RATE` across the horizon
  (`growth_path`) rather than holding it flat — don't "simplify" that back to a constant,
  it exists to stop the terminal value being computed off an unreachable final-year FCF.
  `_dcf_components` does the projection **once** and returns every internal the callers
  need; the value and the assumptions panel used to be computed from separate loops.
- `pd.to_numeric(..., errors="ignore")` was removed in pandas 3.0 — `_deserialize_df` uses
  `errors="coerce"`. Don't reintroduce blanket `warnings.filterwarnings("ignore")` at module
  scope: it hid that breakage, which silently disabled the cache entirely (every read raised,
  `load_from_cache` swallowed it, every run re-fetched). The yfinance import is wrapped in a
  scoped `catch_warnings` instead.
- Dividend CAGR (`ddm_valuation`) explicitly excludes the current partial calendar year
  before computing growth, to avoid a falsely negative CAGR from an incomplete year.
- All growth-rate calculations go through `safe_cagr`, which clips results to a
  `[-20%, cap]` band (cap differs by caller: 25% for FCF, 15% for dividends) — this is
  deliberate damping against noisy multi-year data, not a bug.
- Financial-statement row labels vary between yfinance versions/companies (e.g. "Total
  Liabilities Net Minority Interest" vs "Total Liabilities"); `_first`/`_col_at` take a list
  of label aliases and use the first match — extend these lists rather than hardcoding one
  label if you hit a `KeyError`-shaped bug.
- `SECTOR_MEDIANS` (vintage `SECTOR_MEDIANS_AS_OF`) and rate constants
  (`MARKET_RISK_PREMIUM` / `$STOCK_VALUE_ERP`, `TERMINAL_GROWTH_RATE`,
  `COST_OF_DEBT_FALLBACK`, `CORPORATE_TAX_RATE`, WACC floor of 6%, etc.) live at the
  top of `core.py` — see `USER_GUIDE.md` §20 before changing them. Sector multiples
  can also be refreshed via `$STOCK_VALUE_SECTOR_MEDIANS` without editing code.
  Cost of debt is measured from interest÷debt when possible. Default Analyst weight
  is 0 (shown, not averaged). Quote≠reporting currency triggers FX conversion.
