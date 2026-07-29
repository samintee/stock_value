# Stock Intrinsic Value Calculator — User Guide

## Start here (5 minutes)

**New to this? Read this page and nothing else.** The rest of the guide is reference
material you can dip into later.

```bash
pip install -r requirements.txt
python3 valuation.py AAPL
```

That prints a report. Here is what actually matters in it, in order:

**1. The five method estimates.** The tool values the company five different ways
(explained in [§1](#1-what-this-tool-does)). They will *not* agree. That is normal and
it is the point — you learn more from *how* they disagree than from any single number.

**2. Which methods were excluded.** Some methods simply do not apply to some companies.
Book value is meaningless for a software company that owns almost nothing; a dividend
model is meaningless for a company paying a token dividend. The Summary panel lists any
method it dropped and why. **This is the single most important line in the report** —
see [§15](#15-the-summary-and-verdict).

**3. The fair value range, and how wide it is.** A narrow range (±15%) means the
surviving methods broadly agree. A wide one (±30–40%) means they don't, and the verdict
that follows is little better than a guess. The width is telling you how much to trust
the answer.

**4. The verdict — last, and least.** UNDERVALUED / FAIRLY VALUED / OVERVALUED compares
today's price against that range. It is a model output, not a recommendation, and it is
only as good as the range it came from.

**5. The Warnings panel.** Always read it. It is where the tool tells you the data was
thin, the growth rate was assumed rather than measured, or the currency doesn't match.

### The five-second version of each method

| Method | Says the company is worth… | Trust it when… |
|---|---|---|
| **DCF** | the cash it will generate, in today's money | cash flow is positive and steady |
| **Comps** | what similar companies trade for | it has profits, sales or assets to compare |
| **Asset-Based** | what its stuff is worth minus debts | it's a bank, insurer, or asset-heavy business |
| **DDM** | all its future dividends, in today's money | it pays a real, growing dividend |
| **Analyst** | what professional analysts predict | several analysts actually cover it |

### Three things this tool cannot do

- **It assumes US dollars and US tax rates.** Non-US companies and ADRs may produce
  numbers that are wrong by an exchange rate — the tool warns you when it detects this,
  but see [§19](#19-limitations-and-how-to-interpret-results).
- **It cannot tell you if a stock will go up.** Cheap stocks can stay cheap for years,
  or be cheap for good reason.
- **It is not investment advice.** It is an educational estimator built on public data
  of variable quality.

---

## Table of Contents

0. [**Start here (5 minutes)**](#start-here-5-minutes) — read this first if you're new
1. [What This Tool Does](#1-what-this-tool-does)
2. [Key Terms in Plain English (Glossary)](#2-key-terms-in-plain-english-glossary)
3. [Installation and Usage](#3-installation-and-usage)
   - [Which interface should I use?](#which-interface-should-i-use)
   - [Step-by-step: interactive terminal app (tui.py)](#step-by-step-interactive-terminal-app-tuipy)
   - [Step-by-step: graphical interface, "Fetch from internet" mode](#step-by-step-graphical-interface-fetch-from-internet-mode)
   - [Step-by-step: graphical interface, "Manual input" mode](#step-by-step-graphical-interface-manual-input-mode)
   - [Step-by-step: command line](#step-by-step-command-line)
4. [CLI Reference](#4-cli-reference)
5. [The Interactive Terminal App (tui.py) — Full Reference](#5-the-interactive-terminal-app-tuipy--full-reference)
6. [How Data Is Fetched](#6-how-data-is-fetched)
7. [Reading the Output](#7-reading-the-output)
8. [Method 1 — Discounted Cash Flow (DCF)](#8-method-1--discounted-cash-flow-dcf)
9. [Method 2 — Comparable Company Analysis (Comps)](#9-method-2--comparable-company-analysis-comps)
10. [Method 3 — Asset-Based Valuation](#10-method-3--asset-based-valuation)
11. [Method 4 — Dividend Discount Model (DDM)](#11-method-4--dividend-discount-model-ddm)
12. [Method 5 — Analyst Consensus](#12-method-5--analyst-consensus)
13. [DCF Sensitivity Table](#13-dcf-sensitivity-table)
14. [Quality Metrics](#14-quality-metrics)
15. [The Summary and Verdict](#15-the-summary-and-verdict)
16. [Batch Mode and Export](#16-batch-mode-and-export)
17. [Data Caching](#17-data-caching)
18. [Warnings and Missing Data](#18-warnings-and-missing-data)
19. [Limitations and How to Interpret Results](#19-limitations-and-how-to-interpret-results)
20. [Hardcoded Assumptions Reference](#20-hardcoded-assumptions-reference)
21. [Troubleshooting](#21-troubleshooting)

> **New to investing terminology?** Read [§2, the plain-English glossary](#2-key-terms-in-plain-english-glossary)
> first, then keep it open in another tab. Every technical term in this guide is defined there.
>
> **Just want to use the thing?** [Start here (5 minutes)](#start-here-5-minutes) above is
> all you need; come back to the numbered sections when a specific question comes up.
>
> **Want to understand the finance itself?** `business_valuation_guide.md` is a full
> education guide to the five methods — every sub-component, worked examples, where the
> data comes from, and which methods suit which companies.

---

## 1. What This Tool Does

This program tries to answer a single question: **what is a share of this company actually worth, independent of what the stock market is currently charging for it?**

That concept is called **intrinsic value** — the theoretical fair price based on the company's fundamentals (its earnings, cash flow, assets, and dividends), *not* on today's supply and demand or investor mood. The gap between a stock's market price and its intrinsic value is what Benjamin Graham (Warren Buffett's mentor) called the **margin of safety**: buy well below intrinsic value and you have a cushion if you're wrong.

Because no single valuation method is definitive, the program calculates intrinsic value **five different ways**, each based on a different theory of what gives a company worth:

| Method | Core idea (in one sentence) |
|---|---|
| **DCF** | The company is worth the sum of all the cash it will ever generate, converted to today's money. |
| **Comps** | The company should trade at the same "price tags" (multiples) as similar companies in its industry. |
| **Asset-Based** | The company is worth what you could recover if you sold off everything it owns and paid off its debts today. |
| **DDM** | The company is worth the sum of all the dividends it will ever pay, converted to today's money. |
| **Analyst Consensus** | The average price target of the professional analysts who follow the stock for a living. |

Each method has blind spots. The goal is to **triangulate**: if all five methods roughly agree, you can be more confident; if they disagree wildly, treat every number with extra scepticism and read the warnings closely.

The program offers **three interfaces** over the same calculation engine — a live interactive
terminal app, a classic command-line report, and a browser-based graphical app. See
[§3, "Which interface should I use?"](#which-interface-should-i-use) to choose.

> ⚠️ **This is an educational estimation tool, not investment advice.** See
> [§19](#19-limitations-and-how-to-interpret-results).

---

## 2. Key Terms in Plain English (Glossary)

This section defines every piece of jargon used in the rest of the guide, in everyday language. Terms are grouped by *where they come from* so the picture builds up naturally. You don't need to memorize any of it — skim it once, then refer back whenever a term is unfamiliar.

### Shares, prices, and the market

- **Share / stock** — one small ownership slice of a company. Own a share and you own a tiny piece of the business.
- **Ticker (symbol)** — the short code a stock trades under, e.g. `AAPL` for Apple, `MSFT` for Microsoft. You can type either the ticker or the company name into this tool.
- **Shares outstanding** — the total number of shares that exist. Multiply this by the price and you get the value of the whole company.
- **Market price** — what one share costs right now on the stock exchange.
- **Market capitalization (market cap)** — the market's price tag for the *entire* company = market price × shares outstanding.
- **Intrinsic value / fair value** — an estimate of what a share is *really* worth based on the business's fundamentals, as opposed to its current market price.
- **Undervalued / overvalued** — the market price is *below* (undervalued) or *above* (overvalued) the estimated fair value. Undervalued suggests a possible bargain; overvalued suggests it may be expensive.
- **Margin of safety** — the discount between price and fair value; a buffer against being wrong.

### From the income statement (a company's "profit report")

- **Revenue (sales)** — the total money the company took in from customers before any costs.
- **Earnings / net income / profit** — what's left of revenue after *all* expenses, interest, and taxes. The "bottom line."
- **EPS (earnings per share)** — net income divided by shares outstanding: profit attributable to one share. **Trailing EPS** uses the last 12 months of actual results; **forward EPS** uses analysts' estimate for the *next* 12 months.
- **Gross profit** — revenue minus the direct cost of making the product/service.
- **Gross margin** — gross profit ÷ revenue, as a percentage. Higher means the company keeps more of each sales dollar; a rising trend suggests pricing power or improving efficiency.
- **EBIT** — Earnings Before Interest and Taxes; profit from core operations, before financing and tax effects.
- **EBITDA** — Earnings Before Interest, Taxes, Depreciation, and Amortization. A rough proxy for the cash a business's operations throw off, used to compare companies with different debt levels and accounting.
- **NOPAT** — Net Operating Profit After Tax = EBIT × (1 − tax rate). The operating profit a company would earn if it had no debt, after tax.

### From the balance sheet (a company's "net-worth snapshot")

- **Assets** — everything the company owns (cash, inventory, factories, patents…).
- **Liabilities** — everything the company owes (loans, unpaid bills…).
- **Equity / book value** — assets minus liabilities: the accounting net worth belonging to shareholders.
- **Book value per share (BVPS)** — book value ÷ shares outstanding.
- **Tangible book value** — book value *after* removing "intangible" items like goodwill and patents (things you can't easily sell). A more conservative, physical-assets-only net worth.
- **Goodwill / intangibles** — accounting entries for things without physical form: brand value, acquired customer relationships, the premium paid in acquisitions. They can be worth a lot — or nothing — depending on the business.
- **Total debt** — the company's interest-bearing borrowings.
- **Cash** — money and near-money the company holds.
- **Net cash** — cash minus total debt. Positive means more cash than debt; negative means net borrower.
- **Current liabilities** — debts due within a year. **Current ratio** = current assets ÷ current liabilities, a short-term liquidity gauge (can it pay its near-term bills?).
- **Invested capital** — the total money (from lenders and shareholders) tied up in running the business; here approximated as total assets − current liabilities.

### From the cash flow statement (a company's "where the cash actually went" report)

- **Operating cash flow (OCF)** — actual cash generated by day-to-day operations (profit adjusted for non-cash items and timing).
- **Capital expenditure (capex)** — cash spent on physical assets like equipment and buildings.
- **Free cash flow (FCF)** — operating cash flow minus capex: the cash left over that *could* be returned to shareholders. The single most important input to the DCF method.

### Dividends

- **Dividend** — a cash payment some companies make to shareholders out of profits.
- **Dividend per share** — the annual dividend paid on one share.
- **Dividend growth rate** — how fast that per-share payment has been rising each year.

### Rates, risk, and "today's-money" math

- **Discounting / present value** — the idea that money in the future is worth less than money today (because today's money can be invested to earn a return). "Discounting" converts a future amount into its equivalent value today.
- **Discount rate** — the annual rate used to do that conversion. A higher discount rate makes future cash worth less today.
- **Risk-free rate** — the return you can earn with essentially no risk, proxied by the **10-year US Treasury yield** (the interest rate on 10-year US government bonds). It's the baseline every other return is compared against.
- **Beta** — how much a stock swings relative to the overall market. Beta 1.0 = moves with the market; above 1 = more volatile; below 1 = steadier. Higher beta ⇒ investors demand a higher return.
- **Market risk premium** — the *extra* return investors expect from stocks over the risk-free rate for taking on stock-market risk (this tool uses 5%).
- **CAPM (Capital Asset Pricing Model)** — a standard formula for the return shareholders require: `risk-free rate + beta × market risk premium`. Its output is the **cost of equity**.
- **Cost of equity** — the annual return shareholders expect for owning the stock (from CAPM).
- **Cost of debt** — the interest rate a company pays on its borrowings. The **after-tax** cost of debt is lower because interest is tax-deductible (the "tax shield").
- **WACC (Weighted Average Cost of Capital)** — the blended annual cost of *all* the company's funding (equity + debt), weighted by how much of each it uses. This is the discount rate the DCF uses. A higher WACC lowers the valuation.
- **Required return (r)** — in the dividend model, the return an investor demands to hold the stock (equal to the cost of equity from CAPM).
- **Terminal value** — an estimate of *all* the cash flows beyond the explicit forecast horizon, rolled into one lump sum. Most of a DCF's value often lives here.
- **Terminal / perpetual growth rate** — the modest rate (this tool uses 2.5%) at which cash flows are assumed to grow forever after the forecast period, roughly matching long-run economic growth.

### Growth rates and "price-tag" ratios (multiples)

- **CAGR (Compound Annual Growth Rate)** — the smoothed, average yearly growth rate between a start and end value over several years.
- **Multiple** — a ratio comparing a company's price to some fundamental (earnings, sales, book value…). Think of it as a standardized "price tag" you can compare across companies.
- **P/E (price-to-earnings)** — price per share ÷ EPS. How many dollars you pay per dollar of annual profit. **Forward P/E** uses *next year's* expected EPS.
- **EV (enterprise value)** — market cap + debt − cash: the cost to buy the *whole* business including taking on its debt.
- **EV/EBITDA** — enterprise value ÷ EBITDA; a debt-neutral way to compare valuations.
- **P/S (price-to-sales)** — price ÷ revenue per share. Useful when a company has little or no profit yet.
- **P/B (price-to-book)** — price ÷ book value per share. Common for banks and asset-heavy firms.
- **Sector** — the industry a company belongs to (Technology, Healthcare, Energy…). Typical multiples differ a lot by sector, so this tool uses sector-specific benchmarks.

### Quality indicators

- **ROIC (Return on Invested Capital)** — NOPAT ÷ invested capital: how much operating profit the company squeezes from each dollar of capital. Compared against WACC to judge whether the company *creates* or *destroys* value.
- **ROA (Return on Assets)** — net income ÷ total assets: profit generated per dollar of assets.
- **Asset turnover** — revenue ÷ total assets: how efficiently assets are used to generate sales.
- **Accruals** — the gap between reported profit and actual cash flow. Large positive accruals (profit >> cash) can be a red flag for aggressive accounting.
- **Dilution** — issuing new shares, which shrinks each existing shareholder's slice.
- **Leverage** — how much debt a company uses relative to its assets.
- **Piotroski F-Score** — a 0–9 checklist of financial-health signals; higher is healthier (see [§14](#14-quality-metrics)).
- **Institutional ownership** — the share of the company held by big investors (funds, pensions). **Insider ownership** — the share held by the company's own executives and directors.

---

## 3. Installation and Usage

### Requirements

```
Python 3.10+
yfinance >= 1.3.0
rich >= 15.0.0
numpy >= 1.24.0
pandas >= 2.0.0
streamlit >= 1.38.0
textual >= 1.0.0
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

### The three interfaces at a glance

```bash
python3 tui.py                         # interactive terminal app — live-editable fields
python3 tui.py AAPL                    # ...loading a ticker on startup

python3 valuation.py AAPL              # one-shot command-line report
python3 valuation.py AAPL MSFT GOOGL   # batch comparison

python3 -m streamlit run app.py        # graphical app in your browser (localhost:8501)
```

### Which interface should I use?

All three run the **same five valuation methods** on the same data. They differ only in how you interact with them:

| | **Terminal app** (`tui.py`) | **Command line** (`valuation.py`) | **Graphical app** (`app.py`) |
|---|---|---|---|
| Best for | Live "what-if" experiments: change a number, see results move instantly | Quick one-shot reports, batch screening, scripting/automation | A polished, click-driven experience in the browser |
| How results update | **Live** — every keystroke recomputes | Printed once per run | On button click |
| Edit individual inputs by hand | ✅ every field, live | Only `--growth` / `--wacc` overrides | ✅ (Manual input mode) |
| Fetch live data from Yahoo | ✅ | ✅ | ✅ |
| Multiple tickers side by side (batch) | ❌ one company at a time | ✅ | ✅ |
| DCF sensitivity grid | ❌ | ✅ | ✅ |
| Quality metrics panel | ❌ (shows summary + warnings) | ✅ | ✅ |
| One-shot JSON / CSV download | ❌ | ✅ | ✅ (download buttons) |
| Append to shared CSV log | ✅ (`Ctrl+E`) | ✅ (`--log`) | ✅ (button) |
| Needs a browser | ❌ | ❌ | ✅ |

**Rule of thumb:** use **`tui.py`** when you want to *play with the assumptions* and watch the valuation react; use the **CLI** for fast reports, batches, and scripting; use the **GUI** for the richest single-company report with charts and downloads.

### Step-by-step: interactive terminal app (tui.py)

This is the new live, editable interface. Type a company name or ticker to load real data, then edit *any* field and watch all five methods recompute instantly. (A full reference — every field, every keystroke convention, and a worked example — is in [§5](#5-the-interactive-terminal-app-tuipy--full-reference).)

1. Run `python3 tui.py` (or `python3 tui.py AAPL` to load a company immediately). The whole
   terminal turns into a two-column app: **inputs on the left, live results on the right.**
2. In the **"Company name or ticker"** box at the top left, type e.g. `AAPL` or `Apple` and
   press **Enter**. A status line shows progress while the data is fetched (using the 24-hour
   cache if available). All the input fields below fill in automatically and results appear
   on the right.
3. **Edit any field** in the left column — price, shares, growth, WACC, sector, etc. The
   results pane on the right updates on **every keystroke**. No button to press.
4. To model a company by hand instead, skip step 2, leave the ticker box empty, and just
   type numbers into the fields (see [§5](#5-the-interactive-terminal-app-tuipy--full-reference) for the format of each).
5. Read the right pane: header (name, price, sector, risk-free rate), the Valuation Results
   table, the Summary panel with the verdict, and any Warnings.
6. Press **`Ctrl+E`** to append the current company to the shared CSV log (the file path is
   editable at the bottom of the left column), **`Ctrl+R`** to reset all fields to blank
   (manual-entry mode), or **`q`** to quit.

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
     table in [§15](#15-the-summary-and-verdict)).
4. In the main panel, type one or more tickers or company names into the text box, e.g.
   `AAPL` or `AAPL, MSFT, GOOGL` (commas or spaces both work).
5. (Optional) Check **Use cached data (24h)** to reuse a same-day local cache instead of
   re-fetching from Yahoo Finance (see [§17](#17-data-caching)).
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
10. Use **Download JSON** / **Download CSV** to save the results, or **➕ Append to log** to
    add a row per company to the shared, growing CSV log (see [§16](#16-batch-mode-and-export)).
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
   [§9](#9-method-2--comparable-company-analysis-comps).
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
11. Use **Download JSON** / **Download CSV** to save the results, or **➕ Append to log** to
    add this company as a row in the shared, growing CSV log (see [§16](#16-batch-mode-and-export)).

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
   Warnings panel (see [§7](#7-reading-the-output) for what each section means).
5. For a batch (2+ tickers), a comparison table is printed after the individual reports —
   or use `--summary-only` to print just that table.
6. Add flags as needed to override assumptions or change output format — see
   [§4](#4-cli-reference) for the full list, e.g.:
   ```bash
   python3 valuation.py AAPL --growth 0.08 --wacc 0.11 --json
   ```

---

## 4. CLI Reference

```
usage: valuation [-h] [--growth RATE] [--wacc RATE] [--years N]
                 [--weights W] [--json] [--csv]
                 [--log] [--log-path PATH]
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
| `--weights W` | Custom method weights as five comma-separated floats in order DCF,Comps,Asset-Based,DDM,Analyst. Example: `--weights 0.4,0.3,0.1,0.1,0.1`. The fair value estimate is a weighted average, so this **does** change the verdict (see [§15](#15-the-summary-and-verdict)). |
| `--json` | Print all results as a JSON array and exit. Useful for scripting or piping to other tools. |
| `--csv` | Print all results as CSV and exit. Includes one row per ticker with a column per method. |
| `--log` | **Append** one row per ticker to a single, growing CSV log file (see [§16](#16-batch-mode-and-export)). Unlike `--csv`, this does not print — it accumulates history across runs. |
| `--log-path PATH` | Path for the `--log` file. Defaults to `./valuations_log.csv`, or `$STOCK_VALUE_LOG` if set. |
| `--no-cache` | Skip the local data cache and always re-fetch from Yahoo Finance. |
| `--no-sensitivity` | Skip the DCF sensitivity table (useful if you want a more compact report). |
| `--no-quality` | Skip the Quality Metrics section. |
| `--summary-only` | In batch mode, print only the comparison table — skip the full per-ticker analysis. |

> **Note on the `RATE` format:** the CLI flags `--growth` and `--wacc` take a **decimal**
> (`0.12` = 12%). This differs from the terminal app (`tui.py`), where percentage fields
> take a **whole number** (`12` = 12%). See [§5](#5-the-interactive-terminal-app-tuipy--full-reference).

### Environment variables

| Variable | Description |
|---|---|
| `FRED_API_KEY` | If set, the 10-year Treasury rate is fetched from the FRED API (Federal Reserve) instead of Yahoo Finance. FRED is more reliable and authoritative for this data. Get a free key at [fred.stlouisfed.org](https://fred.stlouisfed.org/). |
| `STOCK_VALUE_LOG` | If set, the default path for the append-only export log (used by CLI `--log`, the GUI "Append to log" button, and the TUI's `Ctrl+E`) when no explicit path is given. Defaults to `./valuations_log.csv` otherwise. |

Set it for the current shell session before running any interface:

```bash
export FRED_API_KEY=your_key_here
python3 valuation.py AAPL
# or
python3 tui.py AAPL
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

## 5. The Interactive Terminal App (tui.py) — Full Reference

`tui.py` is a **persistent, full-screen terminal application**. Unlike the command line —
which prints one report and exits — it stays open, shows editable input fields, and
**recomputes all five valuation methods live as you type**. It's the fastest way to ask
"what if?" questions: bump the growth rate, change the sector, halve the share price, and
watch the fair value and verdict move in real time.

It is built with [Textual](https://textual.textualize.io/) and shares the exact same
valuation engine (`core.run_all_methods`) as the CLI and the GUI, so the numbers are
identical — only the interaction differs.

### Launching it

```bash
python3 tui.py            # start empty; type a ticker to load a company
python3 tui.py AAPL       # start with Apple already loaded
```

Run it in a real terminal (it takes over the whole window). To leave at any time, press
**`q`**. If `textual` isn't installed, run `pip install -r requirements.txt` first.

### The screen at a glance

The window is split into two columns:

```
┌ Stock Intrinsic Value Calculator ─────────────────────────────────────────────┐
│ INPUTS (left, scrollable)              │ LIVE RESULTS (right, scrollable)      │
│                                        │                                       │
│ Company name or ticker:                │  ┌ Apple Inc. (AAPL) ──────────────┐  │
│ [ AAPL                    ]  (Enter)   │  │ Price: $212.50  Sector: Tech    │  │
│ status: loaded from Yahoo Finance      │  └─────────────────────────────────┘  │
│                                        │   Method   Fair Value  vs.Price  bar  │
│ Valuation drivers                      │   DCF      $198        -6.8%     ███░  │
│ Price ($)          [ 212.50        ]   │   Comps    $205        -3.5%     ████  │
│ Shares out         [ 15.60B        ]   │   ...                                  │
│ Beta               [ 1.24          ]   │  ┌ Summary ────────────────────────┐  │
│ ...                                    │  │ Simple average   $201           │  │
│ Sector             [ Technology  ▾ ]   │  │ Weighted average $200           │  │
│                                        │  │ Fair range       $171 – $231    │  │
│ DCF overrides (blank = auto)           │  │ FAIRLY VALUED                   │  │
│ DCF growth (%)     [             ]      │  └─────────────────────────────────┘  │
│ WACC (%)           [             ]      │  ┌ Warnings ───────────────────────┐  │
│ DCF years          [ 10          ]      │  │ ⚠ ...                           │  │
│ Risk-free (%)      [ 4.30        ]      │  └─────────────────────────────────┘  │
└────────────────────────────────────────┴───────────────────────────────────────┘
 q Quit   ctrl+r Reset to blank
```

- **Left column** — the ticker box, then the input fields, all scrollable.
- **Right column** — the live results (header, results table, summary + verdict, warnings), scrollable.
- **Footer** (bottom) — reminds you of the keyboard shortcuts.

### Two ways to use it

1. **Start from a real company.** Type a ticker or name in the top box and press **Enter**.
   The app fetches live data (via the 24-hour cache when possible), fills in every field,
   and shows the results. From there, edit any field to run "what-if" scenarios against the
   real numbers.
2. **Start from scratch (manual entry).** Leave the ticker box empty and type values into
   the fields by hand. This values a private company, an offline scenario, or a purely
   hypothetical business — the same idea as the GUI's "Manual input" mode.

You can freely mix the two: fetch a real company, then overwrite a few fields to test a
scenario. Press **`Ctrl+R`** to wipe everything back to blank.

### The ticker box

- Type a **ticker** (`AAPL`) or a **company name** (`Apple`) and press **Enter** to fetch.
- The **status line** just below shows what's happening: *Resolving…*, *fetching…*,
  *loaded from cache / Yahoo Finance*, or an error like *Could not resolve "…"*.
- Fetching happens in the background, so the app stays responsive.
- Only this box waits for **Enter** (because it makes a network call). Every *other* field
  updates results immediately as you type.

### Input group A — "Valuation drivers"

These write directly into the company's data and feed the five methods. Edit any of them
and results recompute instantly.

| Field | Plain meaning ([glossary](#2-key-terms-in-plain-english-glossary)) | Mainly feeds |
|---|---|---|
| **Price ($)** | Current share price | Every "vs. Price" comparison and the verdict |
| **Shares out** | Shares outstanding | DCF, Comps, Asset-Based |
| **Beta** | Volatility vs. the market | DCF (via CAPM), DDM |
| **EPS (trailing)** | Last-12-months earnings per share | Comps (P/E) |
| **EPS (forward)** | Next-12-months expected EPS | Comps (Forward P/E) |
| **Revenue** | Total sales | Comps (P/S) |
| **EBITDA** | Operating cash-proxy profit | Comps (EV/EBITDA) |
| **Book value / share** | Accounting net worth per share | Comps (P/B), Asset-Based |
| **Total debt** | Interest-bearing borrowings | DCF (net cash), Comps (EV) |
| **Cash** | Cash and equivalents | DCF (net cash), Comps (EV) |
| **Dividend / yr ($)** | Annual dividend per share | DDM |
| **FCF override (base)** | Free cash flow to start the DCF from | DCF |
| **Div growth override** | Dividend growth rate (%) | DDM |
| **Analyst target** | Consensus mean price target | Analyst Consensus |
| **# Analysts** | How many analysts cover it | Analyst Consensus (confidence) |
| **Sector** (dropdown) | Industry, sets the Comps benchmark multiples | Comps |

When you **fetch** a real company, these are filled from live data. When a field is blank,
the method that needs it is skipped with a warning (exactly like missing data from Yahoo).

**About "FCF override (base)":** in fetch mode the DCF normally starts from the most recent
free cash flow on the fetched cash-flow statement. Typing a value here **replaces** that
starting point — handy for testing a normalized or hypothetical cash-flow level. Leave it
blank to use the fetched value.

### Input group B — "DCF overrides (blank = auto)"

These four tune the DCF (and the risk-free rate that also feeds DDM). Their defining
feature: **leave a field blank and the app computes it automatically** from the data;
type a value to force your own.

| Field | Blank (auto) behavior | Typed behavior |
|---|---|---|
| **DCF growth (%)** | Growth = historical FCF CAGR (capped +25% / −20%) | Uses your rate, marked `[override]` |
| **WACC (%)** | WACC computed from CAPM + cost of debt (floored at 6%) | Uses your discount rate |
| **DCF years** | Defaults to 10 | Projects that many years |
| **Risk-free (%)** | Live 10-year Treasury yield (fetched at startup) | Uses your rate everywhere rf is needed |

When you fetch a new company, **DCF growth** and **WACC** are cleared back to blank (auto)
so the DCF reflects that company's own fundamentals until you deliberately override them.

### How to type values — input conventions

The app parses what you type as you go. A few rules make everything predictable:

- **Money fields** (Shares out, Revenue, EBITDA, Total debt, Cash, FCF override) accept:
  - plain numbers: `15600000000`
  - **magnitude suffixes**: `K` (thousand), `M` (million), `B` (billion), `T` (trillion) —
    so `15.6B` = 15,600,000,000.
  - optional `$` and thousands commas: `$15,600,000,000` also works.
- **Percentage fields** (DCF growth, WACC, Risk-free, Div growth override) take a
  **whole-number percent**: type **`12`** for 12%, **`9.5`** for 9.5%.
  ⚠️ **Do not type `0.12`** — that would be read as 0.12%. (This is the opposite of the
  CLI's `--growth 0.12` convention; the app uses whole numbers because they're easier to
  type live.)
- **Plain-number fields** (Price, Beta, EPS, Book value/share, Dividend, Analyst target)
  take the number as-is: `212.50`, `1.24`.
- **Whole-count fields** (DCF years, # Analysts) take integers: `10`, `27`.
- **Blank a field** to remove that input. For a driver field, the dependent method is
  skipped; for an override field, it reverts to auto.
- **Invalid text** (e.g. letters in a number field) turns that box's outline **red** and is
  simply ignored until you fix it — the app never crashes on a half-typed value.

### Reading the live results (right column)

Updated on every keystroke:

- **Header panel** — company name, ticker, current price, sector, and the risk-free rate in use.
- **Valuation Results table** — one row per method:
  - **Method** — DCF, Comps, Asset-Based, DDM, Analyst.
  - **Fair Value** — that method's estimated price per share (`N/A` with a reason if it couldn't run).
  - **vs. Price** — how far the estimate sits above/below the current price, colored
    green (cheaper than fair value, i.e. undervalued), red (overvalued), or yellow (within ±5%).
  - **bar** — a proportional bar sizing each estimate against the largest one, for quick visual comparison.
  - **Key assumption** — the single most important input behind that number.
- **Summary panel** — methods used, simple average, weighted average, the ±15% fair-value
  range, and the **verdict**: `UNDERVALUED`, `FAIRLY VALUED`, or `OVERVALUED`
  (see [§15](#15-the-summary-and-verdict)). If you haven't entered a price yet, it says so
  instead of guessing.
- **Warnings panel** — the same data-quality and modelling caveats described in
  [§18](#18-warnings-and-missing-data), de-duplicated.

### Keyboard and mouse

| Key / action | Effect |
|---|---|
| **Enter** (in ticker box) | Fetch the typed ticker/company |
| Type in any other field | Recompute results immediately |
| **Tab** / **Shift+Tab** | Move focus to the next / previous field |
| Mouse click | Focus a field or the sector dropdown; scroll either column |
| **Ctrl+E** | Append the current company as one row to the log CSV (see below) |
| **Ctrl+R** | Reset every field to blank (manual-entry mode) |
| **q** | Quit the app |

### Appending to the running log

The last field in the left column, **"Log CSV path"**, is prefilled with the default log
location (`./valuations_log.csv`, or `$STOCK_VALUE_LOG` if set). Press **`Ctrl+E`** to append
the currently displayed company — every input, method value, assumption, and quality metric —
as a single new row to that file, creating it on first use. The status line confirms the
write. Edit the path field first to log somewhere else. This is the same shared log the CLI
`--log` flag and the GUI button write to; see [§16](#16-batch-mode-and-export) for the
full column list.

### What the terminal app does *not* show

To stay fast and uncluttered, `tui.py` intentionally omits some sections that the CLI and
GUI provide. Use those interfaces when you need:

- the **DCF sensitivity grid** ([§13](#13-dcf-sensitivity-table)),
- the full **Quality Metrics** panel — ROIC/WACC, gross-margin trend, Piotroski F-Score,
  ownership ([§14](#14-quality-metrics)),
- **batch / multi-company** comparison (the app handles one company at a time),
- one-shot **JSON / CSV download** ([§16](#16-batch-mode-and-export)) — though the app *can*
  append to the shared CSV log with `Ctrl+E` (see above),
- a per-method **Confidence** rating (the app shows the estimate and key assumption instead).

### Worked example — value Apple, then stress-test it

1. `python3 tui.py AAPL` — Apple loads; the right pane shows all five methods and a verdict.
2. The DCF looks optimistic. In **DCF growth (%)**, type `5` to force a conservative 5%
   growth. The DCF fair value (and the averages/verdict) drop immediately.
3. Worried about interest rates? In **WACC (%)**, type `11`. Higher discount rate ⇒ lower
   DCF ⇒ watch the verdict possibly flip toward OVERVALUED.
4. Curious how the market would price Apple as a utility? Change the **Sector** dropdown to
   `Utilities`. The Comps estimate re-benchmarks to utility multiples on the spot.
5. Test a cash-rich scenario: bump **Cash** to `200B`. Net cash rises, nudging the DCF up.
6. Press **Ctrl+R** to clear everything, then hand-build a hypothetical company: Price `50`,
   Shares out `100M`, FCF override `20M`, DCF growth `8`, Book value/share `12`. Results
   compute from your numbers alone — no internet needed.

---

## 6. How Data Is Fetched

All data comes from **Yahoo Finance via the `yfinance` library**. No API key is required for basic use.

### What gets fetched

| Data | Source | Used in |
|---|---|---|
| Current stock price | `yf.Ticker.info` | All methods, verdict |
| Shares outstanding | `yf.Ticker.info` | DCF, Comps, Asset-Based |
| Beta | `yf.Ticker.info` | DCF (CAPM), DDM |
| Trailing EPS | `yf.Ticker.info` | Comps |
| Forward EPS | `yf.Ticker.info` | Comps (Forward P/E) |
| Revenue, EBITDA | `yf.Ticker.info` | Comps |
| Book value per share | `yf.Ticker.info` | Comps, Asset-Based |
| Total debt, total cash | `yf.Ticker.info` | DCF, Comps |
| Annual cash flow statement | `yf.Ticker.cashflow` | DCF |
| Annual income statement | `yf.Ticker.income_stmt` | Quality Metrics (ROIC, gross margin, Piotroski) |
| Annual balance sheet | `yf.Ticker.balance_sheet` | Asset-Based, Quality Metrics |
| Trailing annual dividend rate | `yf.Ticker.info` | DDM |
| Historical dividend payments | `yf.Ticker.dividends` | DDM |
| 10-year US Treasury yield | `yf.Ticker("^TNX").info` or FRED | DCF (WACC), DDM |
| Analyst price targets | `yf.Ticker.info` | Analyst Consensus method |
| Institutional / insider ownership | `yf.Ticker.info` | Quality Metrics |

Yahoo Finance data has known gaps and occasional errors. The tool always checks for missing values and either falls back to a safe default or skips the method with a warning.

### Ticker resolution

When you type a company name, the tool:

1. Tries the input as a ticker symbol directly.
2. If no price data is found, calls `yf.Search()` and picks the first result that is a US-listed equity (exchange codes NMS, NYQ, NGM, NCM, ASE, PCX).
3. If that also fails, it skips the ticker with an error.

If it resolves to the wrong company, use the exact ticker symbol instead.

---

## 7. Reading the Output

The CLI report (and the GUI's on-screen report) has these sections, in order. The terminal
app (`tui.py`) shows a condensed subset — see [§5](#5-the-interactive-terminal-app-tuipy--full-reference).

### Header panel
Company name, ticker, current market price, sector, and the live risk-free rate.

### Valuation Results table
One row per method. Each row shows:
- **Fair Value** — the implied price per share from that method
- **Confidence** — data quality signal (HIGH / MED / LOW) based on how much reliable input data was available *(CLI and GUI only)*
- **vs. Market** — how far above or below the current price the estimate sits (green = undervalued, red = overvalued, yellow = within ±5%)
- **Value Bar** — a proportional bar showing the estimate relative to the highest estimate across all methods
- **Key Assumptions** — the most important inputs used in that calculation

If a method produced no result, the row shows `N/A` and an explanation.

### DCF Sensitivity Table
A 5×5 grid showing how the DCF fair value changes as FCF growth rate (rows) and WACC (columns) vary around the base estimate. The cell corresponding to the actual computed values is underlined. Green = above current price, red = below. *(CLI and GUI only.)*

### Assumptions panels
One panel per method, showing every input and intermediate calculation. Always check these — a plausible-looking result produced on suspect inputs can be misleading.

### Quality Metrics panel
Financial health indicators derived from the income statement and balance sheet:
- ROIC vs WACC spread
- Gross margin level and trend
- Piotroski F-Score (9-point checklist)
- Institutional and insider ownership percentages

*(CLI and GUI only.)*

### Summary panel
Shows the simple average, the weighted average, and the resulting ±15% fair value range.

### Verdict
Compares the current market price against the fair value range: **UNDERVALUED**, **FAIRLY VALUED**, or **OVERVALUED**.

### Warnings panel
Every data quality issue or modelling caveat encountered. Always read this before drawing conclusions.

---

## 8. Method 1 — Discounted Cash Flow (DCF)

### The core idea

A company is worth the total amount of cash it will generate over its entire future lifetime, converted to today's dollars. Cash tomorrow is worth less than cash today because you could invest today's cash and earn a return on it. This conversion process is called **discounting** (see [glossary](#2-key-terms-in-plain-english-glossary)).

The DCF is generally considered the most theoretically rigorous valuation method, and also the most sensitive to its assumptions.

### Step 1: Free Cash Flow (FCF)

**Free cash flow** is the cash a business generates after paying all its operating expenses and maintaining or expanding its physical assets. It is the money left over that could theoretically be paid out to shareholders.

```
FCF = Operating Cash Flow − Capital Expenditure
```

In yfinance 1.x, the cash flow statement includes a pre-computed `Free Cash Flow` row which is used directly when available. If not, the tool falls back to `Operating Cash Flow − Capital Expenditure`. Every fiscal year the statement provides is used (typically four or five).

> **A known gap:** the `Free Cash Flow` row does not subtract stock-based compensation,
> which is a real cost to shareholders even though no cash leaves the company. For
> companies that pay staff heavily in shares — most large tech firms — this overstates
> FCF and therefore the DCF value.

### Step 2: FCF Growth Rate (CAGR)

**CAGR** stands for Compound Annual Growth Rate. It is computed across the available FCF history, capped at **+25%** on the high end and **−20%** on the low end. Override with `--growth` (CLI) or the **DCF growth (%)** field (terminal app).

If there isn't enough history to measure a growth rate at all, the tool assumes **5%** —
and says so, both as a warning and as an `[assumed]` tag next to the rate in the
assumptions panel. An assumed rate should never be mistaken for a measured one.

### Step 3: The growth rate fades toward the terminal rate

The starting growth rate is **not** applied flat across the whole projection. It fades
linearly from the year-1 rate down to the terminal growth rate (2.5%) in the final year:

```
12.6% → 11.5% → 10.4% → 9.2% → 8.1% → 7.0% → 5.9% → 4.7% → 3.6% → 2.5%
```

The assumptions panel shows this as a **"Growth path"** line.

Why: no company grows at 12% for a decade and then abruptly settles at 2.5% forever. A
flat rate followed by that cliff inflates the terminal value, because the perpetuity is
calculated off an unrealistically high final-year cash flow. Fading is standard practice
and materially more conservative — on a fast-growing company it can lower the DCF by
25–30% relative to the flat-growth approach used in earlier versions.

### Step 4–7: Discounting, Terminal Value, WACC, Net Cash

Each projected year's cash flow is discounted back to today using WACC, a **terminal
value** (Gordon Growth Model at 2.5% perpetual growth) is added for all cash beyond the
horizon, and the result is adjusted for **net cash** (cash minus debt).

> **Most of a DCF is usually the terminal value.** Even after fading, typically 50–70% of
> the answer comes from the perpetuity — i.e. from cash flows beyond the projection
> window, not from the projection itself. The assumptions panel reports this share, and a
> warning fires above 75%. When that happens, the "10-year DCF" is really a bet on two
> numbers: perpetual growth and WACC.

**WACC** (Weighted Average Cost of Capital) blends the cost of equity (from CAPM) with the after-tax cost of debt, weighted by capital structure. Override with `--wacc` (CLI) or the **WACC (%)** field (terminal app).

**Cost of Equity via CAPM:**
```
Cost of Equity = Risk-Free Rate + Beta × Market Risk Premium (5%)
```

### Sensitivity Table

Because DCF outputs are highly sensitive to WACC and growth rate, the CLI/GUI also print a 5×5 sensitivity table showing the fair value across a range of ±4pp of each assumption. This helps you understand the distribution of possible outcomes rather than treating a single point estimate as authoritative.

---

## 9. Method 2 — Comparable Company Analysis (Comps)

### The core idea

Rather than projecting future cash flows, this method asks: **what would the market pay for this company if it were priced like a typical company in its sector?**

### Multiples used

The tool uses **five** multiples (all defined in the [glossary](#2-key-terms-in-plain-english-glossary)):

#### P/E (trailing) — Price-to-Earnings
```
Implied Price = Trailing EPS × Sector Median P/E
```

#### P/E (forward) — Forward Price-to-Earnings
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

### How the five multiples are combined

The five multiples measure only **four** independent things, because trailing and forward
P/E are both the same earnings story. So they are combined in two stages:

1. Trailing and forward P/E are averaged into a single **Earnings** estimate.
2. The headline Comps value is the **median** of the four category estimates —
   Earnings, EBITDA, Sales, Book.

Two reasons this beats a flat average of all five: a plain mean would give earnings two
votes out of five, and a median is not dragged around by one extreme multiple (typically
P/S on a low-margin business). The individual implied values are all still shown in the
assumptions panel.

The Confidence rating reflects how many multiples were available (HIGH = 4+, MED = 2–3, LOW = 1).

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
that doesn't fit any of the rows above. In the terminal app and the CLI, the company's
actual sector (or the sector you pick from the dropdown in `tui.py`) selects the row.

---

## 10. Method 3 — Asset-Based Valuation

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

## 11. Method 4 — Dividend Discount Model (DDM)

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

## 12. Method 5 — Analyst Consensus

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

**Default weight is 0%.** The method is still computed and shown in every front end, but it does not move the fair-value estimate unless you raise its weight (`--weights` / GUI slider). That keeps the center on model-based methods while still surfacing street opinion beside them.

---

## 13. DCF Sensitivity Table

The DCF fair value is extremely sensitive to its two key assumptions: FCF growth rate and WACC. A change of 1 percentage point in either can shift the result by 20–40%. The sensitivity table makes this transparent. *(Shown in the CLI and GUI; not in the terminal app.)*

### How to read it

The table shows a 5×5 grid. Rows vary the FCF growth rate from −4pp to +4pp around the base estimate; columns vary WACC from −2pp to +2pp. The underlined cell corresponds to the actual assumptions used.

- **Green** = that combination implies the stock is currently undervalued (fair value > market price)
- **Red** = that combination implies the stock is currently overvalued
- **Yellow** = within ±5% of market price

### What to look for

A "robust" undervaluation signal means most cells are green — the stock looks cheap across a wide range of assumptions. If only a narrow band of optimistic assumptions produces a green result, the DCF thesis is fragile.

Suppress this table with `--no-sensitivity` for a more compact report.

---

## 14. Quality Metrics

The Quality Metrics panel shows financial health indicators that are not part of any valuation method but help you assess whether the assumptions embedded in those methods are credible. *(Shown in the CLI and GUI; not in the terminal app.)*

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

**Interpretation** (as a fraction of the signals that could be computed):
- **7/9 or better (strong)**: financially healthy, positive momentum across most dimensions
- **5/9 to 6/9 (neutral)**: mixed signals; look at individual items
- **below 5/9 (weak)**: multiple warning signs; treat valuation estimates with extra caution

**The denominator moves.** If the statements don't contain what a signal needs (small
companies and recent listings often lack the prior-year comparatives), that signal can't
be computed and is left out of *both* halves of the score — you'll see `6/6` with a note
that three signals weren't computable, not a misleading `6/9`. Scoring a missing input as
a failure would make thin data look like a weak company. Grades are applied to the ratio,
so a partial score is judged on the same scale as a complete one.

### Ownership

- **Institutional ownership**: percentage of shares held by funds, pension plans, and other institutional investors. Very low institutional ownership (<15%) can indicate limited analyst coverage or known issues. Very high (>90%) concentrates selling pressure if sentiment shifts.
- **Insider ownership**: percentage held by directors and senior management. Higher insider ownership generally aligns management incentives with shareholders.

---

## 15. The Summary and Verdict

The summary turns five disagreeing estimates into one range. It does that in three
steps, and the first one is the one worth understanding.

### Step 1 — Methods that don't apply are excluded

**Not every method applies to every company.** A software company with no factories has
a book value near zero; a company paying a nominal dividend produces a nonsense dividend
model. Including those numbers in an average doesn't add information — it just drags the
answer toward zero.

So before averaging, the tool drops any method whose estimate sits more than **2.5×**
away from the middle of the others. Anything dropped is listed in the Summary as
*"Excluded as outliers"* and **still appears in the results table** — you always see it,
it just doesn't move the verdict.

Real example (Apple):

| Method | Estimate | |
|---|---|---|
| DCF | $68.78 | kept |
| Comps | $182.00 | kept |
| Analyst | $318.81 | kept |
| DDM | $17.54 | **excluded** — Apple's dividend is a rounding error next to its price |
| Asset-Based | $5.02 | **excluded** — Apple's book value says nothing about Apple |

Two guardrails: the filter never runs on fewer than three methods, and it can never
discard more than half of them.

> **Why this changed.** Earlier versions averaged all five methods with equal weight. For
> asset-light companies that reliably produced a far-too-low average and a spurious
> OVERVALUED verdict — driven by exactly the methods this guide tells you not to trust
> for that company type ([§19](#19-limitations-and-how-to-interpret-results)).

### Step 2 — The survivors are combined using your weights

The surviving methods are combined into a **weighted average** (default: DCF 35%,
Comps 25%, Asset-Based 15%, DDM 15%, Analyst **0%**; weights are renormalised across
whichever methods survived *and* have non-zero weight). Analyst consensus is still
computed and shown — it just does not move the fair-value center unless you raise its
weight with `--weights` (CLI) or the sidebar sliders (GUI). That default exists because
analyst targets are street opinion, not an independent model (see [§12](#12-method-5--analyst-consensus)).

This figure is labelled **"Fair value estimate"** and it is what the verdict is measured
against. Changing the weights now changes the verdict — in earlier versions it didn't,
because the verdict was built on the unweighted average instead.

The **simple average** of all methods (including excluded ones) is still displayed for
reference, so you can see what the old, undiscriminating number would have been.

### Step 3 — The range widens when methods disagree

The estimate becomes a range. The width is **not fixed** — it reflects how much the
surviving methods disagree:

```
spread    = (highest − lowest) ÷ middle       (of the surviving methods)
band      = spread ÷ 2, clamped to between ±15% and ±40%
Floor     = Estimate × (1 − band)
Ceiling   = Estimate × (1 + band)
```

**Read the width as a confidence signal:**

| Band | Meaning |
|---|---|
| **±15%** | The methods broadly agree. The estimate is as solid as this tool gets. |
| **±20–30%** | Real disagreement. Read the per-method assumptions before believing the verdict. |
| **±40%** (the cap) | The methods are irreconcilable. The verdict is close to meaningless — the honest answer is "this tool cannot value this company." |

The CLI, GUI and terminal app all print a note when the band has widened beyond the ±15%
floor.

### Verdict

| Price position | Verdict |
|---|---|
| Below the floor | **UNDERVALUED** |
| Within the band | **FAIRLY VALUED** |
| Above the ceiling | **OVERVALUED** |

A wide band mechanically pushes results toward FAIRLY VALUED. That is intentional:
when the methods can't agree, "I don't know" is the correct answer, and FAIRLY VALUED is
how this tool says it.

---

## 16. Batch Mode and Export

*(Batch comparison and one-shot JSON/CSV export are available in the CLI and GUI. The
append-only log (below) is available in **all three** interfaces; the terminal app handles
one company at a time.)*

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

### Append-only export log (all three interfaces)

Separately from the one-shot `--csv`/`--json` dumps above, the tool can maintain **one CSV
file that grows by a single line every time you export** — a running history of every
company you've valued, across sessions. This is ideal for building a watchlist log,
tracking how a valuation changes over time, or feeding a spreadsheet.

**How to append a row:**

| Interface | Action |
|---|---|
| **CLI** | Add `--log` (one row per ticker): `python3 valuation.py AAPL KO --log` |
| **Terminal app** (`tui.py`) | Press **`Ctrl+E`** to append the currently displayed company |
| **GUI** (`app.py`) | Click **➕ Append to log** under the results |

**Where the file lives** (configurable, in this precedence order):

1. An explicit path — CLI `--log-path PATH`, the GUI's "Log file path" box, or the TUI's
   "Log CSV path" field.
2. The `STOCK_VALUE_LOG` environment variable, if set.
3. Otherwise `./valuations_log.csv` in the current working directory.

The file is created (with a header row) the first time you export, and **appended to**
thereafter — the header is never rewritten, and columns stay aligned even as the file
grows. Each row is wide and self-contained, capturing **all the values** for that company:

- **Identity & market:** timestamp, ticker, name, sector, price, shares, beta, risk-free rate
- **Method fair values:** DCF, Comps, Asset-Based, DDM, Analyst
- **Aggregates:** methods used, simple average, weighted average, fair-value centre,
  band width, low/high, which methods entered the estimate, which were excluded as
  outliers, verdict
- **DCF assumptions:** base FCF, growth used, whether that growth was an assumed fallback,
  WACC used, cost of equity, terminal growth, terminal-value share, projection years,
  PV of FCFs, PV of terminal value, net cash, and whether growth/WACC were overridden
- **Comps assumptions:** each sector median multiple and each implied per-share value
- **Asset-Based assumptions:** book equity, book value/share, tangible equity, tangible BV/share, total assets, total liabilities
- **DDM assumptions:** D0, D1, growth g, required return, and whether growth was manual
- **Analyst assumptions:** mean/high/low targets, analyst count, consensus rating
- **Quality metrics:** ROIC, ROIC–WACC spread, gross-margin level & trend, Piotroski score, institutional & insider ownership
- **Warnings:** all data-quality/modelling caveats for that company, joined into one cell

All numbers are stored **raw** (e.g. `0.05` for 5%, `5000000000` for $5B), not the formatted
strings shown on screen, so the file is ready for spreadsheet math or further analysis.

---

## 17. Data Caching

To avoid hammering Yahoo Finance on repeated runs (e.g. varying `--growth` or `--wacc`), fetched data is cached locally at:

```
~/.stock_value_cache/{TICKER}_{DATE}.json
```

Cache files expire after **24 hours**. On cache hit, the CLI report notes "(using cached data from today)" and the terminal app's status line reads "loaded from cache". All three interfaces share this same file cache.

To bypass the cache from the CLI: `--no-cache`. Cache files from prior dates are never
loaded, and are now deleted automatically the next time that ticker is fetched, so the
cache directory no longer grows without bound. You can still clear it by hand with
`rm ~/.stock_value_cache/*.json`.

If a cache file can't be read (a corrupt write, or a library upgrade that changes the
serialisation format), the tool prints a warning, deletes that file, and re-fetches. It
does not fail silently — a cache that is *systematically* unreadable looks exactly like
a cold cache, and would otherwise re-download everything on every run without ever
saying so.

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

## 18. Warnings and Missing Data

The Warnings panel collects every data quality issue and modelling caveat. Always read it. It appears in all three interfaces.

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

**"Price is quoted in USD but financials are reported in EUR…" / "Converted financials…"**
ADRs and most non-US issuers quote in one currency and file in another. The tool tries
to fetch Yahoo FX (`EURUSD=X` etc.) and convert statement figures into the quote
currency. A *Converted financials…* info line means that succeeded. A *Could not fetch
an FX rate* warning means conversion failed — treat the verdict as unreliable. See
[§19](#19-limitations-and-how-to-interpret-results).

**"Not enough FCF history to measure a growth rate — assumed 5%."**
The cash flow statement had fewer than two usable years, so the DCF growth rate is a
placeholder rather than anything derived from this company. The rate also shows as
`[assumed]` in the assumptions panel. Supply your own with `--growth`, or treat the DCF
as uninformative.

**"X% of the DCF value comes from the terminal value…"**
More than 75% of the answer comes from the perpetuity beyond the projection window, so
the projection is barely doing any work — the number is a bet on perpetual growth and
WACC. Common with short `--years` values or a WACC close to the 2.5% terminal rate.

**"Excluded as outliers: …" (in the Summary, not the Warnings panel)**
Not an error. Those methods produced estimates far enough from the others that the tool
judged them inapplicable to this company and left them out of the fair value estimate.
Their values are still in the results table. See [§15](#15-the-summary-and-verdict).

---

## 19. Limitations and How to Interpret Results

### These are estimates, not facts

Every model output is only as good as its inputs and assumptions. Treat results as a calibrated estimate, not a precise truth.

### The tool assumes a US company reporting in US dollars

Three US-specific assumptions are baked in and are *not* adjusted per company: the
risk-free rate (10-year US Treasury), the corporate tax rate (21%, used for the debt tax
shield and ROIC), and the sector median multiples (US market levels — refreshable via
`$STOCK_VALUE_SECTOR_MEDIANS`).

**Currency mismatch (ADRs / foreign issuers):** when quote currency ≠ reporting currency,
the fetch path converts statement DataFrames and filing scalars (revenue, EBITDA, debt,
cash, EPS, book value) into the quote currency using Yahoo FX. Dividends and analyst
targets stay in quote currency. If FX cannot be fetched, a prominent warning is raised
and **the verdict should not be trusted**. Converted runs emit an informational note
instead of that warning.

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

Use the sensitivity table to understand the range of plausible outcomes. A stock is convincingly cheap only when it looks cheap across most of the sensitivity table, not just at the most optimistic corner. The terminal app makes this easy to feel: nudge **DCF growth** and **WACC** and watch how much the answer swings.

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

## 20. Hardcoded Assumptions Reference

These constants are at the top of `core.py` (imported by all three front ends — `valuation.py`, `app.py`, and `tui.py`):

| Constant | Value | Description |
|---|---|---|
| `MARKET_RISK_PREMIUM` | 5.0% (override via `$STOCK_VALUE_ERP`) | Expected excess return of equities over risk-free bonds |
| `TERMINAL_GROWTH_RATE` | 2.5% | Perpetual FCF growth rate after the DCF projection horizon |
| `COST_OF_DEBT_FALLBACK` | 5.0% | Pre-tax cost of debt when interest÷debt cannot be measured |
| `COST_OF_DEBT_MIN` / `MAX` | 1% / 20% | Clip bounds on measured cost of debt |
| `CORPORATE_TAX_RATE` | 21.0% | US statutory corporate tax rate for debt tax shield |
| `DCF_YEARS` | 10 | Default projection years in DCF (override with `--years`) |
| `FAIR_VALUE_BAND` | ±15% | **Minimum** half-width of the fair value range ([§15](#15-the-summary-and-verdict)) |
| `FAIR_VALUE_BAND_MAX` | ±40% | Maximum half-width, reached when methods disagree strongly |
| `OUTLIER_RATIO` | 2.5× | Distance from the median past which a method is excluded from the estimate |
| `MIN_METHODS_FOR_OUTLIERS` | 3 | Fewest valid methods before the outlier filter runs at all |
| `TERMINAL_SHARE_WARN` | 75% | Terminal-value share of DCF value that triggers a warning |
| `CACHE_TTL` | 86400s | Cache time-to-live (24 hours) |
| `RF_FALLBACK` | 4.5% | Risk-free rate used if Treasury yield fetch fails |
| `BETA_FALLBACK` | 1.0 | Beta used if Yahoo Finance does not report one |
| `CAGR_FALLBACK` | 5.0% | Growth rate assumed when history is too thin to measure one (flagged as `[assumed]`) |
| `div_growth` fallback | 4.0% | Dividend growth rate used if history is insufficient |
| `safe_cagr` FCF cap | 25% | Maximum FCF growth rate allowed in DCF |
| `safe_cagr` dividend cap | 15% | Maximum dividend growth rate in DDM |
| `safe_cagr` floor | −20% | Minimum growth rate in either context |
| WACC floor | 6% | Minimum WACC to prevent inflated valuations |
| `SECTOR_MEDIANS_AS_OF` | 2025-01 | Vintage stamp on the built-in sector multiple table |
| Default weights | DCF 35%, Comps 25%, Asset-Based 15%, DDM 15%, Analyst **0%** | Fair-value estimate; raise Analyst via `--weights` to include street targets |

> **On `MARKET_RISK_PREMIUM`:** 5.0% is a round-number stand-in. Damodaran's current
> implied US equity risk premium (January 2026) is **4.23%**, and he republishes it
> monthly at [pages.stern.nyu.edu/~adamodar](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/data.html).
> Override without editing code: `export STOCK_VALUE_ERP=0.0423`. Lowering this
> raises every DCF and DDM value; it is the single most consequential number in this table.
>
> **On cost of debt:** WACC prefers `interest expense ÷ total debt` from the income
> statement when both are available (clipped to 1–20%). Only if that fails does the tool
> fall back to 5%.
>
> **On sector medians:** refresh without editing `core.py` by pointing
> `$STOCK_VALUE_SECTOR_MEDIANS` at a JSON file:
> ```json
> {"as_of": "2026-07", "sectors": {"Technology": {"pe": 30, "fpe": 26, "ev_ebitda": 19, "ps": 6, "pb": 5.5}}}
> ```
> Partial files merge over the builtins. Missing keys keep the built-in value.
>
> **On currency:** when quote ≠ reporting currency, statement figures are converted via
> Yahoo FX before valuation. See [§19](#19-limitations-and-how-to-interpret-results).

---

## 21. Troubleshooting

**`ModuleNotFoundError: No module named 'yfinance'` (or `rich`, `streamlit`, `textual`, etc.)**
Dependencies aren't installed in the Python environment you're running. Re-run
`pip install -r requirements.txt`, and if you're using a virtual environment, make sure
it's activated first (see [§3](#3-installation-and-usage)).

**`Could not resolve 'XYZ' — skipped.` (or the same message on the terminal app's status line)**
The ticker or company name didn't match a US-listed equity on Yahoo Finance
(see [§6 Ticker resolution](#6-how-data-is-fetched)). Try the exact ticker symbol, or
check the spelling of the company name.

**No price data / empty report for a valid ticker**
Yahoo Finance occasionally returns empty data, especially for very small companies,
recently listed companies, ETFs, or during temporary API outages. Try again after a
short wait, and pass `--no-cache` (CLI) or uncheck "Use cached data" (GUI) so a stale
empty result isn't reused.

**The terminal app (`tui.py`) shows a garbled layout or won't start**
It needs a real, reasonably sized terminal. Don't pipe or redirect its output, make the
window at least ~90 columns wide, and ensure `textual` is installed. If your terminal is
very old, update it or use the CLI/GUI instead.

**A field in the terminal app won't accept my number / its box outlines red**
The value couldn't be parsed and is being ignored until fixed. Check the format for that
field type in [§5, "How to type values"](#5-the-interactive-terminal-app-tuipy--full-reference) —
most commonly this is typing `0.12` in a percentage field (which expects `12`) or stray
letters in a number field.

**Streamlit doesn't open a browser tab, or "port already in use"**
Open the URL printed in the terminal manually (usually `http://localhost:8501`). If the
default port is busy, run on a different port:
```bash
python3 -m streamlit run app.py --server.port 8502
```

**Results look frozen / don't change after editing inputs in the GUI**
The GUI memoizes ticker resolution, the risk-free rate, and (optionally) financial data
for up to an hour per session — see [§17](#17-data-caching). Restart the Streamlit
server for a fully clean slate. *(This does not affect the terminal app, which recomputes
live on every keystroke.)*

**Numbers seem wildly off from what you expected**
Check the inputs that fed each calculation — a single bad input (e.g. shares outstanding
in the wrong units) can throw off every method. In the CLI/GUI, expand "Assumptions by
method"; in the terminal app, read the "Key assumption" column and the Warnings panel.

**The verdict says OVERVALUED but most methods look reasonable**
Check the **"Excluded as outliers"** line and the band width in the Summary. If the band
is at ±40%, the surviving methods disagree so much that the verdict carries almost no
information — read the individual estimates instead. See
[§15](#15-the-summary-and-verdict).

**Results differ from an older version of this tool**
Two deliberate changes move nearly every number. The DCF now fades its growth rate toward
the terminal rate instead of holding it flat ([§8](#8-method-1--discounted-cash-flow-dcf)),
which lowers DCF values — by 25–30% for fast-growing companies. And the verdict is now
based on a weighted average of the applicable methods rather than a flat average of all
five ([§15](#15-the-summary-and-verdict)). Both changes make results more conservative and
more sensitive to your `--weights`.

**Clearing the local data cache**
```bash
rm ~/.stock_value_cache/*.json
```

**Verifying a change you made to the code**
```bash
python3 test_core.py
```
Runs the regression suite (no pytest needed). Every test names the defect it guards
against; add a case when you change valuation behaviour.
