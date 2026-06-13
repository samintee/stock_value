# Stock Intrinsic Value Calculator — User Guide

## Table of Contents

1. [What This Tool Does](#1-what-this-tool-does)
2. [Installation and Usage](#2-installation-and-usage)
   - [Step-by-step: graphical interface, "Fetch from internet" mode](#step-by-step-graphical-interface-fetch-from-internet-mode)
   - [Step-by-step: graphical interface, "Manual input" mode](#step-by-step-graphical-interface-manual-input-mode)
   - [Step-by-step: command line](#step-by-step-command-line)
3. [CLI Reference](#3-cli-reference)
4. [How Data Is Fetched](#4-how-data-is-fetched)
5. [Reading the Output](#5-reading-the-output)
6. [Method 1 — Discounted Cash Flow (DCF)](#6-method-1--discounted-cash-flow-dcf)
7. [Method 2 — Comparable Company Analysis (Comps)](#7-method-2--comparable-company-analysis-comps)
8. [Method 3 — Asset-Based Valuation](#8-method-3--asset-based-valuation)
9. [Method 4 — Dividend Discount Model (DDM)](#9-method-4--dividend-discount-model-ddm)
10. [Method 5 — Analyst Consensus](#10-method-5--analyst-consensus)
11. [DCF Sensitivity Table](#11-dcf-sensitivity-table)
12. [Quality Metrics](#12-quality-metrics)
13. [The Summary and Verdict](#13-the-summary-and-verdict)
14. [Batch Mode and Export](#14-batch-mode-and-export)
15. [Data Caching](#15-data-caching)
16. [Warnings and Missing Data](#16-warnings-and-missing-data)
17. [Limitations and How to Interpret Results](#17-limitations-and-how-to-interpret-results)
18. [Hardcoded Assumptions Reference](#18-hardcoded-assumptions-reference)
19. [Troubleshooting](#19-troubleshooting)

---

## 1. What This Tool Does

This script attempts to answer a single question: **what is a share of this company actually worth, independent of what the market is currently charging for it?**

That concept is called **intrinsic value** — the theoretical fair price based on the company's fundamentals, not on supply and demand or investor sentiment. The gap between a stock's market price and its intrinsic value is what Benjamin Graham (Warren Buffett's mentor) called the **margin of safety**.

Because no single valuation method is definitive, the script calculates intrinsic value five different ways, each based on a different theory of what gives a company worth:

| Method | Core idea |
|---|---|
| DCF | The company is worth the sum of all the cash it will ever generate, discounted back to today |
| Comps | The company should trade at the same multiples as its sector peers |
| Asset-Based | The company is worth what you could recover if you liquidated it today |
| DDM | The company is worth the sum of all its future dividend payments, discounted back to today |
| Analyst Consensus | The average price target of professional analysts covering the stock |

Each method has blind spots. The goal is to triangulate — if all methods agree, you can be more confident; if they diverge wildly, treat the result with extra scepticism.

---

## 2. Installation and Usage

### Requirements

```
Python 3.10+
yfinance >= 1.3.0
rich >= 15.0.0
numpy >= 1.24.0
pandas >= 2.0.0
streamlit >= 1.38.0
```

### Install dependencies

```bash
pip install -r requirements.txt
```

If `python3` or `pip` point to a system Python that you'd rather not modify, create a
virtual environment first:

```bash
python3 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Graphical interface (recommended)

```bash
python3 -m streamlit run app.py
```

This opens a browser tab with two modes, selectable from the sidebar:

- **Fetch from internet** — enter one or more ticker symbols or company names (comma- or
  space-separated for a batch comparison), and the app pulls live data from Yahoo Finance
  and computes all five valuation methods, the DCF sensitivity grid, quality metrics, and
  the summary verdict — same as the CLI report, but interactive.
- **Manual input** — type in every variable by hand (price, shares outstanding, FCF,
  growth rate, beta, EPS, book value, dividend, analyst targets, etc.) and the app runs
  the same five methods (DCF, Comps, Asset-Based, DDM, Analyst Consensus) on your numbers.
  Useful for stress-testing assumptions, valuing private/unlisted companies, or working
  offline. Any field left blank simply causes that method to be skipped, exactly as when
  data is missing from Yahoo Finance.

Both modes share the sidebar settings (DCF projection years, sensitivity/quality toggles,
method weights) and offer JSON/CSV download buttons for the results.

### Run the CLI

Interactive mode (prompted for a ticker):
```bash
python3 valuation.py
```

Single ticker:
```bash
python3 valuation.py AAPL
```

Batch mode (multiple tickers):
```bash
python3 valuation.py AAPL MSFT GOOGL
```

Both ticker symbols and company names work. If you enter a name, the script searches Yahoo Finance and picks the most likely US-listed equity match.

### Step-by-step: graphical interface, "Fetch from internet" mode

1. Run `python3 -m streamlit run app.py`. Streamlit prints a local URL (typically
   `http://localhost:8501`) and opens it in your browser automatically. If it doesn't,
   open that URL manually.
2. In the sidebar, leave the mode set to **Fetch from internet** (the default).
3. (Optional) Adjust the sidebar **Display settings**:
   - **DCF projection years** — how many years the DCF projects forward (default 10).
   - **Show DCF sensitivity table** / **Show quality metrics** — toggle these sections off
     for a more compact report.
   - Expand **Method weights** to change the weighted-average inputs (defaults match the
     table in [§13](#13-the-summary-and-verdict)).
4. In the main panel, type one or more tickers or company names into the text box, e.g.
   `AAPL` or `AAPL, MSFT, GOOGL` (commas or spaces both work).
5. (Optional) Check **Use cached data (24h)** to reuse a same-day local cache instead of
   re-fetching from Yahoo Finance (see [§15](#15-data-caching)).
6. (Optional) Check **Override FCF growth** and/or **Override WACC** and enter a
   percentage to stress-test the DCF with your own assumptions — equivalent to the CLI's
   `--growth` and `--wacc` flags.
7. Click **Analyze**. A spinner shows progress while the risk-free rate, ticker
   resolution, and financial data are fetched.
8. Read the results for each ticker, in order: header metrics, the Valuation Results
   table and bar chart, the DCF sensitivity table, the "Assumptions by method" expander,
   Quality Metrics, the Summary panel with the verdict, and the Warnings expander.
9. If you entered more than one ticker, scroll past the per-ticker reports to the
   **Batch Comparison** table.
10. Use **Download JSON** / **Download CSV** to save the results.
11. To stop the app, return to the terminal and press `Ctrl+C`.

### Step-by-step: graphical interface, "Manual input" mode

Use this mode to value a private/unlisted company, to stress-test assumptions on a known
company without touching live data, or to work offline.

1. In the sidebar, select **Manual input**.
2. Fill in **Company & market data**: name (optional), sector, current share price,
   shares outstanding, beta, risk-free rate, total debt, and cash. These feed every
   method (WACC, market cap, net cash, etc.).
3. Fill in **1. Discounted Cash Flow (DCF)**: the most recent year's free cash flow and
   an FCF growth rate. Unlike the CLI/fetch mode, this growth rate is *always* used as
   entered — there's no historical cash-flow series to compute a CAGR from. Optionally
   check **Override WACC** to set it directly instead of computing it via CAPM.
4. Fill in **2. Comparable Company Analysis (Comps)**: trailing EPS, forward EPS,
   revenue, and EBITDA. If you selected sector **Custom** in step 2, a row of custom
   multiple inputs (P/E, Forward P/E, EV/EBITDA, P/S, P/B) appears — use this to model a
   peer group that doesn't match any built-in sector in
   [§7](#7-method-2--comparable-company-analysis-comps).
5. Fill in **3. Asset-Based Valuation**: book value per share, and optionally tangible
   book value per share (leave at 0 to use book value for both).
6. Fill in **4. Dividend Discount Model (DDM)**: trailing annual dividend per share and a
   dividend growth rate. Leave the dividend at 0 if the company doesn't pay one — DDM
   will be skipped.
7. Fill in **5. Analyst Consensus**: mean/high/low price targets and number of analysts,
   if known. Leave at 0 to skip this method.
8. (Optional) Expand **Optional — ownership** to enter institutional/insider ownership
   percentages, used only in Quality Metrics.
9. Click **Calculate**.
10. Read the results — same layout as fetch mode, except Confidence always reads
    **MANUAL INPUT** since there's no live data to grade.
11. Use **Download JSON** / **Download CSV** to save the results.

Any field left at its default (0 or blank) causes that method to be skipped, exactly as
if the data were missing from Yahoo Finance — check the Warnings expander to see what was
skipped and why.

### Step-by-step: command line

1. Run `python3 valuation.py AAPL` to analyze a single ticker, or
   `python3 valuation.py AAPL MSFT GOOGL` for a batch.
2. If you run `python3 valuation.py` with no arguments, you'll be prompted
   `Enter company name or ticker:`. This prompt accepts **one** ticker or company name —
   for multiple tickers, pass them as command-line arguments instead.
3. The script resolves each ticker/name and prints `✔ <input> → <TICKER>` for each
   successful match, then fetches the live risk-free rate.
4. Read the printed report top to bottom: header panel, Valuation Results table, DCF
   sensitivity table, per-method assumptions panels, Quality Metrics, Summary panel, and
   Warnings panel (see [§5](#5-reading-the-output) for what each section means).
5. For a batch (2+ tickers), a comparison table is printed after the individual reports —
   or use `--summary-only` to print just that table.
6. Add flags as needed to override assumptions or change output format — see
   [§3](#3-cli-reference) for the full list, e.g.:
   ```bash
   python3 valuation.py AAPL --growth 0.08 --wacc 0.11 --json
   ```

---

## 3. CLI Reference

```
usage: valuation [-h] [--growth RATE] [--wacc RATE] [--years N]
                 [--weights W] [--json] [--csv]
                 [--no-cache] [--no-sensitivity] [--no-quality]
                 [--summary-only]
                 [TICKER ...]
```

### Positional arguments

| Argument | Description |
|---|---|
| `TICKER ...` | One or more ticker symbols or company names. If omitted, the script prompts interactively. |

### Optional arguments

| Flag | Description |
|---|---|
| `--growth RATE` | Override the FCF growth rate used in DCF, e.g. `--growth 0.12` sets 12%. Bypasses the historical CAGR calculation. Shown as `[override]` in the assumptions panel. |
| `--wacc RATE` | Override the WACC used in DCF, e.g. `--wacc 0.09` sets 9%. Shown as `[override]` in the assumptions panel. |
| `--years N` | Number of years to project in the DCF (default: 10). |
| `--weights W` | Custom method weights as five comma-separated floats in order DCF,Comps,Asset-Based,DDM,Analyst. Example: `--weights 0.4,0.3,0.1,0.1,0.1`. Affects the weighted average in the summary; does not change the verdict (which uses the simple average). |
| `--json` | Print all results as a JSON array and exit. Useful for scripting or piping to other tools. |
| `--csv` | Print all results as CSV and exit. Includes one row per ticker with a column per method. |
| `--no-cache` | Skip the local data cache and always re-fetch from Yahoo Finance. |
| `--no-sensitivity` | Skip the DCF sensitivity table (useful if you want a more compact report). |
| `--no-quality` | Skip the Quality Metrics section. |
| `--summary-only` | In batch mode, print only the comparison table — skip the full per-ticker analysis. |

### Environment variables

| Variable | Description |
|---|---|
| `FRED_API_KEY` | If set, the 10-year Treasury rate is fetched from the FRED API (Federal Reserve) instead of Yahoo Finance. FRED is more reliable and authoritative for this data. Get a free key at [fred.stlouisfed.org](https://fred.stlouisfed.org/). |

Set it for the current shell session before running either the CLI or the GUI:

```bash
export FRED_API_KEY=your_key_here
python3 valuation.py AAPL
# or
python3 -m streamlit run app.py
```

### Examples

```bash
# Override assumptions for a stress-test scenario
python3 valuation.py AAPL --growth 0.08 --wacc 0.11 --years 15

# Screen a watchlist and export to CSV
python3 valuation.py AAPL MSFT NVDA JNJ KO --csv > watchlist.csv

# Quick batch summary without per-ticker detail
python3 valuation.py AAPL MSFT GOOGL --summary-only

# JSON output for use in another script
python3 valuation.py TSLA --json | jq '.[] | {ticker, price: .price, dcf: .methods.DCF.value}'

# Force fresh data even if cache exists
python3 valuation.py AAPL --no-cache
```

---

## 4. How Data Is Fetched

All data comes from **Yahoo Finance via the `yfinance` library**. No API key is required for basic use.

### What gets fetched

| Data | Source | Used in |
|---|---|---|
| Current stock price | `yf.Ticker.info` | All methods, verdict |
| Shares outstanding | `yf.Ticker.info` | DCF, Comps, Asset-Based |
| Beta | `yf.Ticker.info` | DCF (CAPM), DDM |
| Trailing EPS | `yf.Ticker.info` | Comps |
| **Forward EPS** | `yf.Ticker.info` | Comps (Forward P/E) |
| Revenue, EBITDA | `yf.Ticker.info` | Comps |
| Book value per share | `yf.Ticker.info` | Comps, Asset-Based |
| Total debt, total cash | `yf.Ticker.info` | DCF, Comps |
| Annual cash flow statement | `yf.Ticker.cashflow` | DCF |
| **Annual income statement** | `yf.Ticker.income_stmt` | Quality Metrics (ROIC, gross margin, Piotroski) |
| Annual balance sheet | `yf.Ticker.balance_sheet` | Asset-Based, Quality Metrics |
| Trailing annual dividend rate | `yf.Ticker.info` | DDM |
| Historical dividend payments | `yf.Ticker.dividends` | DDM |
| 10-year US Treasury yield | `yf.Ticker("^TNX").info` or FRED | DCF (WACC), DDM |
| **Analyst price targets** | `yf.Ticker.info` | Analyst Consensus method |
| **Institutional / insider ownership** | `yf.Ticker.info` | Quality Metrics |

Yahoo Finance data has known gaps and occasional errors. The script always checks for missing values and either falls back to a safe default or skips the method with a warning.

### Ticker resolution

When you type a company name, the script:

1. Tries the input as a ticker symbol directly.
2. If no price data is found, calls `yf.Search()` and picks the first result that is a US-listed equity (exchange codes NMS, NYQ, NGM, NCM, ASE, PCX).
3. If that also fails, it skips the ticker with an error.

If the script resolves to the wrong company, use the exact ticker symbol instead.

---

## 5. Reading the Output

The report has these sections, in order:

### Header panel
Company name, ticker, current market price, sector, and the live risk-free rate.

### Valuation Results table
One row per method. Each row shows:
- **Fair Value** — the implied price per share from that method
- **Confidence** — data quality signal (HIGH / MED / LOW) based on how much reliable input data was available
- **vs. Market** — how far above or below the current price the estimate sits (green = undervalued, red = overvalued, yellow = within ±5%)
- **Value Bar** — a proportional bar showing the estimate relative to the highest estimate across all methods
- **Key Assumptions** — three most important inputs used in that calculation

If a method produced no result, the row shows `N/A` and an explanation.

### DCF Sensitivity Table
A 5×5 grid showing how the DCF fair value changes as FCF growth rate (rows) and WACC (columns) vary ±4 percentage points around the base estimate. The cell corresponding to the actual computed values is underlined. Green = above current price, red = below.

### Assumptions panels
One panel per method, showing every input and intermediate calculation. Always check these — a plausible-looking result produced on suspect inputs can be misleading.

### Quality Metrics panel
Financial health indicators derived from the income statement and balance sheet:
- ROIC vs WACC spread
- Gross margin level and trend
- Piotroski F-Score (9-point checklist)
- Institutional and insider ownership percentages

### Summary panel
Shows the simple average, the weighted average, and the resulting ±15% fair value range.

### Verdict
Compares the current market price against the fair value range: **UNDERVALUED**, **FAIRLY VALUED**, or **OVERVALUED**.

### Warnings panel
Every data quality issue or modelling caveat encountered. Always read this before drawing conclusions.

---

## 6. Method 1 — Discounted Cash Flow (DCF)

### The core idea

A company is worth the total amount of cash it will generate over its entire future lifetime, converted to today's dollars. Cash tomorrow is worth less than cash today because you could invest today's cash and earn a return on it. This conversion process is called **discounting**.

The DCF is generally considered the most theoretically rigorous valuation method, and also the most sensitive to its assumptions.

### Step 1: Free Cash Flow (FCF)

**Free cash flow** is the cash a business generates after paying all its operating expenses and maintaining or expanding its physical assets. It is the money left over that could theoretically be paid out to shareholders.

```
FCF = Operating Cash Flow − Capital Expenditure
```

In yfinance 1.x, the cash flow statement includes a pre-computed `Free Cash Flow` row which is used directly when available. If not, the script falls back to `Operating Cash Flow − Capital Expenditure`. The last four complete fiscal years are used.

### Step 2: FCF Growth Rate (CAGR)

**CAGR** stands for Compound Annual Growth Rate. It is computed across the available FCF history, capped at **+25%** on the high end and **−20%** on the low end. Override with `--growth` to use a custom rate.

### Step 3–7: Projection, Discounting, Terminal Value, WACC, Net Cash

Starting from the most recent FCF, the script projects forward for `--years` years (default 10) using the growth rate, discounts each year's cash flow back to today using WACC, adds a terminal value (Gordon Growth Model at 2.5% perpetual growth), and adjusts for net cash (cash minus debt).

**WACC** (Weighted Average Cost of Capital) blends the cost of equity (from CAPM) with the after-tax cost of debt, weighted by capital structure. Override with `--wacc`.

**Cost of Equity via CAPM:**
```
Cost of Equity = Risk-Free Rate + Beta × Market Risk Premium (5%)
```

### Sensitivity Table

Because DCF outputs are highly sensitive to WACC and growth rate, the script also prints a 5×5 sensitivity table showing the fair value across a range of ±4pp of each assumption. This helps you understand the distribution of possible outcomes rather than treating a single point estimate as authoritative.

---

## 7. Method 2 — Comparable Company Analysis (Comps)

### The core idea

Rather than projecting future cash flows, this method asks: **what would the market pay for this company if it were priced like a typical company in its sector?**

### Multiples used

The script now uses **five** multiples (up from four):

#### P/E (trailing) — Price-to-Earnings
```
Implied Price = Trailing EPS × Sector Median P/E
```

#### P/E (forward) — Forward Price-to-Earnings *(new)*
```
Implied Price = Forward EPS × Sector Median Forward P/E
```
Forward P/E is generally preferred by practitioners because it reflects expected future earnings rather than backward-looking results. Forward EPS is sourced from analyst consensus estimates via Yahoo Finance.

#### EV/EBITDA — Enterprise Value to EBITDA
```
Implied EV = EBITDA × Sector Median EV/EBITDA
Implied Price = (Implied EV − Debt + Cash) / Shares
```

#### P/S — Price-to-Sales
```
Implied Price = (Revenue × Sector Median P/S) / Shares
```

#### P/B — Price-to-Book
```
Implied Price = Book Value Per Share × Sector Median P/B
```

The Comps estimate is the simple average of whichever multiples could be computed. The Confidence rating reflects how many multiples were available (HIGH = 4+, MED = 2–3, LOW = 1).

### Sector median multiples

| Sector | P/E | Fwd P/E | EV/EBITDA | P/S | P/B |
|---|---|---|---|---|---|
| Technology | 28× | 24× | 18× | 5.5× | 5.0× |
| Healthcare | 22× | 19× | 15× | 3.5× | 3.5× |
| Financial Services | 14× | 12× | 12× | 2.5× | 1.5× |
| Consumer Cyclical | 18× | 15× | 11× | 1.2× | 3.0× |
| Consumer Defensive | 20× | 17× | 13× | 1.5× | 3.5× |
| Industrials | 20× | 17× | 13× | 1.5× | 3.0× |
| Energy | 12× | 10× | 8× | 1.0× | 1.5× |
| Utilities | 18× | 16× | 11× | 2.0× | 1.8× |
| Real Estate | 35× | 30× | 20× | 5.0× | 2.0× |
| Basic Materials | 15× | 13× | 9× | 1.2× | 2.0× |
| Communication Services | 20× | 17× | 12× | 2.5× | 3.0× |
| Default (fallback) | 18× | 15× | 12× | 2.0× | 2.5× |

In the GUI's Manual input mode, selecting sector **Custom** replaces this lookup with
five number inputs (P/E, Forward P/E, EV/EBITDA, P/S, P/B) so you can model a peer group
that doesn't fit any of the rows above. This option is not available via the CLI or the
"Fetch from internet" mode, both of which always use the company's actual sector.

---

## 8. Method 3 — Asset-Based Valuation

### The core idea

This method ignores future earnings entirely and asks: **what is the company worth if you add up everything it owns and subtract everything it owes?**

It is a floor-value estimate. For most operating businesses (especially technology), asset-based valuations will look absurdly low relative to market price, because most of the value is in intangible assets — brand, software, talent, patents — that accounting rules do not put on the balance sheet.

### Book Value and Tangible Book Value

**Book Value Per Share** = (Total Assets − Total Liabilities) / Shares

**Tangible Book Value Per Share** strips out goodwill and intangible assets, giving a more conservative recovery estimate.

The estimate is the simple average of both:
```
Asset-Based Estimate = (BVPS + Tangible BVPS) / 2
```

---

## 9. Method 4 — Dividend Discount Model (DDM)

### When it applies

DDM **only runs for companies that pay dividends**. Growth-stage companies that reinvest all profits are skipped with a note.

### The Gordon Growth Model

```
Value = D1 / (r − g)
```

Where:
- **D1** = next year's expected dividend = D0 × (1 + g)
- **r** = required return (CAPM cost of equity)
- **g** = perpetual dividend growth rate (from historical CAGR, capped at 15%)

The model is undefined when r ≤ g — this is flagged as a warning and the method is skipped.

**Note:** The current partial calendar year is excluded from the dividend growth calculation to avoid a falsely negative CAGR from an incomplete year's data.

---

## 10. Method 5 — Analyst Consensus

### What it measures

This method uses the **average price target** set by professional equity analysts who cover the stock. Analyst targets are forward-looking and incorporate qualitative judgements (competitive position, management quality, industry outlook) that quantitative models like DCF cannot easily capture.

### Data source

Price targets are fetched from `targetMeanPrice`, `targetHighPrice`, `targetLowPrice`, and `numberOfAnalystOpinions` fields in Yahoo Finance, which aggregates sell-side analyst estimates.

### Confidence rating

| Analysts | Confidence |
|---|---|
| 10 or more | HIGH |
| 4–9 | MED |
| 1–3 | LOW (warning issued) |

### Interpretation

Analyst targets reflect consensus market opinion rather than an independent fundamental calculation. They can be biased upward (analysts covering a stock often have investment-banking relationships with the company), and they tend to lag price moves — targets are typically updated quarterly. Use this method as a reference point for what the market community expects, not as an independent valuation.

---

## 11. DCF Sensitivity Table

The DCF fair value is extremely sensitive to its two key assumptions: FCF growth rate and WACC. A change of 1 percentage point in either can shift the result by 20–40%. The sensitivity table makes this transparent.

### How to read it

The table shows a 5×5 grid. Rows vary the FCF growth rate from −4pp to +4pp around the base estimate; columns vary WACC from −2pp to +2pp. The underlined cell corresponds to the actual assumptions used.

- **Green** = that combination implies the stock is currently undervalued (fair value > market price)
- **Red** = that combination implies the stock is currently overvalued
- **Yellow** = within ±5% of market price

### What to look for

A "robust" undervaluation signal means most cells are green — the stock looks cheap across a wide range of assumptions. If only a narrow band of optimistic assumptions produces a green result, the DCF thesis is fragile.

Suppress this table with `--no-sensitivity` for a more compact report.

---

## 12. Quality Metrics

The Quality Metrics panel shows financial health indicators that are not part of any valuation method but help you assess whether the assumptions embedded in those methods are credible.

### ROIC vs WACC Spread

**ROIC** (Return on Invested Capital) measures how much profit the company earns per dollar of capital deployed:

```
ROIC = NOPAT / Invested Capital
NOPAT = EBIT × (1 − tax rate)
Invested Capital ≈ Total Assets − Current Liabilities
```

The **ROIC–WACC spread** is the most important single indicator of value creation:

- **Positive spread (ROIC > WACC)**: the company earns more on its capital than it costs to raise that capital — it is creating economic value. A DCF with aggressive growth assumptions is more credible for companies with high positive spreads.
- **Negative spread (ROIC < WACC)**: the company destroys value with every dollar it invests. Aggressive growth projections are a red flag for these companies — growing faster just destroys more value.

### Gross Margin Trend

Gross margin = Gross Profit / Revenue. The trend over the available history (up to 4 years) is shown with a directional indicator:

- **↑ (rising)**: the company is either gaining pricing power or improving operational efficiency — positive signal for FCF growth assumptions
- **↓ (falling)**: competitive pressure or cost inflation is eroding margins — DCF growth projections may be optimistic

### Piotroski F-Score

The Piotroski F-Score is a 9-point checklist of financial health signals, computed from the most recent two years of balance sheet, income statement, and cash flow data. Each signal scores 1 (pass) or 0 (fail):

| Signal | What it checks |
|---|---|
| F1 ROA > 0 | Is the company currently profitable (positive return on assets)? |
| F2 OCF > 0 | Is the company generating positive operating cash flow? |
| F3 ΔROA > 0 | Is profitability improving year-over-year? |
| F4 Low accruals | Is cash flow quality high (OCF > net income)? High accruals can signal earnings manipulation. |
| F5 Leverage ↓ | Is the company reducing its debt load relative to assets? |
| F6 Current ratio ↑ | Is short-term liquidity improving? |
| F7 No dilution | Did the company avoid issuing significant new shares (>2% dilution)? |
| F8 Gross margin ↑ | Is gross margin improving? |
| F9 Asset turnover ↑ | Is the company using its assets more efficiently to generate revenue? |

**Interpretation:**
- **7–9 (strong)**: financially healthy, positive momentum across most dimensions
- **5–6 (neutral)**: mixed signals; look at individual items
- **0–4 (weak)**: multiple warning signs; treat valuation estimates with extra caution

### Ownership

- **Institutional ownership**: percentage of shares held by funds, pension plans, and other institutional investors. Very low institutional ownership (<15%) can indicate limited analyst coverage or known issues. Very high (>90%) concentrates selling pressure if sentiment shifts.
- **Insider ownership**: percentage held by directors and senior management. Higher insider ownership generally aligns management incentives with shareholders.

---

## 13. The Summary and Verdict

### Simple average

All methods that produced a positive result are averaged with equal weights.

### Weighted average

A secondary estimate using configurable weights (default: DCF 35%, Comps 25%, Asset-Based 15%, DDM 15%, Analyst 10%). Override with `--weights`. The weighting reflects the general view that DCF is most theoretically grounded while asset-based value is a floor, not a target. Change the weights to reflect your own view of which methods are most reliable for the specific company type.

### Fair value range

The simple average is widened into a **±15% band** to acknowledge valuation uncertainty:

```
Fair Value Floor   = Average × 0.85
Fair Value Ceiling = Average × 1.15
```

### Verdict

| Price position | Verdict |
|---|---|
| Below the floor | **UNDERVALUED** |
| Within the band | **FAIRLY VALUED** |
| Above the ceiling | **OVERVALUED** |

The verdict uses the simple average band, not the weighted average, so it is not affected by `--weights`.

---

## 14. Batch Mode and Export

### Batch comparison table

When you run with multiple tickers, a comparison table is printed at the end showing all tickers side by side with their per-method estimates, average, and verdict. Colors follow the same green/yellow/red convention as individual reports.

Use `--summary-only` to skip per-ticker detail and print only this table.

### JSON export

`--json` prints a structured JSON array to stdout. Each element has:
```json
{
  "ticker": "AAPL",
  "name": "Apple Inc.",
  "price": 189.30,
  "sector": "Technology",
  "methods": {
    "DCF":  { "value": 172.40, "assumptions": {...}, "warnings": [] },
    "Comps": { "value": 198.10, ... },
    ...
  },
  "warnings": []
}
```

### CSV export

`--csv` prints a header row plus one data row per ticker with columns: Ticker, Name, Price, Sector, DCF, Comps, Asset-Based, DDM, Analyst, SimpleAverage.

---

## 15. Data Caching

To avoid hammering Yahoo Finance on repeated runs (e.g. varying `--growth` or `--wacc`), fetched data is cached locally at:

```
~/.stock_value_cache/{TICKER}_{DATE}.json
```

Cache files expire after **24 hours**. On cache hit, the report notes "(using cached data from today)".

To bypass the cache: `--no-cache`. Stale cache files (from prior dates) are left in place and will not be loaded — they can be cleaned with `rm ~/.stock_value_cache/*.json`.

DataFrames (cash flow, income statement, balance sheet) and dividend history are serialised to JSON and reconstructed on load, so all valuation methods work identically from cache as from a live fetch.

### A second cache layer in the GUI

The Streamlit app additionally caches ticker resolution, the risk-free rate, and (when
"Use cached data" is checked) financial data in memory for **1 hour per session**, via
`@st.cache_data(ttl=3600)`. This is separate from the 24-hour file cache above and is
*not* controlled by the "Use cached data" checkbox for ticker resolution or the
risk-free rate — those are always memoized for up to an hour. If you need a fully fresh
fetch in the GUI, restart the Streamlit server (`Ctrl+C` then re-run) in addition to
unchecking "Use cached data".

---

## 16. Warnings and Missing Data

The Warnings panel at the bottom collects every data quality issue and modelling caveat. Always read it.

### Common warnings and what they mean

**"Historical FCF CAGR is negative (−X%). DCF projects declining cash flows."**
The company's FCF has been shrinking. The DCF projects this forward — which may be realistic or may reflect a temporary trough. Look at why FCF fell.

**"Most-recent FCF is negative ($−X.XXB) — DCF estimate unreliable."**
The company burned more cash than it generated. A DCF anchored on negative FCF produces unreliable results.

**"Required return (X%) ≤ dividend growth (X%) — DDM undefined."**
Historical dividend growth is too high relative to the CAPM required return for the Gordon Growth Model to converge.

**"Company pays no dividend — DDM not applicable."**
Normal for non-dividend payers — not an error.

**"Only N analyst(s) covering this stock — low confidence."**
The analyst consensus is based on very few opinions. Small-cap and international stocks often have limited coverage.

**"No analyst price targets available."**
Yahoo Finance did not return any consensus target for this ticker. Common for ETFs, very small caps, and OTC stocks.

**"Intangibles/goodwill breakdown unavailable; tangible BV = book BV."**
The balance sheet did not include a separate intangibles/goodwill figure. The Asset-Based estimate may be overstated.

**"Cash flow statement / Balance sheet is empty."**
Yahoo Finance returned no data. Can happen for very small companies, recently listed companies, ETFs, or during API outages. Try again or use `--no-cache`.

---

## 17. Limitations and How to Interpret Results

### These are estimates, not facts

Every model output is only as good as its inputs and assumptions. Treat results as a calibrated estimate, not a precise truth.

### Different methods suit different companies

| Company type | Most reliable methods | Least reliable |
|---|---|---|
| Profitable, stable, pays dividend | DCF, DDM, Comps | — |
| Profitable, no dividend | DCF, Comps, Analyst | DDM (N/A) |
| Pre-profit / high growth | Comps (P/S), Analyst | DCF, DDM, Asset-Based |
| Financial company (bank, insurer) | Asset-Based, P/B Comps | DCF (OCF is complex) |
| Capital-heavy (manufacturing, utilities) | DCF, Asset-Based | P/S |
| Acquisition-heavy (lots of goodwill) | DCF, Comps, Analyst | Asset-Based (goodwill deflates it) |

### The DCF is highly sensitive to assumptions

Use the sensitivity table to understand the range of plausible outcomes. A stock is convincingly cheap only when it looks cheap across most of the sensitivity table, not just at the most optimistic corner.

### Comps multiples are backward-looking averages

The sector medians do not adjust for the current interest rate environment (which strongly affects P/E levels) or whether this specific company is above-average or below-average within its sector.

### Analyst targets can be biased and lagging

Analysts covering a company often have investment-banking relationships with it, creating upward bias. Targets are typically updated quarterly and can lag large price moves by weeks.

### Asset-based valuation rarely reflects true economic value

For most operating businesses, the balance sheet dramatically understates economic value (intangible assets and brands don't appear) or overstates it (goodwill and intangibles may be worthless if the business deteriorates). Use it as a floor.

### The verdict is a model output, not investment advice

A verdict of UNDERVALUED means the model thinks the stock is cheap relative to its fundamentals — it does not mean the stock will go up. Always consider:
- Is the market aware of this gap, and if so, why hasn't it closed?
- Are there material risks the model doesn't capture?
- Is the business in structural decline where low valuation is warranted?

---

## 18. Hardcoded Assumptions Reference

These constants are at the top of `core.py` (imported by both `valuation.py` and `app.py`):

| Constant | Value | Description |
|---|---|---|
| `MARKET_RISK_PREMIUM` | 5.0% | Expected excess return of equities over risk-free bonds (Damodaran US estimate) |
| `TERMINAL_GROWTH_RATE` | 2.5% | Perpetual FCF growth rate after the DCF projection horizon |
| `COST_OF_DEBT` | 5.0% | Pre-tax cost of debt used in WACC (flat estimate) |
| `CORPORATE_TAX_RATE` | 21.0% | US statutory corporate tax rate for debt tax shield |
| `DCF_YEARS` | 10 | Default projection years in DCF (override with `--years`) |
| `FAIR_VALUE_BAND` | ±15% | Width of the fair value range around the average |
| `CACHE_TTL` | 86400s | Cache time-to-live (24 hours) |
| `rf` fallback | 4.5% | Risk-free rate used if Treasury yield fetch fails |
| `beta` fallback | 1.0 | Beta used if Yahoo Finance does not report one |
| `div_growth` fallback | 4.0% | Dividend growth rate used if history is insufficient |
| `safe_cagr` FCF cap | 25% | Maximum FCF growth rate allowed in DCF |
| `safe_cagr` dividend cap | 15% | Maximum dividend growth rate in DDM |
| `safe_cagr` floor | −20% | Minimum growth rate in either context |
| WACC floor | 6% | Minimum WACC to prevent inflated valuations |
| Default weights | DCF 35%, Comps 25%, Asset-Based 15%, DDM 15%, Analyst 10% | Used for the weighted average (override with `--weights`) |

---

## 19. Troubleshooting

**`ModuleNotFoundError: No module named 'yfinance'` (or `rich`, `streamlit`, etc.)**
Dependencies aren't installed in the Python environment you're running. Re-run
`pip install -r requirements.txt`, and if you're using a virtual environment, make sure
it's activated first (see [§2](#2-installation-and-usage)).

**`Could not resolve 'XYZ' — skipped.`**
The ticker or company name didn't match a US-listed equity on Yahoo Finance
(see [§4 Ticker resolution](#4-how-data-is-fetched)). Try the exact ticker symbol, or
check the spelling of the company name.

**No price data / empty report for a valid ticker**
Yahoo Finance occasionally returns empty data, especially for very small companies,
recently listed companies, ETFs, or during temporary API outages. Try again after a
short wait, and pass `--no-cache` (CLI) or uncheck "Use cached data" (GUI) so a stale
empty result isn't reused.

**Streamlit doesn't open a browser tab, or "port already in use"**
Open the URL printed in the terminal manually (usually `http://localhost:8501`). If the
default port is busy, run on a different port:
```bash
python3 -m streamlit run app.py --server.port 8502
```

**Results look frozen / don't change after editing inputs in the GUI**
The GUI memoizes ticker resolution, the risk-free rate, and (optionally) financial data
for up to an hour per session — see [§15](#15-data-caching). Restart the Streamlit
server for a fully clean slate.

**Numbers seem wildly off from what you expected**
Expand "Assumptions by method" and check the inputs that fed each calculation — a
single bad input (e.g. shares outstanding in the wrong units) can throw off every
method. Also check the Warnings panel for anything that was skipped or defaulted.

**Clearing the local data cache**
```bash
rm ~/.stock_value_cache/*.json
```
