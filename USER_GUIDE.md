# Stock Intrinsic Value Calculator — User Guide

## Table of Contents

1. [What This Tool Does](#1-what-this-tool-does)
2. [Installation and Usage](#2-installation-and-usage)
3. [How Data Is Fetched](#3-how-data-is-fetched)
4. [Reading the Output](#4-reading-the-output)
5. [Method 1 — Discounted Cash Flow (DCF)](#5-method-1--discounted-cash-flow-dcf)
6. [Method 2 — Comparable Company Analysis (Comps)](#6-method-2--comparable-company-analysis-comps)
7. [Method 3 — Asset-Based Valuation](#7-method-3--asset-based-valuation)
8. [Method 4 — Dividend Discount Model (DDM)](#8-method-4--dividend-discount-model-ddm)
9. [The Summary and Verdict](#9-the-summary-and-verdict)
10. [Warnings and Missing Data](#10-warnings-and-missing-data)
11. [Limitations and How to Interpret Results](#11-limitations-and-how-to-interpret-results)
12. [Hardcoded Assumptions Reference](#12-hardcoded-assumptions-reference)

---

## 1. What This Tool Does

This script attempts to answer a single question: **what is a share of this company actually worth, independent of what the market is currently charging for it?**

That concept is called **intrinsic value** — the theoretical fair price based on the company's fundamentals, not on supply and demand or investor sentiment. The gap between a stock's market price and its intrinsic value is what Benjamin Graham (Warren Buffett's mentor) called the **margin of safety**.

Because no single valuation method is definitive, the script calculates intrinsic value four different ways, each based on a different theory of what gives a company worth:

| Method | Core idea |
|---|---|
| DCF | The company is worth the sum of all the cash it will ever generate, discounted back to today |
| Comps | The company should trade at the same multiples as its sector peers |
| Asset-Based | The company is worth what you could recover if you liquidated it today |
| DDM | The company is worth the sum of all its future dividend payments, discounted back to today |

Each method has blind spots. The goal is to triangulate — if all four methods agree, you can be more confident; if they diverge wildly, treat the result with extra scepticism.

---

## 2. Installation and Usage

### Requirements

```
Python 3.10+
yfinance >= 1.3.0
rich >= 15.0.0
numpy >= 1.24.0
pandas >= 2.0.0
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Run the script

```bash
python3 valuation.py
```

You will be prompted for a company name or ticker symbol:

```
Enter company name or ticker: Apple Inc
```

or

```
Enter company name or ticker: AAPL
```

Both work. If you enter a name, the script searches Yahoo Finance and picks the most likely US-listed equity match. If you enter a ticker directly, it validates it first and uses it as-is.

---

## 3. How Data Is Fetched

All data comes from **Yahoo Finance via the `yfinance` library**. No API key or account is required.

### What gets fetched

| Data | Source | Used in |
|---|---|---|
| Current stock price | `yf.Ticker.info` | All methods, verdict |
| Shares outstanding | `yf.Ticker.info` | DCF, Comps, Asset-Based |
| Beta | `yf.Ticker.info` | DCF (CAPM), DDM |
| EPS, Revenue, EBITDA | `yf.Ticker.info` | Comps |
| Book value per share | `yf.Ticker.info` | Comps, Asset-Based |
| Total debt, total cash | `yf.Ticker.info` | DCF, Comps |
| Annual cash flow statement | `yf.Ticker.cashflow` | DCF |
| Annual balance sheet | `yf.Ticker.balance_sheet` | Asset-Based |
| Trailing annual dividend rate | `yf.Ticker.info` | DDM |
| Historical dividend payments | `yf.Ticker.dividends` | DDM |
| 10-year US Treasury yield | `yf.Ticker("^TNX").info` | DCF (WACC), DDM |

Yahoo Finance data has known gaps and occasional errors. The script always checks for missing values and either falls back to a safe default or skips the method with a warning rather than crashing.

### Ticker resolution

When you type a company name, the script:

1. Tries the input as a ticker symbol directly.
2. If no price data is found, calls `yf.Search()` and picks the first result that is a US-listed equity (exchange codes NMS, NYQ, NGM, NCM, ASE, PCX).
3. If that also fails, it returns nothing and exits with an error.

If the script resolves to the wrong company, run it again with the exact ticker symbol instead of the name.

---

## 4. Reading the Output

The report has five sections:

### Header panel
Shows the company name, ticker, current market price, sector, and the live risk-free rate fetched from the Treasury yield.

### Valuation Results table
One row per method. Each row shows:
- **Fair Value Est.** — the implied price per share from that method
- **vs. Market** — how far above or below the current price the estimate sits (green = undervalued by that method, red = overvalued, yellow = within 5%)
- **Key Assumptions** — the three most important inputs used in that calculation

If a method produced no result, the row shows `N/A` and an explanation of why.

### Assumptions panels
One collapsible panel per method, showing every input value and intermediate calculation. These allow you to check whether the numbers fed into each model look reasonable for the specific company.

### Summary panel
Averages the valid results across methods and applies a ±15% band to create a fair value range.

### Verdict
Compares the current market price against the fair value range and gives a one-line conclusion: **UNDERVALUED**, **FAIRLY VALUED**, or **OVERVALUED**.

### Warnings panel
Lists every data quality issue or modelling caveat encountered. Always read this section — a clean result produced on incomplete data can be very misleading.

---

## 5. Method 1 — Discounted Cash Flow (DCF)

### The core idea

A company is worth the total amount of cash it will generate over its entire future lifetime, converted to today's dollars. Cash tomorrow is worth less than cash today because you could invest today's cash and earn a return on it. This conversion process is called **discounting**.

The DCF is generally considered the most theoretically rigorous valuation method, and also the most sensitive to its assumptions.

### Step 1: Free Cash Flow (FCF)

**Free cash flow** is the cash a business generates after paying all its operating expenses and maintaining or expanding its physical assets. It is the money left over that could theoretically be paid out to shareholders.

```
FCF = Operating Cash Flow − Capital Expenditure
```

- **Operating Cash Flow** is the cash produced by running the business day-to-day: collecting from customers, paying suppliers, employees, taxes, and interest. It excludes the effects of financing decisions (issuing stock or debt) and investing activities.
- **Capital Expenditure (CapEx)** is money spent on physical assets — buildings, machinery, infrastructure — needed to sustain or grow the business. It is not included in operating cash flow but must be subtracted to get the "free" portion.

In yfinance 1.x, the cash flow statement includes a pre-computed `Free Cash Flow` row. When that is available, it is used directly. If not, the script falls back to `Operating Cash Flow − Capital Expenditure`.

The script pulls the last four complete fiscal years of FCF from Yahoo Finance's annual cash flow statement.

### Step 2: FCF Growth Rate (CAGR)

**CAGR** stands for Compound Annual Growth Rate. It is the single steady rate at which a value would have to grow each year to go from a starting point to an ending point over a given number of years. It smooths out year-to-year volatility into one representative number.

```
CAGR = (End Value / Start Value) ^ (1 / Years) − 1
```

The script computes this across the available FCF history (up to four years). It then caps the result at **+25%** on the high end — because projecting more than 25% annual growth over a decade is almost always overoptimistic — and **−20%** on the low end. If the start or end FCF is negative (making a CAGR calculation meaningless), the script falls back to the average year-on-year growth rate across periods where the prior year was positive.

If the resulting growth rate is negative, the script continues with the calculation but adds a warning, because projecting declining cash flows forever leads to a very conservative (and potentially misleading) valuation.

### Step 3: Projecting FCF for 10 Years

Starting from the most recent year's FCF as the base, the script compounds the growth rate forward for ten years:

```
FCF_year_n = FCF_base × (1 + growth_rate)^n
```

Ten years is a common DCF horizon. It is long enough to capture a meaningful portion of the company's future value but short enough that the projections are not purely speculative.

### Step 4: Discounting — Present Value (PV)

Each future year's projected FCF is discounted back to today using the **discount rate** (WACC, explained below):

```
PV of FCF_n = FCF_n / (1 + discount_rate)^n
```

This reflects the time value of money: $100 received in year 5 is worth less than $100 today, because you could invest $100 today and have more than $100 in year 5.

The sum of all ten discounted FCFs is `PV of FCFs` in the assumptions panel.

### Step 5: Terminal Value

No company stops generating cash at year 10. The **terminal value** captures all cash flows from year 11 onward, which are assumed to grow at a slow, stable perpetual rate — here fixed at **2.5%**, roughly in line with long-run nominal GDP growth.

This is computed using the **Gordon Growth Model** (explained in detail under the DDM section, where it also appears):

```
Terminal Value = FCF_year_10 × (1 + perpetual_growth) / (WACC − perpetual_growth)
```

The terminal value is then discounted back from year 10 to today:

```
PV of Terminal Value = Terminal Value / (1 + WACC)^10
```

For most companies, the terminal value contributes 50–70% of the total DCF estimate. This means the overall result is very sensitive to both WACC and the perpetual growth rate — small changes in either produce large swings in the output.

### Step 6: WACC (Weighted Average Cost of Capital)

**WACC** is the overall rate of return that all of the company's capital providers — shareholders and lenders — require. It is used as the discount rate because it represents the minimum return the company must earn on its assets to satisfy everyone who has a claim on the business.

WACC blends two costs together, weighted by how much of the company is funded by each source:

```
WACC = (Equity Weight × Cost of Equity) + (Debt Weight × Cost of Debt after tax)
```

Where:
- **Equity Weight** = Market Capitalisation / (Market Cap + Total Debt)
- **Debt Weight** = Total Debt / (Market Cap + Total Debt)
- **Cost of Debt after tax** = Cost of Debt × (1 − Corporate Tax Rate)

The tax adjustment on debt exists because interest payments are tax-deductible, making debt cheaper than its headline rate in effective terms. The script uses a flat **5% pre-tax cost of debt** and a **21% corporate tax rate** (the US statutory rate) as fixed approximations, since extracting the exact interest rate from public filings would require more complex parsing.

WACC is floored at **6%** to prevent unrealistically low discount rates (which would inflate valuations).

#### Cost of Equity via CAPM

The **Capital Asset Pricing Model (CAPM)** estimates the return shareholders require for the risk they take by investing in this specific stock:

```
Cost of Equity = Risk-Free Rate + Beta × Market Risk Premium
```

Each term:

**Risk-Free Rate (rf):** The return you can earn with zero risk — in practice, the yield on 10-year US Treasury bonds, which are considered the safest investment in the world because the US government can always print dollars to repay them. The script fetches this live from Yahoo Finance (`^TNX`), which reports it as a percentage (e.g., 4.477) that is then divided by 100. If the fetch fails, it falls back to 4.5%.

**Beta (β):** A measure of how much the stock's price moves relative to the overall market. A beta of 1.0 means the stock moves in lockstep with the market. A beta of 1.5 means it tends to move 50% more than the market in either direction (higher risk). A beta of 0.5 means it moves only half as much (lower risk). Beta is fetched from Yahoo Finance, which computes it against the S&P 500. If unavailable, it defaults to 1.0 (market-average risk).

**Market Risk Premium:** The additional return investors demand for accepting stock market risk instead of holding risk-free bonds. This is a long-run historical average, not something that changes day to day. The script hardcodes **5%**, which is the widely-used academic consensus for US equities over the past century.

So if the risk-free rate is 4.5%, beta is 1.2, and the market risk premium is 5%, the cost of equity is:

```
4.5% + 1.2 × 5% = 4.5% + 6% = 10.5%
```

### Step 7: Net Cash Adjustment

After computing the total enterprise value (PV of FCFs + PV of terminal value), the script converts it to equity value by adding net cash:

```
Equity Value = PV of FCFs + PV of Terminal Value + (Cash − Total Debt)
```

This adjustment recognises that cash on the balance sheet has direct value to shareholders, while debt is a prior claim that reduces what equity holders get.

### Step 8: Value Per Share

```
Fair Value Per Share = Equity Value / Shares Outstanding
```

**Shares outstanding** is the total number of shares that have been issued and are currently held by all investors. Dividing the total equity value by the share count converts the aggregate number into a per-share price comparable to the market quote.

### When DCF shows N/A

The result is suppressed (shown as N/A) when:
- The cash flow statement cannot be fetched
- Shares outstanding is unavailable
- The computed equity value is negative (can happen when debt exceeds the discounted sum of future cash flows, e.g., heavily leveraged companies with declining FCF)

---

## 6. Method 2 — Comparable Company Analysis (Comps)

### The core idea

Rather than projecting future cash flows, this method asks: **what would the market pay for this company if it were priced like a typical company in its sector?**

It works by taking the company's own financial metrics (earnings, revenue, etc.) and applying the *median valuation multiple* that the market assigns to companies in the same industry. The result is what the stock would be worth if it traded at a peer-average price.

This is the approach investment bankers use constantly, because it reflects real market prices rather than theoretical models.

### Multiples used

#### P/E — Price-to-Earnings Ratio

The P/E ratio is the most widely quoted valuation multiple. It tells you how many dollars the market is willing to pay for every $1 of annual earnings.

```
P/E = Stock Price / Earnings Per Share (EPS)
```

Implied price via sector median P/E:
```
Implied Price = EPS × Sector Median P/E
```

**EPS (Earnings Per Share):** The company's total net profit divided by the number of shares outstanding. The script uses trailing (last 12 months) EPS, not forward-looking estimates.

A high P/E often signals that investors expect strong future growth (they are paying a premium today for earnings they expect to be much larger tomorrow). A low P/E can mean the company is cheap, or that the market expects earnings to shrink.

#### EV/EBITDA — Enterprise Value to EBITDA

This multiple is often preferred over P/E for comparisons across companies with different capital structures (different amounts of debt), because it looks at the whole business, not just the equity portion.

**Enterprise Value (EV):** The total cost to buy the whole business — equity plus debt, minus cash. Cash is subtracted because an acquirer would immediately get it back.

```
EV = Market Cap + Total Debt − Cash
```

**EBITDA:** Earnings Before Interest, Taxes, Depreciation, and Amortisation. It is a rough proxy for operating cash generation before accounting and financing decisions:
- Subtracting **interest** removes the effect of how the company is financed
- Subtracting **taxes** removes country/structure effects
- Subtracting **depreciation and amortisation** removes non-cash charges related to how the company accounts for its assets

```
EV/EBITDA = Enterprise Value / EBITDA
```

To derive an implied price:
```
Implied EV = EBITDA × Sector Median EV/EBITDA
Implied Equity Value = Implied EV − Company's Actual Debt + Company's Actual Cash
Implied Price Per Share = Implied Equity Value / Shares Outstanding
```

#### P/S — Price-to-Sales Ratio

The P/S ratio compares the company's market cap to its annual revenue. It is useful for companies that are not yet profitable (no EPS or EBITDA to measure), or for comparing companies with widely different margin profiles.

```
P/S = Market Cap / Annual Revenue
```

Implied price:
```
Implied Price = (Revenue × Sector Median P/S) / Shares Outstanding
```

P/S is a weaker standalone measure of value than P/E or EV/EBITDA because two companies with the same revenue can have very different profit margins — a company keeping 30 cents of every revenue dollar is worth far more than one keeping 3 cents.

#### P/B — Price-to-Book Ratio

The P/B ratio compares the market price to the accounting value of the company's equity (what shareholders would receive if all assets were liquidated at book value and all liabilities paid off).

```
P/B = Stock Price / Book Value Per Share
```

Implied price:
```
Implied Price = Book Value Per Share × Sector Median P/B
```

P/B is most meaningful for financial companies (banks, insurance) where assets and liabilities are financial instruments carried at or near market value. For tech or service companies whose main asset is their people and brand (which do not appear on the balance sheet), P/B can be very misleading.

### Sector median multiples

The multiples used are hardcoded per sector based on long-run historical medians. They represent the typical valuation the market assigns to an average company in that sector:

| Sector | P/E | EV/EBITDA | P/S | P/B |
|---|---|---|---|---|
| Technology | 28× | 18× | 5.5× | 5.0× |
| Healthcare | 22× | 15× | 3.5× | 3.5× |
| Financial Services | 14× | 12× | 2.5× | 1.5× |
| Consumer Cyclical | 18× | 11× | 1.2× | 3.0× |
| Consumer Defensive | 20× | 13× | 1.5× | 3.5× |
| Industrials | 20× | 13× | 1.5× | 3.0× |
| Energy | 12× | 8× | 1.0× | 1.5× |
| Utilities | 18× | 11× | 2.0× | 1.8× |
| Real Estate | 35× | 20× | 5.0× | 2.0× |
| Basic Materials | 15× | 9× | 1.2× | 2.0× |
| Communication Services | 20× | 12× | 2.5× | 3.0× |
| Default (fallback) | 18× | 12× | 2.0× | 2.5× |

The Comps method's final estimate is the **simple average of whichever multiples could be computed** (some may be skipped if the relevant metric is unavailable or negative).

---

## 7. Method 3 — Asset-Based Valuation

### The core idea

This method ignores future earnings entirely and asks: **what is the company worth if you add up everything it owns and subtract everything it owes?**

It is a floor-value estimate. In practice, most operating businesses trade significantly above their asset value, because what makes them valuable is not their physical stuff but their ability to generate future earnings — which the DCF and Comps methods attempt to capture. Asset-based valuation is most relevant for:
- Holding companies (whose value is largely in owned securities)
- Banks and insurance companies (whose assets are financial instruments)
- Companies being considered for liquidation or acquisition

For growth companies (especially in technology), asset-based valuations will typically look absurdly low relative to the market price, because most of the value is in intangible assets — brand, software, talent, patents — that accounting rules do not put on the balance sheet.

### Book Value

**Book value** is the accounting value of shareholders' equity — what the balance sheet says shareholders are entitled to after all liabilities are paid:

```
Book Equity = Total Assets − Total Liabilities
Book Value Per Share = Book Equity / Shares Outstanding
```

- **Total Assets** = everything the company owns or is owed: cash, inventory, receivables, property, equipment, investments, goodwill, and intangibles.
- **Total Liabilities** = everything the company owes: accounts payable, loans, bonds, deferred revenue, lease obligations, and other obligations.

Book value is a historical cost measure. Assets are recorded at what was paid for them, minus depreciation, not at what they could be sold for today. This can make book value either much higher or much lower than economic reality.

### Tangible Book Value

**Tangible book value** strips out assets that cannot be physically touched or independently sold:

```
Tangible Book Value = Book Equity − Goodwill − Intangible Assets
```

**Goodwill** is created when a company acquires another business for more than the fair value of its net identifiable assets. The excess is recorded on the balance sheet as goodwill. It represents things like brand recognition, customer relationships, and synergies — but if the acquisition sours, goodwill can be written down suddenly, destroying apparent value.

**Intangible Assets** include patents, trademarks, licences, customer lists, and other non-physical assets that have been assigned a monetary value. Like goodwill, these can be hard to realise in a distressed situation.

By excluding both, tangible book value gives a more conservative picture of what shareholders might actually recover in a worst-case liquidation scenario.

### The Estimate

The script averages book value per share and tangible book value per share:

```
Asset-Based Estimate = (BVPS + Tangible BVPS) / 2
```

This midpoint is used because book value overstates recovery value (assets are recorded at cost, not liquidation price) while tangible book value may be too conservative (some intangibles do have real resale value).

---

## 8. Method 4 — Dividend Discount Model (DDM)

### When it applies

The DDM **only runs for companies that pay dividends**. If the trailing annual dividend rate is zero, the method is skipped and the output notes "Company pays no dividend — DDM not applicable."

Growth-stage companies (many technology and biotech firms) typically reinvest all profits rather than distributing them as dividends, so the DDM cannot be applied.

### The core idea

If a stock pays dividends indefinitely, and you can estimate both the dividend and how fast it will grow, you can compute the present value of the entire stream of future dividends. That sum is what the stock is worth to an investor who holds it forever.

### The Gordon Growth Model

The DDM uses the **Gordon Growth Model** (also called the Constant Growth DDM), which assumes dividends grow at a constant rate forever:

```
Value = D1 / (r − g)
```

Where:
- **D1** is next year's expected dividend
- **r** is the required rate of return (what investors demand)
- **g** is the perpetual dividend growth rate

This elegant formula is the result of summing an infinite geometric series of discounted dividend payments. When r > g (required return exceeds growth rate), the series converges to a finite number.

### D0 and D1

**D0** (the trailing annual dividend) is the total dividends paid per share over the past 12 months, fetched from `trailingAnnualDividendRate` in Yahoo Finance.

**D1** is the projected dividend for the coming year:

```
D1 = D0 × (1 + g)
```

For example, if the trailing annual dividend is $2.00 and the dividend is expected to grow at 5%, then D1 = $2.10.

### Dividend Growth Rate (g)

The script computes the historical dividend growth rate from Yahoo Finance's dividend payment history:

1. The full history of dividend payments is fetched (quarterly for most US companies).
2. Payments are resampled to annual totals.
3. **The current calendar year is excluded** from this calculation — since the year is incomplete at any point mid-year, including it would make the annual total appear to have dropped sharply, producing a false negative growth rate.
4. The most recent six complete years are used.
5. CAGR is computed across those years, capped at 15% on the high end.

If there are fewer than two years of dividend history, the script defaults to 4% growth.

### Required Return (r)

The required return is calculated using **CAPM** (the same formula used in the DCF for cost of equity):

```
r = Risk-Free Rate + Beta × Market Risk Premium
```

This represents the minimum return an investor should demand for holding this stock, given its risk level relative to the broader market.

### Why the DDM can fail: the r ≤ g problem

The Gordon Growth Model breaks down mathematically when the dividend growth rate equals or exceeds the required return:

```
Value = D1 / (r − g)
```

If g ≥ r, the denominator is zero or negative, producing an infinite or negative value — which is economically meaningless. In practice this can happen for companies with very high historical dividend growth rates (which often are not sustainable) combined with a low beta (which makes CAPM assign a low required return). When this occurs, the script notes "DDM undefined" and skips the method.

---

## 9. The Summary and Verdict

### Simple average

Once all methods have run, the script collects the valid results (methods that produced a positive value) and takes their **simple arithmetic mean** — each method is weighted equally.

This is deliberately unsophisticated. You could argue that the DCF deserves more weight because it is the most theoretically grounded, or that Comps deserves more weight because it reflects actual market prices. Rather than imposing an opinion on that debate, the script lets you see all four results individually and form your own view.

### Fair value range

A single point estimate of fair value gives a false impression of precision. The true value of a company is genuinely uncertain, and even small changes in assumptions produce large swings in the result.

The script widens the average into a band of **±15%** around the mean:

```
Fair Value Floor = Average × 0.85
Fair Value Ceiling = Average × 1.15
```

This acknowledges the inherent uncertainty without pretending to know exactly where the true value lies.

### Verdict

The current market price is compared against this band:

| Price position | Verdict |
|---|---|
| Below the floor (price < floor) | **UNDERVALUED** |
| Within the band (floor ≤ price ≤ ceiling) | **FAIRLY VALUED** |
| Above the ceiling (price > ceiling) | **OVERVALUED** |

The percentage shown in the verdict tells you how far outside the range the price sits. For example, "trades 29% above the fair value ceiling" means the market is pricing the stock almost a third higher than the top of the model's estimated range.

These verdicts are outputs of a model, not investment recommendations. A stock can be "overvalued" by every fundamental metric and continue rising for years. The market is also incorporating information the model does not have — growth potential, competitive position, management quality, sentiment — so consistent overvaluation sometimes reflects justified optimism rather than speculative excess.

---

## 10. Warnings and Missing Data

The warnings panel at the bottom of the report collects every data quality issue and modelling caveat encountered. You should read it before drawing conclusions.

### Common warnings and what they mean

**"Historical FCF CAGR is negative (−X%). DCF projects declining cash flows."**
The company's free cash flow has been shrinking over the past few years. The DCF is projecting this trend forward, which produces a conservative (low) estimate. This may be realistic, or it may reflect a temporary trough. Look at why FCF fell — was it a one-time event (large acquisition, one-off write-off) or a structural decline?

**"Most-recent FCF is negative ($−X.XXB) — DCF estimate unreliable."**
The company burned more cash than it generated in its most recent fiscal year. A DCF anchored on negative FCF will produce either a negative or near-zero valuation, which is technically valid but hard to interpret. This often happens to companies in an investment phase (rapid capex, R&D heavy) rather than permanent value destruction.

**"Required return (X%) ≤ dividend growth (X%) — DDM undefined."**
The historical dividend growth rate is too high relative to the CAPM required return. This can indicate unsustainably rapid dividend growth, or a low-beta stock (like a utility) where CAPM assigns a low required return.

**"Company pays no dividend — DDM not applicable."**
Not an error — simply noting that one method was skipped because it requires dividends to exist.

**"Intangibles/goodwill breakdown unavailable; tangible BV = book BV."**
The balance sheet data returned did not include a separate goodwill or intangibles figure, so the tangible book value calculation falls back to the regular book value. The Asset-Based estimate may be overstated as a result.

**"Cash flow statement is empty" / "Balance sheet is empty."**
Yahoo Finance did not return data for that statement. This can happen for very small companies, foreign-listed companies, ETFs, recently listed companies, or when the Yahoo Finance API is temporarily unavailable. Try running the script again if you suspect a temporary outage.

---

## 11. Limitations and How to Interpret Results

### These are estimates, not facts

Every model output is only as good as its inputs and assumptions. The inputs come from Yahoo Finance (which can have errors or lags) and the assumptions are generalised (the sector median multiples, the 5% market risk premium, the 21% tax rate). Treat the results as a calibrated estimate, not a precise truth.

### Different methods suit different companies

| Company type | Most reliable methods | Least reliable |
|---|---|---|
| Profitable, stable, pays dividend | DCF, DDM, Comps | — |
| Profitable, no dividend | DCF, Comps | DDM (N/A) |
| Pre-profit / high growth | Comps (P/S) | DCF, DDM, Asset-Based |
| Financial company (bank, insurer) | Asset-Based, P/B Comps | DCF (operating CF is complex) |
| Capital-heavy (manufacturing, utilities) | DCF, Asset-Based | P/S (margins distort it) |
| Acquisition-heavy (lots of goodwill) | DCF, Comps | Asset-Based (goodwill deflates it) |

### The DCF is extremely sensitive to WACC and growth rate

Small changes in WACC or terminal growth rate produce enormous changes in the output — this is called **model sensitivity**. A stock can appear cheap at a 9% WACC and expensive at a 10% WACC. If the computed WACC seems too low or high for the company (for example, because beta is an outlier), the DCF result may be unreliable.

### Comps multiples are backward-looking market averages

The sector medians are long-run historical figures. They do not adjust for the current interest rate environment (which strongly affects appropriate P/E ratios), for whether the sector is currently in a boom or a bust, or for how the specific company compares to the average peer. An exceptional company within its sector should trade at a premium to the median multiple; a laggard should trade at a discount.

### Asset-based valuation rarely reflects true economic value

For most operating businesses, the balance sheet dramatically understates value (brands, talent, and software don't appear) or overstates it (goodwill and intangibles may be worth far less than stated if the business deteriorates). Use it as a floor, not a target.

### The verdict is a model output, not investment advice

A verdict of UNDERVALUED means the model thinks the stock is cheap relative to its fundamentals based on the inputs it has — it does not mean the stock will go up. Markets can stay irrational longer than you can stay solvent. Always consider:
- Is the market aware of this gap, and if so, why hasn't it closed?
- Are there material risks the model doesn't capture (regulatory, competitive, technology disruption)?
- Is the business in a declining industry where low valuation is warranted?

---

## 12. Hardcoded Assumptions Reference

These values are fixed in the script. If you want to adjust them, find the constants at the top of `valuation.py`:

| Constant | Value | Description |
|---|---|---|
| `MARKET_RISK_PREMIUM` | 5.0% | Expected excess return of equities over risk-free bonds |
| `TERMINAL_GROWTH_RATE` | 2.5% | Perpetual FCF growth rate after year 10 in DCF |
| `COST_OF_DEBT` | 5.0% | Pre-tax cost of debt used in WACC (flat estimate) |
| `CORPORATE_TAX_RATE` | 21.0% | US statutory corporate tax rate for debt tax shield |
| `DCF_YEARS` | 10 | Number of years projected in the DCF |
| `FAIR_VALUE_BAND` | ±15% | Width of the fair value range around the average |
| `rf` fallback | 4.5% | Risk-free rate used if Treasury yield fetch fails |
| `beta` fallback | 1.0 | Beta used if Yahoo Finance does not report one |
| `div_growth` fallback | 4.0% | Dividend growth rate used if history is insufficient |
| `safe_cagr` cap | 25% (FCF), 15% (dividends) | Maximum allowed growth rate in each context |
| `safe_cagr` floor | −20% | Minimum allowed growth rate |
| `wacc` floor | 6% | Minimum WACC to prevent inflated valuations |
