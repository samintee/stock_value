# Business Valuation — An In-Depth Guide

*A companion to the Stock Intrinsic Value Calculator. Where `USER_GUIDE.md` explains how
to operate the tool, this guide explains the ideas underneath it: what each valuation
method actually claims, every sub-component that feeds it, where the numbers come from,
which kinds of companies each method suits, and worked examples you can follow with a
pocket calculator.*

> **This is an educational document, not investment advice.** Every method here produces
> an *estimate* built on assumptions that can be wrong. People spend entire careers on
> this and still disagree with each other — usually by more than 15%.

---

## Table of Contents

1. [What a Company Is Worth](#1-what-a-company-is-worth)
2. [The Language of Valuation — Terminology in Depth](#2-the-language-of-valuation--terminology-in-depth)
   - [2.1 Companies, shares, and prices](#21-companies-shares-and-prices)
   - [2.2 The three financial statements](#22-the-three-financial-statements)
   - [2.3 The time value of money](#23-the-time-value-of-money)
   - [2.4 Risk and required return: beta, CAPM, WACC](#24-risk-and-required-return-beta-capm-wacc)
   - [2.5 Growth rates](#25-growth-rates)
   - [2.6 Multiples — the market's price tags](#26-multiples--the-markets-price-tags)
   - [2.7 Dividends and buybacks](#27-dividends-and-buybacks)
   - [2.8 Quality vocabulary](#28-quality-vocabulary)
3. [Method 1 — Discounted Cash Flow (DCF)](#3-method-1--discounted-cash-flow-dcf)
4. [Method 2 — Comparable Company Analysis (Comps)](#4-method-2--comparable-company-analysis-comps)
5. [Method 3 — Asset-Based Valuation](#5-method-3--asset-based-valuation)
6. [Method 4 — Dividend Discount Model (DDM)](#6-method-4--dividend-discount-model-ddm)
7. [Method 5 — Analyst Consensus](#7-method-5--analyst-consensus)
8. [Which Method for Which Company](#8-which-method-for-which-company)
9. [Worked Cases — Six Companies End to End](#9-worked-cases--six-companies-end-to-end)
10. [Where to Get the Data](#10-where-to-get-the-data)
11. [Honest Limitations and Further Reading](#11-honest-limitations-and-further-reading)

---

## 1. What a Company Is Worth

### Price is what you pay, value is what you get

Every trading day, the stock market puts a price on every listed company. That price is
simply the last figure at which a buyer and a seller agreed to trade one share. It moves
with news, moods, interest rates, index-fund flows, and rumor. It is a fact — but it is
not a *judgment*. Nobody has to justify it.

**Valuation** is the attempt to form the judgment the price skips: what is this business
actually worth to a rational owner who intends to keep it? That figure is called
**intrinsic value** (or **fair value**) — the price the company *should* trade at based
on its fundamentals: the cash it generates, the assets it owns, the dividends it pays,
the profits it earns.

The working hypothesis of value investing, going back to Benjamin Graham in the 1930s,
is that price and value are two different things that are loosely tethered. In the short
run, price wanders far from value in both directions. In the long run, it tends to be
pulled back. If you can estimate value even roughly, you can notice when the market is
offering you a business for much less than it's worth — or charging much more.

### The margin of safety

Because every valuation is an estimate, Graham's second idea matters just as much as the
first: never pay full estimated value. If you calculate a company is worth $50 a share,
buying at $48 gives you almost no protection against your own errors. Buying at $30
gives you a 40% cushion — a **margin of safety**. The margin is not there because you
expect the market to be wrong; it's there because you expect *yourself* to be wrong,
routinely, by meaningful amounts.

This is why the tool reports a fair value *range* rather than one number, and why the
range widens when its methods disagree. A valuation that pretends to precision it
doesn't have is worse than no valuation at all.

### Why five methods instead of one

There is no single correct way to value a business, because there are several
defensible answers to the question "where does a company's worth come from?":

| Method | Its theory of worth, in one sentence |
|---|---|
| **DCF** (Discounted Cash Flow) | A company is worth all the cash it will generate for its owners over its lifetime, converted into today's money. |
| **Comps** (Comparable Company Analysis) | A company is worth what the market pays for similar companies, applied to this company's own numbers. |
| **Asset-Based** | A company is worth what you'd recover by selling everything it owns and settling everything it owes. |
| **DDM** (Dividend Discount Model) | A company is worth all the dividends it will ever pay you, converted into today's money. |
| **Analyst Consensus** | A company is worth what the professionals paid to study it full-time think it's worth. |

Each theory is *right* about certain companies and *absurd* about others. Asset value is
the correct lens for a bank and a nonsense lens for a software firm whose "assets" walk
out of the door every evening. Dividends are the correct lens for a utility and
meaningless for a company that pays none. So the honest approach — and the one this tool
takes — is **triangulation**: compute all five, discard the ones that structurally don't
apply, and read the *disagreement* among the rest as carefully as the average.

A useful mental model: the five methods are five witnesses to the same event. You don't
expect their accounts to match word for word. You get suspicious when one tells a wildly
different story — and you ask *why* before deciding which to believe.

---

## 2. The Language of Valuation — Terminology in Depth

This chapter defines everything the rest of the guide uses, in plain language and with
numbers. It's long on purpose. Skim it once top to bottom, then return whenever a later
chapter uses a term you're fuzzy on. Nothing later assumes more than what's here.

### 2.1 Companies, shares, and prices

**A share is a slice of ownership.** Imagine a pizza shop owned by four friends who each
put in a quarter of the money. Each friend owns one "share" of four **shares
outstanding**. A public company is the same arrangement at scale: Apple has roughly 15
billion shares outstanding, so owning one share means owning about one
fifteen-billionth of Apple — its brand, its cash, its future profits, and its debts.

Everything in valuation eventually gets divided by shares outstanding, because the
question you're answering is not "what is Apple worth?" but "what is *one slice* of
Apple worth?" — that's the number you can compare to the price on your screen.

**Ticker.** The short code a stock trades under: `AAPL` for Apple, `KO` for Coca-Cola.
Pure bookkeeping, no meaning beyond identification.

**Market price.** What one share last traded for. Set continuously by supply and demand
during market hours.

**Market capitalization ("market cap").** Price × shares outstanding — the market's
price tag for *all* the equity at once. Apple at $333 per share × ~15 billion shares ≈
$5 trillion of market cap. When headlines say "Apple is worth $5 trillion," this is the
number they mean — though as this whole guide argues, *priced at* and *worth* are
different claims.

**Dilution.** When a company issues new shares (to pay employees, to buy another
company, to raise cash), every existing share becomes a smaller fraction of the whole.
If the pizza shop's four friends admit a fifth partner by creating a new share, each
original friend's stake falls from 25% to 20% — they were *diluted*. For shareholders of
companies that issue stock heavily, dilution is a real, continuous cost that never
appears as an expense on the income statement.

**Enterprise value (EV)** deserves early mention because people confuse it with market
cap. Market cap prices the *equity* only. Enterprise value prices the *whole business
operation*, the way an acquirer would think about it:

```
EV = market cap + total debt − cash
```

Why add debt and subtract cash? Picture buying a house for $800k that comes with a
$300k mortgage you must assume and $100k in a safe you get to keep. Your true cost isn't
$800k — it's $800k + $300k − $100k = **$1,000k**. Same with companies: buy all the
shares (market cap), inherit the debts, pocket the cash. EV is the denominator-neutral
way to compare companies that finance themselves differently, and it's why the
EV/EBITDA multiple in [§2.6](#26-multiples--the-markets-price-tags) exists.

### 2.2 The three financial statements

Public companies publish three interlocking reports every quarter and year. Between
them they answer three different questions, and every valuation input in this guide is
a line from one of them.

#### The income statement — "how much did we earn?"

The income statement covers a *period* (a quarter, a year) and marches from sales down
to profit. A simplified one, using our running example company (a fictional coffee
chain we'll call **SteadyBrew Coffee Co.** and value repeatedly through this guide):

| Line | Amount | Meaning |
|---|---|---|
| **Revenue** (sales) | $1,000M | Everything customers paid us |
| − Cost of goods sold | $600M | Beans, milk, cups, barista wages |
| = **Gross profit** | $400M | What's left after direct costs |
| − Operating expenses | $260M | Rent, HQ salaries, marketing, R&D, depreciation |
| = **EBIT** (operating profit) | $140M | Profit from actually running the business |
| − Interest expense | $10M | Cost of carrying our debt |
| − Taxes | $40M | The government's slice |
| = **Net income** ("the bottom line") | $90M | Profit belonging to shareholders |

Terms to lock in:

- **Revenue** — the top line. Money in from customers, before any costs. A company can
  have huge revenue and no profit (most airlines, many young tech firms).
- **Gross profit** and **gross margin** — gross profit ÷ revenue. SteadyBrew's is
  400/1,000 = **40%**. Margin is a fingerprint of business quality: software firms run
  70–90% (copying software costs nothing), grocers run 25% (food costs money). A
  *rising* gross margin over years suggests pricing power; a falling one suggests
  competition is squeezing.
- **EBIT** — Earnings Before Interest and Taxes. Operating profit, blind to how the
  company is financed or taxed. Useful for comparing the *businesses* of two companies
  with different debt levels.
- **EBITDA** — EBIT with Depreciation and Amortization added back. Depreciation is an
  accounting charge spreading the cost of old equipment purchases over years; it's an
  expense but not a cash payment *this* year. EBITDA is a rough proxy for the cash a
  business's operations throw off, popular in the EV/EBITDA multiple. Its critics
  (Warren Buffett, loudly) note that depreciation is a real cost — machines really do
  wear out and really must be replaced — so EBITDA flatters capital-hungry businesses.
  SteadyBrew: EBIT $140M + D&A $20M = **EBITDA $160M**.
- **Net income** — the bottom line. Revenue minus *everything*. The profit that belongs
  to shareholders, whether paid out or reinvested.
- **EPS (earnings per share)** — net income ÷ shares outstanding. SteadyBrew: $90M ÷
  100M shares = **$0.90**. This is the "E" in the P/E ratio. **Trailing EPS** sums the
  last four reported quarters (facts). **Forward EPS** is the analyst consensus for the
  *next* year (a forecast). Both are useful; never confuse which one you're holding.

One subtlety that matters enormously: the income statement runs on **accrual
accounting**. Revenue is recorded when *earned*, not when cash arrives. If SteadyBrew
sells a corporate office $12,000 of coffee vouchers in December payable in February, the
December income statement shows $12,000 of revenue even though the bank account hasn't
moved. Accrual accounting is genuinely more informative about performance — but it means
**profit is an opinion; cash is a fact**. That's why the cash flow statement below
exists, and why the DCF method values cash rather than profit.

#### The balance sheet — "what do we own and owe, right now?"

The balance sheet is a *snapshot* at one instant (the last day of the quarter). It lists
what the company owns (**assets**), what it owes (**liabilities**), and the difference,
which belongs to shareholders (**equity**). The three always balance:

```
Assets = Liabilities + Equity        (rearranged: Equity = Assets − Liabilities)
```

SteadyBrew's, simplified:

| Assets | | Liabilities & Equity | |
|---|---|---|---|
| Cash & equivalents | $50M | Accounts payable | $80M |
| Receivables & inventory | $100M | Other current liabilities | $70M |
| Property & equipment (stores, roasters) | $600M | Long-term debt | $200M |
| Goodwill & intangibles | $150M | **Total liabilities** | **$350M** |
| **Total assets** | **$900M** | **Shareholders' equity** | **$550M** |

Wait — equity of $550M? Assets $900M − liabilities $350M = $550M. (Later chapters round
SteadyBrew's book equity to $500M for cleaner division; treat this table as
illustrative.) Terms:

- **Current** assets/liabilities — items that convert to cash (or come due) within a
  year. The **current ratio** (current assets ÷ current liabilities) gauges whether
  near-term bills are covered; below 1.0 means the company must borrow, sell something,
  or generate cash quickly to pay what's due this year.
- **Total debt** — the interest-bearing borrowings (bank loans, bonds). Note this is
  narrower than total liabilities: money owed to suppliers is a liability but not
  "debt" in the valuation sense.
- **Net cash** — cash minus total debt. SteadyBrew: $50M − $200M = **−$150M** (it's a
  net *borrower*). The DCF adds this at the end: a company holding a pile of cash is
  worth that pile *in addition to* its business, and a company under a pile of debt is
  worth that much less.
- **Book value / shareholders' equity** — assets minus liabilities; the accounting net
  worth. **Book value per share (BVPS)** divides by share count.
- **Goodwill and intangibles** — the strangest line for newcomers. When SteadyBrew
  bought a rival chain for $200M whose identifiable assets were worth $50M, accounting
  rules require the extra $150M paid to appear on the balance sheet as "goodwill" — a
  placeholder for brand, customer relationships, and optimism. Goodwill is an asset
  *that cannot be sold*. If the acquisition sours, it gets "written down" to reflect
  reality. **Tangible book value** is book value with goodwill and intangibles stripped
  out — the conservative, things-you-could-actually-auction net worth. SteadyBrew:
  equity $500M − intangibles $150M = tangible equity **$350M**, or **$3.50 per share**
  against $5.00 of plain BVPS.

The critical limitation of the balance sheet: assets are mostly recorded at **historical
cost**, not current worth. Land bought in 1985 sits at its 1985 price. And the most
valuable assets of a modern company — brand, software, engineering culture, network
effects — appear *nowhere*, because accounting only recognizes what was purchased, not
what was built. This is why asset-based valuation ([§5](#5-method-3--asset-based-valuation))
is a floor for most companies, not an estimate.

#### The cash flow statement — "where did the money actually go?"

The cash flow statement reconciles profit-the-opinion with cash-the-fact. It has three
sections:

1. **Operating cash flow (OCF)** — cash generated by the day-to-day business. It starts
   from net income and undoes the accounting: adds back non-cash charges (depreciation,
   stock-based compensation), subtracts profit that hasn't been collected yet (those
   February voucher payments), and so on. SteadyBrew: **$150M** — comfortably above its
   $90M net income, mostly because $20M of depreciation and some timing effects reverse.
2. **Investing cash flow** — cash spent on (or received from) long-lived assets. The
   dominant line is **capital expenditure (capex)**: money spent on equipment, stores,
   servers, factories. SteadyBrew spends **$50M** a year opening and refitting shops.
3. **Financing cash flow** — cash exchanged with the company's financiers: borrowing
   and repaying debt, issuing shares, paying dividends, buying back stock.

From the first two comes the single most important number in this guide:

```
Free Cash Flow (FCF) = Operating Cash Flow − Capital Expenditure
```

SteadyBrew: $150M − $50M = **$100M of FCF**. This is the cash left over each year after
running the business *and* maintaining/expanding its physical footprint — the cash that
could be handed to owners without harming the machine that generates it. The DCF method
([§3](#3-method-1--discounted-cash-flow-dcf)) is nothing more than a careful answer to:
"what is this stream of $100M-and-growing worth today?"

Two cautions about FCF as usually computed:

- **Stock-based compensation (SBC).** Companies that pay employees in shares add SBC
  back to operating cash flow (no cash left the building), so it *inflates* FCF. But
  shareholders pay for it through dilution — it is absolutely a real cost. For large
  tech companies SBC can be 5–10% of revenue; an FCF figure that ignores it overstates
  owner earnings. (The data source this tool uses does not deduct SBC — treat tech FCF
  as optimistic. See [§3](#3-method-1--discounted-cash-flow-dcf).)
- **Lumpy capex.** A company that just finished a huge factory shows depressed FCF; one
  that's quietly underinvesting shows flattered FCF. Look at several years, not one.

**Accruals** — the gap between net income and operating cash flow — is itself a quality
signal. When profit persistently exceeds cash flow, earnings are being manufactured by
accounting choices faster than customers are actually paying. That's Piotroski signal
F4 in [§2.8](#28-quality-vocabulary).

### 2.3 The time value of money

Everything in DCF and DDM rests on one idea, so it deserves slow treatment: **a dollar
in the future is worth less than a dollar today**, for two stacked reasons:

1. **Opportunity.** A dollar today can be invested. At 8% a year it becomes $1.08 next
   year — so "$1.08 next year" and "$1 today" are the *same offer*.
2. **Risk.** A promised future dollar might not arrive. The shakier the promise, the
   less you should pay for it now.

**Discounting** is the arithmetic that converts future money into its equivalent today
— compounding run backwards:

```
Present value = future amount ÷ (1 + r)ⁿ
```

where `r` is the annual **discount rate** and `n` the number of years. At r = 8%, $100
arriving in:

| Years from now | 1 | 3 | 5 | 10 | 20 | 30 |
|---|---|---|---|---|---|---|
| **Worth today** | $92.59 | $79.38 | $68.06 | $46.32 | $21.45 | $9.94 |

Read that last column again: at an 8% discount rate, $100 three decades out is worth
under $10 today. Two lessons fall straight out of the table. First, distant
cash flows matter far less than near ones — which is a mercy, because distant cash flows
are also the hardest to forecast. Second, the discount rate is the *volume knob* of
every DCF: raise r and future money shrivels, lower r and it balloons. Small, honest
disagreements about the right discount rate produce huge, unavoidable disagreements
about value. There is no fixing that; there is only being aware of it (which is what
sensitivity tables are for).

What *is* the right discount rate? Conceptually, it is the **required return**: the
annual return you could earn on the next-best investment of similar risk. If similar
businesses offer 9%/year, then valuing SteadyBrew's cash flows at anything less than a
9% discount rate would mean accepting substandard pay for the risk. Section
[2.4](#24-risk-and-required-return-beta-capm-wacc) builds that number from parts.

One more tool from the same box: a **perpetuity**. What's an income stream of $1 every
year *forever* worth, discounted at 10%? Not infinity — each successive dollar is worth
less, and the sum converges neatly:

```
Value of level perpetuity = payment ÷ r            $1 ÷ 0.10 = $10
Value of growing perpetuity = next payment ÷ (r − g)
```

The growing version — the **Gordon Growth Model** — prices a payment growing at rate
`g` forever. $1 next year growing 3%/year, discounted at 10%: 1 ÷ (0.10 − 0.03) =
**$14.29**. This little formula is the engine inside both the DCF's terminal value and
the entire DDM, and its denominator `(r − g)` is the most dangerous piece of arithmetic
in this guide: as g creeps toward r, the value rockets toward infinity, and the formula
breaks entirely at g ≥ r. Any valuation whose bottom line hinges on a small (r − g) gap
is a valuation balanced on a pin. You will see this live in
[§6](#6-method-4--dividend-discount-model-ddm).

### 2.4 Risk and required return: beta, CAPM, WACC

The discount rate isn't pulled from the air; it's assembled from observable parts.

**The risk-free rate (rf).** The return available with essentially zero risk — in
practice, the yield on **10-year US Treasury bonds**, because the US government can
always print the dollars it owes. If Treasuries pay 4.5%, that's the floor: nobody
accepts 4.5% from a risky coffee chain when the government pays the same. Every other
required return is built *on top of* this floor, which is why rising interest rates
mechanically deflate stock valuations: the floor everyone stands on rises, so every
discount rate rises, so every future cash flow is worth less today. (The tool fetches
this live — FRED series `DGS10`, or Yahoo's `^TNX` ticker.)

**The equity risk premium (ERP).** The *extra* annual return investors demand for
holding stocks — which can halve — instead of Treasuries, which cannot. Historically
realized US premiums have run 4–6%; forward-looking estimates (notably Aswath
Damodaran's monthly implied ERP, derived from current prices and expected cash flows)
sat at **4.23%** in January 2026. This tool uses a hardcoded 5%. No one knows the true
figure; everyone agrees it exists.

**Beta (β).** Not all stocks carry equal risk, and beta is the standard (if imperfect)
measuring stick: how much a stock swings *relative to the whole market*, measured
statistically from a few years of price history.

| β | Behavior | Typical residents |
|---|---|---|
| 0.4–0.7 | Sleepy: drops ~half the market's fall | Utilities, big food & beverage |
| ≈ 1.0 | Moves with the market | Diversified large caps |
| 1.3–2.0 | Amplified: rises and falls harder | Semiconductors, unprofitable growth, luxury |

Beta's honest weaknesses: it's measured from the past (a company that just loaded up on
debt is riskier than its trailing beta knows), it treats upside and downside swings the
same, and it says nothing about the risk of permanent business decline — only about
wiggle. Treat it as a rough dial, not a truth. Where a beta is missing, this tool
assumes 1.0.

**CAPM — the Capital Asset Pricing Model** bolts these together into the **cost of
equity (ke)**: the annual return shareholders require for holding *this* stock.

```
cost of equity = rf + β × ERP
```

With rf = 4.5% and ERP = 5%:

| β | 0.5 | 0.9 (SteadyBrew) | 1.0 | 1.5 | 2.0 |
|---|---|---|---|---|---|
| **ke** | 7.0% | **9.0%** | 9.5% | 12.0% | 14.5% |

SteadyBrew, a steady defensive business with β = 0.9, must promise its shareholders
about **9% a year** to be worth holding. That 9% is the discount rate for cash flows
that belong purely to shareholders — which is exactly what the DDM discounts.

**The cost of debt (kd)** is what the company pays its *lenders* — approximately its
interest expense divided by its debt, or the yield on its bonds. Two facts make debt
cheap: lenders take less risk than shareholders (they're paid first), and interest is
**tax-deductible**. A company paying 5% interest at a 21% tax rate really pays only
5% × (1 − 0.21) = **3.95%** — the "tax shield."

**WACC — the Weighted Average Cost of Capital** — blends the two costs in proportion to
how the company is financed, giving the required return on the *whole enterprise*:

```
WACC = (E ÷ (E+D)) × ke  +  (D ÷ (E+D)) × kd × (1 − tax rate)
```

SteadyBrew: equity (market cap) $1,800M, debt $200M → 90% equity, 10% debt.

```
WACC = 0.90 × 9.0%  +  0.10 × 5.0% × 0.79
     = 8.10%        +  0.395%
     = 8.495%   ≈ 8.5%
```

WACC is the correct discount rate for cash flows available to *all* capital providers —
which is what the DCF's free cash flows are. The intuition for why WACC < ke: some of
the company is funded with cheap, tax-subsidized debt, so the blended hurdle is lower
than the pure-equity hurdle. (This tool floors WACC at 6% to prevent absurdly low
discount rates from inflating valuations.)

### 2.5 Growth rates

**CAGR — Compound Annual Growth Rate** — is the honest way to summarize multi-year
growth: the single steady rate that would carry the start value to the end value.

```
CAGR = (end ÷ start)^(1 ÷ years) − 1
```

FCF going $100M → $150M over 4 years: (1.5)^0.25 − 1 = **10.7% per year**. Why not just
average the yearly growth rates? Because arithmetic averages of growth rates lie.
A company that doubles (+100%) then halves (−50%) is exactly back where it started —
0% real growth — but the "average" of +100% and −50% is +25%. CAGR correctly reports 0%.

Even CAGR misleads when the endpoints are unrepresentative — measure from a crisis
trough to a boom peak and you'll extrapolate a miracle. Hence this tool's **damping**:
computed growth rates are clipped into [−20%, +25%] for cash flows and [−20%, +15%] for
dividends. Not because higher growth never happens, but because *assuming* it continues
for a decade is how valuations go to the moon.

**Terminal growth** is the rate a company grows *forever* after your forecast window.
Forever is a long time: any company forever outgrowing the economy would eventually
*become* the economy. So terminal growth must not exceed long-run nominal GDP growth —
roughly inflation (~2%) plus real growth (~2%). This tool uses **2.5%**. It looks like a
boring footnote; it is actually one of the two or three most consequential numbers in
any DCF, as [§3](#3-method-1--discounted-cash-flow-dcf) shows.

### 2.6 Multiples — the market's price tags

When you can't (or won't) forecast a company's future, you can still ask what the
market charges for *comparable* companies. Real estate agents do exactly this: "houses
on this street go for about $400 per square foot; yours is 2,000 sq ft; call it
$800,000." No forecast of the house's future — just a standardized price tag applied to
this house's own measurements.

A **multiple** is such a price tag: price (or EV) divided by some fundamental. The five
this tool uses:

**P/E — price ÷ earnings per share.** "How many dollars for one dollar of annual
profit?" At $18 with EPS of $0.90, SteadyBrew trades at **20× earnings**. Flip it over
and P/E becomes an **earnings yield**: 1/20 = 5% of your purchase price earned back per
year, before growth. High P/E means the market expects earnings to grow (or the stock
is expensive); low P/E means low expectations (or a bargain — telling those apart is
the entire game). **Forward P/E** uses next year's forecast EPS instead of the trailing
year's facts. P/E's failure modes: meaningless when E ≤ 0, and distorted when E is at a
cyclical extreme ([§9.6](#96-cyclical-peakco-drilling)).

**EV/EBITDA — enterprise value ÷ EBITDA.** The professional acquirer's multiple.
Because EV includes debt and EBITDA is measured before interest, this ratio compares
businesses *as if debt-free* — two identical hotels, one mortgaged and one not, show
the same EV/EBITDA but very different P/Es. Weakness: EBITDA ignores the real cost of
maintaining machines, so it flatters capital-hungry firms.

**P/S — price ÷ sales.** The multiple of last resort, and the only one that works on
unprofitable companies: revenue is almost never negative and hard to fake. Its blind
spot is margins — $1 of software revenue (80% gross margin) simply is not worth the
same as $1 of grocery revenue (25%) — so P/S comparisons only mean anything within one
industry.

**P/B — price ÷ book value per share.** How much the market pays per dollar of
accounting net worth. Below 1.0 means "priced below its ledger" — either a bargain or a
market judgment that the assets earn returns too poor to justify their carrying value.
P/B is the natural multiple for **banks and insurers**, whose assets (loans, bonds) are
financial, marked near current value, and genuinely central to earnings power. For
asset-light companies P/B is close to meaningless — Apple trades at ~65× book, which
tells you only that Apple's worth isn't on its balance sheet.

**Sector medians.** Multiples only mean anything against a peer group: 20× earnings is
cheap for a software firm and expensive for an oil producer, because their growth,
margins, and capital needs differ structurally. This tool ships a hardcoded table of
typical medians per sector (e.g. Technology P/E 28×, Energy 12× — see `USER_GUIDE.md`
§9) — a workable simplification you should replace with live peer data
([§10](#10-where-to-get-the-data)) when precision matters.

### 2.7 Dividends and buybacks

A **dividend** is a cash payment from the company to shareholders, usually quarterly,
declared per share. SteadyBrew pays $0.18 per quarter — **$0.72 per year**. At an $18
price that's a **dividend yield** of 0.72/18 = **4%**: the cash-in-hand return you earn
before any price movement.

The **payout ratio** — dividends ÷ net income — measures sustainability. SteadyBrew
pays out $72M of its $90M profit (80%): sustainable for a slow-growing, stable chain,
alarming for anyone whose profits swing. A payout ratio above 100% means dividends are
being funded by borrowing or reserves; a cut usually follows, and markets punish
dividend cuts brutally.

**Dividend growth** is the engine of the DDM. Mature dividend payers try hard to raise
the payment steadily (Coca-Cola has raised annually for over 60 years) precisely
*because* investors price the stock off that trajectory.

**Buybacks** are the dividend's sibling: the company buys its own shares and cancels
them, shrinking the share count so each remaining share owns more of everything. Cash
reaches shareholders either way, but buybacks never appear in a dividend model — a
structural blind spot of the DDM ([§6](#6-method-4--dividend-discount-model-ddm)) in an
era when large US companies return more cash via buybacks than dividends.

### 2.8 Quality vocabulary

Valuation asks "what is it worth?" Quality metrics ask "is this a good business at
all?" — which determines how much optimism the valuation deserves.

**ROIC — Return on Invested Capital** — the master metric of business quality: how much
after-tax operating profit the company squeezes from each dollar tied up in it.

```
NOPAT = EBIT × (1 − tax rate)              ← operating profit as if debt-free, after tax
Invested capital ≈ total assets − current liabilities
ROIC = NOPAT ÷ invested capital
```

SteadyBrew: NOPAT = $140M × 0.79 = $110.6M on invested capital of $900M − $150M =
$750M → **ROIC ≈ 14.7%**. Compare that to its 8.5% WACC: SteadyBrew earns **+6.2
points more** on capital than the capital costs. That spread is the definition of value
creation — every dollar reinvested at 14.7% while costing 8.5% makes owners richer.
A company with ROIC *below* WACC destroys value by growing: expansion just feeds more
capital into a machine that pays out less than the capital costs. For such companies,
aggressive growth assumptions in a DCF are not optimism, they're a red flag inverted.

The rest of the quality toolkit, briefly:

- **ROA** (net income ÷ total assets): profitability per dollar of assets; cruder than
  ROIC but computable almost always.
- **Asset turnover** (revenue ÷ total assets): how hard the assets work. Supermarkets:
  high turnover, thin margins. Luxury: the reverse. Improving turnover = improving
  efficiency.
- **Accruals**: net income minus operating cash flow, scaled by assets. Persistently
  positive → paper profits outrunning cash — a classic early-warning sign.
- **Leverage**: debt relative to assets. Debt amplifies everything: returns on the way
  up, distress on the way down.
- **The Piotroski F-Score**: a 9-point checklist (profitability, cash generation,
  improving margins/efficiency, falling leverage, no dilution) scoring one point per
  pass. 7+ historically marks financially strengthening firms; ≤4 marks deteriorating
  ones. It predicts nothing about *cheapness* — it grades the *company*, which tells
  you how much to trust a cheap-looking price. (This tool reports it scored only
  against the signals it could actually compute, e.g. `6/6` with three noted as
  unavailable, rather than a misleading `6/9`.)
- **Institutional ownership** (funds, pensions): very low can mean undiscovered or
  untouchable; very high means the discovery is complete and the shareholder register
  is crowded. **Insider ownership** (executives, directors): skin in the game;
  moderate levels align incentives.

---

## 3. Method 1 — Discounted Cash Flow (DCF)

### The idea

> **A business is worth the sum of all the cash it will ever hand its owners, with each
> future payment shrunk to its value today.**

This is the most theoretically complete definition of value — everything else in this
guide is a shortcut around it. It's also the most fragile method in practice, because it
demands the one thing nobody has: a reliable forecast. A DCF doesn't remove uncertainty;
it *organizes* it into named assumptions you can argue about one at a time. That is its
real virtue. When someone says "this stock is worth $50," a DCF forces the follow-up:
worth $50 *given what growth, what discount rate, what endgame?*

The machine has six sub-components. Each gets its own section below: base free cash
flow, the growth path, the discount rate (WACC), the projection-and-discounting step,
the terminal value, and the net-cash/per-share finish.

### 3.1 Sub-component: base free cash flow

Everything starts from the most recent annual **FCF = operating cash flow − capex**
([§2.2](#22-the-three-financial-statements)). This number is the seed that the entire
projection grows from, so an unrepresentative seed poisons all ten projected years.
Before trusting it, ask:

- **Is it typical?** Check 4–5 years of history. One-off items — a lawsuit settlement,
  a tax refund, a factory build-out, an inventory glut — can swing a single year's FCF
  by half. If the latest year is an outlier, use a normalized figure (an average of
  recent years, or your own adjusted estimate) instead.
- **Is stock-based compensation material?** SBC is added back to operating cash flow,
  inflating FCF while quietly diluting you. For SBC-heavy companies, subtract it
  yourself (it's disclosed on the cash flow statement) for an honest owner's-cash view.
- **Is it negative?** A DCF seeded with negative FCF projects ever-larger cash *burn* —
  the output is meaningless. Unprofitable companies need different tools
  ([§9.5](#95-pre-profit-cloudpipe-saas)).

**Where to get it:** the cash flow statement in the company's 10-K (SEC EDGAR,
[§10](#10-where-to-get-the-data)) — lines "Net cash provided by operating activities"
and "Payments for property, plant and equipment." Via `yfinance`, the tool reads the
pre-computed `Free Cash Flow` row (note: SBC not deducted). Data-quality note: Yahoo's
statement data occasionally has gaps or restatements; EDGAR is the as-filed truth.

*SteadyBrew: OCF $150M − capex $50M = **$100M base FCF**, stable across recent years.*

### 3.2 Sub-component: the growth path

Next, how fast does FCF grow during the explicit forecast (default: 10 years)?

**Measuring the starting rate.** The default evidence is the company's own history:
the CAGR of the last several years of FCF ([§2.5](#25-growth-rates)), damped into
[−20%, +25%]. History is a flawed witness — it can't see saturation ahead, new
competition, or the simple arithmetic that big numbers grow slower — but it's the least
speculative starting point available. Cross-check it against revenue growth (FCF can't
outgrow revenue forever), analyst forecasts, and the size of the market.

**The fade.** A company does not grow 10% a year for a decade and then drop to 2.5%
forever on the morning of year 11. Real growth decays as companies scale. So the rate
*fades linearly* across the forecast, from the starting rate in year 1 down to the
terminal rate in the final year:

```
Year:    1      2      3      4      5      6      7      8      9      10
Growth: 10.0%  9.2%   8.3%   7.5%   6.7%   5.8%   5.0%   4.2%   3.3%   2.5%
```

The fade matters more than it looks. Because the terminal value is computed off the
*final* year's cash flow, a flat-growth projection hands the perpetuity an artificially
inflated seed. For SteadyBrew the difference is **$28.92 with flat 10% growth vs $21.86
with the fade — a 24% overvaluation** from that one modeling choice. (Earlier versions
of this tool used flat growth; the fade is both more realistic and more conservative.)

**Where to get it:** computed from the cash-flow history above; or your own thesis via
the tool's `--growth` override. When history is too thin to measure, the tool assumes
5% and *labels it* `[assumed]` — never mistake that placeholder for a finding.

### 3.3 Sub-component: the discount rate (WACC)

Free cash flow belongs to *all* capital providers, so it's discounted at the blended
required return of all of them: the **WACC** of
[§2.4](#24-risk-and-required-return-beta-capm-wacc). SteadyBrew's, assembled from
parts: cost of equity 9.0% (CAPM: 4.5% + 0.9 × 5%), after-tax cost of debt 3.95%,
weights 90/10 → **WACC ≈ 8.5%**.

Feel the sensitivity before trusting any output. Take SteadyBrew's terminal-year cash
flow of $187.5M (see below) as a growing perpetuity at g = 2.5%:

| WACC | 7.5% | 8.5% | 9.5% |
|---|---|---|---|
| r − g | 5.0% | 6.0% | 7.0% |
| Terminal value | $3,749M | $3,124M | $2,678M |

**One percentage point of WACC moves the terminal value by 15–20%.** Nobody can
estimate WACC to within a point — the ERP alone is disputed by more than that. This is
why single-number DCF outputs deserve suspicion and why the tool prints a 5×5
growth-vs-WACC sensitivity grid: the *shape* of that grid (cheap everywhere? cheap only
in the optimistic corner?) is more informative than any cell in it.

**Where to get the ingredients:** rf — FRED `DGS10` (the tool fetches it live); β —
Yahoo Finance, or Damodaran's industry-average betas as a sanity check; ERP —
Damodaran's implied estimate, updated monthly; cost of debt — interest expense ÷ total
debt from the 10-K, or rf plus a spread off FRED's `BAA10Y`; weights — market cap and
total debt.

### 3.4 Sub-component: projecting and discounting

Now the mechanical heart: grow the base FCF along the fade path, discount each year at
WACC. SteadyBrew, base $100M, fade 10% → 2.5%, WACC 8.5% (rounded for display; the
tool carries 8.495%):

| Year | Growth | FCF ($M) | ÷ (1.085)ⁿ | PV ($M) |
|---|---|---|---|---|
| 1 | 10.0% | 110.0 | 0.922 | 101.4 |
| 2 | 9.2% | 120.1 | 0.849 | 102.0 |
| 3 | 8.3% | 130.1 | 0.783 | 101.8 |
| 4 | 7.5% | 139.8 | 0.722 | 100.9 |
| 5 | 6.7% | 149.2 | 0.665 | 99.2 |
| 6 | 5.8% | 157.9 | 0.613 | 96.8 |
| 7 | 5.0% | 165.8 | 0.565 | 93.6 |
| 8 | 4.2% | 172.7 | 0.521 | 89.9 |
| 9 | 3.3% | 178.4 | 0.480 | 85.6 |
| 10 | 2.5% | 182.9 | 0.442 | 80.9 |
| | | | **Σ PV of forecast FCFs** | **≈ $952M** |

Notice the flattening: cash flows keep growing, but discounting eats the growth — year
10's $182.9M is worth less today than year 1's $110M. The forecast window, for all its
apparent detail, contributes less than half the final answer. Which brings us to:

### 3.5 Sub-component: the terminal value

The company presumably doesn't evaporate in year 10, so everything *beyond* the horizon
is rolled into one number with the Gordon growing-perpetuity formula
([§2.3](#23-the-time-value-of-money)):

```
Terminal value at year 10 = FCF₁₀ × (1 + g) ÷ (WACC − g)
                          = 182.9 × 1.025 ÷ (0.085 − 0.025)
                          = 187.5 ÷ 0.060  =  $3,124M

PV of terminal value      = 3,124 × 0.442  =  $1,384M
```

Add it up: enterprise present value = $952M + $1,384M = **$2,336M**, of which the
terminal value is **59%**.

Sit with that: in a *ten-year* projection of a *modest-growth* company, well over half
the answer comes from the hand-waved "and then forever" term — a perpetuity governed by
two disputable numbers, g and WACC. This ratio (the tool reports it, and warns above
75%) is the single best gauge of how speculative a given DCF is. When the terminal
share is high, you are not valuing a forecast; you are valuing an assumption.

### 3.6 Sub-component: net cash and the per-share finish

The enterprise PV values the *operating business*. The company also holds cash (add it)
and owes debt (subtract it):

```
Equity value = 2,336 − 150 (net debt) = $2,186M
Fair value per share = 2,186 ÷ 100M shares ≈ $21.86
```

*(The tool, carrying full precision at WACC 8.495%, prints exactly **$21.86**. Against
an $18.00 price: the DCF sees SteadyBrew ~21% undervalued.)*

### 3.7 Where DCF works, and where it lies

**Trust it most for:** businesses with positive, stable, forecastable cash flows and
several years of history — consumer staples, mature industrials, utilities,
infrastructure, established software. The archetype: a company whose next five years
you could sketch without embarrassment.

**Distrust or skip it for:**

- **Pre-profit growth companies** — negative FCF in, garbage out.
- **Cyclicals** (energy, mining, semis, shipping) — the "base" FCF is wherever the
  cycle happens to be; the measured "growth" is mostly cycle position, not trend.
- **Banks and insurers** — their operating cash flow mixes financing with operations
  (deposits *are* the raw material), so "FCF" isn't well-defined; use book-value lenses
  instead ([§9.4](#94-the-bank-harborstone-financial)).
- **Turnarounds and one-off-heavy years** — the seed is unrepresentative.

**The classic failure modes**, in descending order of damage: an inflated terminal
value (high g, low WACC, or both); a peak year used as base FCF; growth extrapolated
from a lucky stretch; SBC ignored; and false confidence from the sheer amount of
arithmetic — a spreadsheet with 200 cells feels rigorous while resting on three guesses.

### 3.8 DCF data checklist

| Input | Primary source | Convenient source | Watch out for |
|---|---|---|---|
| OCF, capex, FCF history | 10-K cash flow statement (EDGAR) | `yfinance` cash-flow rows | SBC add-back; one-off items; restatements |
| Shares outstanding | 10-K cover page / latest 10-Q | `sharesOutstanding` | Buybacks/dilution since filing; use diluted count |
| Debt & cash | Balance sheet (EDGAR) | `totalDebt`, `totalCash` | Leases counted as debt or not; "cash" incl. securities |
| Risk-free rate | FRED `DGS10` | Yahoo `^TNX` | Use current, not historical average |
| Beta | Yahoo Finance | Damodaran industry betas | Stale after capital-structure changes |
| ERP | Damodaran implied ERP | — | Updated monthly; this tool hardcodes 5% |
| Cost of debt | Interest expense ÷ debt (10-K) | FRED `BAA10Y` + spread | This tool hardcodes 5% |

---

## 4. Method 2 — Comparable Company Analysis (Comps)

### The idea

> **Similar assets should sell for similar prices. Price this company's earnings,
> sales, cash flow and book value the way the market prices its peers'.**

Comps is the real-estate-appraisal of stock valuation
([§2.6](#26-multiples--the-markets-price-tags)): no forecast, no discount rate — just
"companies like this trade at 20× earnings; this one earns $0.90; call it $18." It's
fast, grounded in prices people are actually paying today, and immune to your own
forecasting biases. Its cost is a deep structural assumption: **that the peer group is
correctly priced.** Comps tells you what a company is worth *relative to* its
neighborhood. If the whole neighborhood is in a bubble, comps will cheerfully appraise
your house at bubble prices. In 1999 every dot-com looked reasonable *compared to other
dot-coms*.

### 4.1 Sub-components: the five multiples, applied

Each multiple takes a sector-typical price tag and applies it to this company's own
fundamental. SteadyBrew (Consumer Defensive medians: P/E 20×, fwd P/E 17×, EV/EBITDA
13×, P/S 1.5×, P/B 3.5×):

| Multiple | Formula | SteadyBrew arithmetic | Implied share value |
|---|---|---|---|
| P/E (trailing) | EPS × median P/E | 0.90 × 20 | **$18.00** |
| P/E (forward) | fwd EPS × median fwd P/E | 1.00 × 17 | **$17.00** |
| EV/EBITDA | (EBITDA × median − debt + cash) ÷ shares | (160×13 − 200 + 50) ÷ 100 | **$19.30** |
| P/S | (revenue × median) ÷ shares | (1,000 × 1.5) ÷ 100 | **$15.00** |
| P/B | BVPS × median P/B | 5.00 × 3.5 | **$17.50** |

Note the EV/EBITDA route is the only one that must detour through enterprise value:
multiply EBITDA into an implied EV, then convert EV back to equity by removing debt and
adding cash ([§2.1](#21-companies-shares-and-prices)).

### 4.2 Sub-component: combining them honestly

Five estimates, one headline. Two subtleties in how they're merged:

1. **Trailing and forward P/E are one opinion, not two.** Both price *earnings*; a
   flat average of all five rows would hand the earnings story two votes out of five.
   So the two P/Es are first averaged into a single **Earnings** figure ($17.50).
2. **Median, not mean, across the categories.** The four independent lenses —
   Earnings $17.50, EBITDA $19.30, Sales $15.00, Book $17.50 — are combined by
   *median*: **$17.50**. A median shrugs off one deranged reading (P/S is the usual
   culprit — see the pitfalls below); a mean gets dragged by it.

*SteadyBrew comps value: **$17.50** — right at the market's $18, which is unsurprising:
comps measures conformity, and SteadyBrew is a typical member of its sector.*

### 4.3 Sub-component: the peer multiples themselves

Where do the median multiples come from? Three tiers, in rising order of effort:

- **Sector-median tables** (what this tool hardcodes): one set of multiples per broad
  sector. Fast, always available, blunt — "Technology" spans both a 40%-growth SaaS
  firm and a shrinking PC assembler.
- **Published industry data**: Damodaran's datasets give current P/E, EV/EBITDA, P/S,
  P/B by fine-grained industry, refreshed annually
  ([§10](#10-where-to-get-the-data)); stock screeners (Finviz, stockanalysis.com) let
  you pull medians for any filtered group.
- **A hand-built peer set** (the professional standard): pick 5–10 genuinely
  comparable companies — similar business model, growth, margins, size — and compute
  their multiples yourself. The quality of a comps valuation *is* the quality of the
  peer list.

And the crucial adjustment amateurs skip: **the median multiple assumes a median
company.** A business with better growth, margins, and returns than its peers deserves
an above-median multiple, and vice versa. The cleanest example is P/B for banks, where
a defensible multiple can be derived rather than borrowed: `justified P/B ≈ (ROE − g) ÷
(r − g)`. A bank earning ROE 8% with r = 10%, g = 3% justifies P/B of (8−3)/(10−3) ≈
**0.71×** — applying the sector's 1.5× median to it would double-count quality it
doesn't have ([§9.4](#94-the-bank-harborstone-financial)).

### 4.4 Where comps works, and where it lies

**Trust it most when** the company has positive fundamentals to multiply, a genuinely
comparable peer group exists, and you want a market-grounded cross-check on a DCF —
which is most profitable public companies most of the time.

**Distrust it when:**

- **The whole sector is mispriced.** Comps is relative valuation; it cannot see
  absolute bubbles or absolute panics. This is the deep reason to keep DCF in the mix.
- **Earnings are at a cyclical extreme.** A cyclical at peak earnings shows a low P/E
  precisely when it's most dangerous ([§9.6](#96-cyclical-peakco-drilling)) — the E is
  about to halve, not the P.
- **The company is an outlier by construction** — no true peers (unique business
  models), or fundamentals near zero making every multiple explode or vanish.
- **Margins differ wildly within the "sector"** — P/S across a group with 20–80% gross
  margins is numerology.

**Failure modes:** peer lists assembled to flatter (compare to the frothiest five
names and everything looks cheap); mixing multiple *types* (trailing P/E against
forward medians); forgetting that implied-EV arithmetic needs the debt/cash bridge;
and averaging in a multiple that's obviously broken for this company instead of
dropping it.

### 4.5 Comps data checklist

| Input | Primary source | Convenient source | Watch out for |
|---|---|---|---|
| EPS (trailing, forward) | 10-K; analyst consensus | `trailingEps`, `forwardEps` | Diluted vs basic; one-off items in E |
| Revenue, EBITDA | 10-K income statement | `totalRevenue`, `ebitda` | Company-"adjusted" EBITDA creep |
| BVPS | Balance sheet | `bookValue` | Recent write-downs |
| Debt, cash | Balance sheet | `totalDebt`, `totalCash` | Same caveats as DCF |
| Peer multiples | Hand-built peer set | Damodaran industry files; screeners | Sector tables are blunt; medians assume median quality |

---

## 5. Method 3 — Asset-Based Valuation

### The idea

> **Forget the future entirely. What would be left for shareholders if the company
> sold everything it owns and paid everything it owes, today?**

This is valuation at its most conservative — no forecasts, no growth, no multiples,
just the balance sheet read literally. For most operating companies the answer is a
*floor*, not a target: a going concern is worth its future cash generation, which
usually towers over its liquidation value. But floors matter. They tell you what
survives if the growth story dies, and for a specific class of companies —
covered below — the floor *is* the valuation.

### 5.1 Sub-components: book value, tangible book value, and the average

Three numbers, then a blend:

**Book value per share (BVPS).** Total assets − total liabilities = shareholders'
equity, ÷ shares ([§2.2](#22-the-three-financial-statements)). SteadyBrew: $500M equity
÷ 100M = **$5.00**.

**Tangible book value per share.** The same, minus goodwill and intangibles — the
assets that can't be auctioned. SteadyBrew carries $150M of goodwill from an old
acquisition: tangible equity $350M → **$3.50** per share. The gap between the two
numbers is itself information: a company whose equity is mostly goodwill is a company
whose balance sheet is mostly memories of prices once paid.

**The estimate** splits the difference: (5.00 + 3.50) ÷ 2 = **$4.25**. Halfway between
"the ledger as written" and "only what you could physically sell" — a deliberate
hedge against both goodwill that's worthless and goodwill that's genuinely valuable.

Against SteadyBrew's $18 price, $4.25 looks absurd — and that's the correct reading,
not a failure. SteadyBrew's worth lives in its brand, locations, and repeat customers,
none of which the ledger records. The asset floor says: *if the coffee business itself
became worthless tomorrow, roughly $4 of hard value per share remains.* The other $14
of the price is the market's bet on the enterprise as a living thing.

### 5.2 What the ledger gets wrong in both directions

Book value can *understate* reality: land and buildings carried at decades-old cost;
brands built (not bought) and so recorded at zero; over-depreciated equipment still
running fine. Deep-value investors hunt precisely these — companies trading below a
book value that is itself understated. And it can *overstate*: goodwill from
overpriced acquisitions awaiting a write-down; inventory nobody will buy; receivables
that won't be collected; specialized equipment worth scrap in a liquidation. The
balance sheet is a starting point for an appraisal, never the appraisal itself.

### 5.3 Where asset-based works, and where it lies

**It's the primary lens for:**

- **Banks and insurers** — their assets are loans and securities marked near current
  value, and equity-vs-assets is the actual regulatory and economic engine of the
  business. Book value is *the* language of bank valuation
  ([§9.4](#94-the-bank-harborstone-financial)).
- **Deep-value and liquidation situations** — price below tangible book is the
  classic Graham hunting ground (his "net-nets" went further: price below current
  assets minus *all* liabilities).
- **Holding companies, REITs, asset plays** — where the company is substantially a
  container of marketable assets.
- **A sanity floor for everything else** — the number that catches you when every
  growth assumption fails.

**It's near-meaningless for:** software, services, brands, platforms — any business
whose productive assets are people, code, and reputation. Expect single-digit
percentages of the market price, and read that gap as "value is intangible," not
"98% overvalued." (This tool's outlier filter typically excludes the asset value from
the fair-value average for exactly these companies — visibly, in the Summary.)

### 5.4 Asset-based data checklist

| Input | Primary source | Convenient source | Watch out for |
|---|---|---|---|
| Total assets, liabilities, equity | 10-K balance sheet (EDGAR) | `yfinance` balance-sheet rows | Label drift across sources |
| Goodwill & intangibles | Balance sheet detail | `Tangible Book Value` row when present | Missing breakdown → tangible = book (flagged in warnings) |
| Shares outstanding | 10-K cover / 10-Q | `sharesOutstanding` | Same as DCF |

---

## 6. Method 4 — Dividend Discount Model (DDM)

### The idea

> **The only cash a minority shareholder ever actually receives is the dividend. So
> value the stock as the present value of all its future dividends.**

There's a purist elegance here: earnings, cash flow, book value are all *claims*;
dividends are *checks*. For a stockholder who will never control the company or force
a sale, dividends (plus the eventual resale, itself priced off future dividends) are
the entire economic experience. The DDM prices exactly that stream — which makes it
sharply informative for genuine dividend machines, and useless for everyone else.

### 6.1 Sub-components: D0, g, r — and the Gordon formula

The perpetual-growth (Gordon) form needs just three inputs:

**D0 — the current annual dividend.** SteadyBrew: **$0.72** per share. Fact, not
forecast; read it off the company's payment history.

**g — the perpetual dividend growth rate.** Estimated from the dividend's own history
(CAGR over the last several complete years — damped to ≤15%, and excluding the
current partial year, whose two-of-four payments would otherwise register as a fake
cut). SteadyBrew has raised its payout ~**5%** a year. Sanity-check g against the
payout ratio: SteadyBrew already pays out 80% of earnings, so its dividend can only
outgrow earnings briefly — g above earnings growth is borrowed time.

**r — the required return.** Dividends flow only to shareholders, so discount at the
*cost of equity* from CAPM, not WACC: SteadyBrew's **9.0%**.

Assemble ([§2.3](#23-the-time-value-of-money)):

```
D1 = D0 × (1 + g) = 0.72 × 1.05 = $0.756        (next year's expected dividend)
Value = D1 ÷ (r − g) = 0.756 ÷ (0.09 − 0.05) = $18.90
```

*SteadyBrew DDM value: **$18.90** — a whisker above the $18 price. A 4% yield growing
at 5% against a 9% requirement is, almost by construction, fair.*

### 6.2 The (r − g) denominator, demonstrated

Everything rides on a gap between two estimated percentages. Hold SteadyBrew's facts
fixed and wiggle only the growth assumption:

| g | 4% | 5% | 6% | 7% |
|---|---|---|---|---|
| r − g | 5% | 4% | 3% | 2% |
| **DDM value** | **$14.98** | **$18.90** | **$25.44** | **$38.52** |

Three points of g — well within honest disagreement about a dividend's future —
produce a 2.6× range in value. And at g ≥ r the formula divides by zero or goes
negative: mathematically, a dividend growing faster than your required return forever
is worth *infinity*, which is the model's way of saying "your assumptions cannot both
be true." When you see a DDM undefined-warning, that's what happened: measured growth
(even damped) met or exceeded CAPM's r. The cure is judgment: no company grows its
dividend faster than ~GDP forever, whatever the last five years measured. (Multi-stage
DDMs — fast growth for N years, then settling — exist precisely to bridge this; this
tool uses the single-stage form and flags when it breaks.)

### 6.3 What the DDM cannot see

- **Buybacks** ([§2.7](#27-dividends-and-buybacks)) — the other, now-larger channel of
  shareholder cash. A company returning 2% via dividends and 4% via buybacks is priced
  by the DDM on the 2% alone. Expect structural undervaluation of buyback-heavy names
  — Apple in [§9.2](#92-real-case-apple-aapl) is a textbook exhibit.
- **Retained earnings compounding.** A company paying out little and reinvesting at
  high ROIC is *creating* future dividends; the single-stage model sees only today's
  trickle.
- **The cut that hasn't happened yet.** History-derived g extrapolates the streak;
  payout ratios above 100%, collapsing coverage, or leverage spikes forecast the break
  in the streak. Check sustainability before believing g.

### 6.4 Where DDM works, and where it lies

**Trust it most for:** mature, stable payers with long records and payout policies
they defend — utilities, consumer staples, telecoms, big pharma, most banks in normal
times. For these, the DDM is arguably *more* honest than a DCF: the dividend is a
commitment management actually made, while FCF projections are your invention.

**Skip it for:** non-payers (nothing to discount — "not applicable," not "worth
zero"); token payers, where a symbolic dividend prices a rounding error of the
economics (the outlier filter usually catches these); high-growth payers whose g
collides with r; and buyback-dominant returners.

### 6.5 DDM data checklist

| Input | Primary source | Convenient source | Watch out for |
|---|---|---|---|
| Dividend history | Company IR page | `yfinance` dividends series | Splits; special one-off dividends; partial current year |
| D0 (trailing rate) | Last 4 declared payments | `trailingAnnualDividendRate` | Recently raised/cut rates vs trailing sum |
| g | CAGR of complete years | Computed (damped ≤15%) | Payout-ratio ceiling; coverage |
| r | CAPM (rf, β, ERP) | Computed | Same beta caveats as DCF |

---

## 7. Method 5 — Analyst Consensus

### The idea

> **Ask the people paid to study this company full-time.**

Sell-side analysts at banks and brokerages publish research on the stocks they cover:
an earnings model, a rating (buy/hold/sell), and a **price target** — where they
believe the stock will trade in ~12 months. The consensus aggregates them: mean
target, high, low, and the count of contributors. Unlike the other four methods this
isn't an independent calculation from fundamentals; it's a *survey of informed
opinion*. That makes it both valuable (analysts incorporate management access,
channel checks, industry texture no formula holds) and systematically biased.

### 7.1 Sub-components: mean, dispersion, count, rating

**The mean target** is the headline. **The high–low spread** is the honesty meter: a
tight $95–$110 band signals a well-understood business; a $40–$250 band
([§9.2](#92-real-case-apple-aapl) territory) signals that the professionals cannot
agree on what this company *is* — treat the mean of irreconcilable views accordingly.
**The count** is the confidence weight: forty analysts on a mega-cap is a real
consensus; two analysts on a micro-cap is two people (flagged low-confidence under 4).
**The rating** (strong buy → strong sell) compresses opinion further — read it knowing
that "sell" is professionally rare: analysts need management access and their
employers court the same companies for banking business, so the scale is shifted
optimistic. A consensus "hold" often functions as a polite "sell."

### 7.2 Known biases, briefly

**Optimism** (targets skew high, especially on popular names — conflicts of interest
plus career asymmetry: wrongly bullish with the crowd is survivable, wrongly bearish
alone is not). **Herding** (targets cluster near each other and near the current
price; the information content is partly circular). **Lag** (targets are revised
after big price moves, so post-crash consensus reads stale-high, post-rally
stale-low). **Anchoring** (12-month targets ≈ current price ± modest drift far more
often than fundamentals alone would produce).

None of this makes the consensus worthless — it makes it a *market-sentiment
instrument* rather than an independent valuation. Its best uses: as a reality check
("the street sees $21; my DCF says $60 — what do I know that forty professionals
don't?"), and as a proxy for near-term expectations that pure fundamentals can't see.

*SteadyBrew: 12 analysts, mean $21, range $16–$26 — a modest-conviction "somewhat
undervalued."*

### 7.3 Data checklist

| Input | Primary source | Convenient source | Watch out for |
|---|---|---|---|
| Mean/high/low target, count | Aggregators (LSEG, FactSet, Visible Alpha) | `targetMeanPrice` etc. via Yahoo | Free feeds subset the full analyst pool |
| Rating | Same | `recommendationMean` | Scale skews optimistic |

---

## 8. Which Method for Which Company

The single most common valuation error is not bad arithmetic — it's the right
arithmetic on the wrong company. This chapter is the map.

### 8.1 The matrix

| Company type | Lean on | Use with care | Ignore (or floor only) |
|---|---|---|---|
| Mature, profitable, dividend-paying (staples, utilities) | DCF, DDM | Comps, Analyst | Asset-Based |
| Mature, profitable, no/token dividend | DCF, Comps | Analyst | DDM, Asset-Based |
| Asset-light mega-cap tech | DCF (SBC-adjusted), Comps | Analyst | DDM, Asset-Based |
| Bank / insurer | Asset-Based, P/B comps, DDM | Analyst | DCF (FCF ill-defined) |
| Capital-heavy industrial | DCF, EV/EBITDA comps | Asset-Based | P/S |
| Cyclical (energy, mining, semis) | Normalized DCF, mid-cycle comps | Asset-Based | Trailing-P/E comps at cycle extremes |
| Pre-profit growth | P/S comps, Analyst | — | DCF, DDM, Asset-Based |
| Deep value / net-net | Asset-Based | Comps | DDM |
| REIT | DDM (dividends mandatory), NAV | P/B | Standard DCF (use FFO conventions) |
| Acquisition-built roll-up | DCF, Comps | Analyst | Asset-Based (goodwill noise) |

### 8.2 The reasoning, compressed

Ask three questions of any company, and the matrix falls out:

1. **Where does the value live — in assets or in operations?** Financial firms and
   asset plays: in the assets → book-value lenses lead. Everyone else: in the
   operations → cash-flow and earnings lenses lead, and book value is a floor.
2. **Are the cash flows forecastable?** Stable and positive → DCF earns its keep.
   Cyclical → only with normalized (mid-cycle) inputs. Negative → DCF abstains;
   you're left with relative tools and honesty about speculation.
3. **How does cash reach shareholders?** Committed dividends → DDM is a first-class
   witness. Buybacks or reinvestment → DDM undershoots by construction; let DCF carry
   that weight.

Comps applies almost everywhere *as a cross-check* — its requirement isn't a company
type but a sane peer group. Analyst consensus likewise — its requirement is merely
coverage. Neither should be your only witness, for the same reason you don't convict
on one testimony.

### 8.3 What the tool does with this chapter

You can encode your judgment as method weights (`--weights` in the CLI, sliders in the
GUI) — e.g. for a bank, shift weight from DCF toward Asset-Based and DDM. Where you
don't, the outlier filter provides a crude automatic version: a method whose output
sits more than 2.5× from the pack's median is treated as structurally inapplicable and
excluded from the fair-value estimate (shown, labeled, but not averaged). It's
blunter than the reasoning above — it can't tell *why* a method diverged — but it
reliably catches the two big cases: asset floors under operating businesses, and
token-dividend DDMs.

---

## 9. Worked Cases — Six Companies End to End

Six walkthroughs: the fictional SteadyBrew completed, two real companies run through
this tool (numbers captured July 2026 — they will have moved by the time you read
this), and three archetypes constructed to show each method failing and succeeding on
cue.

### 9.1 SteadyBrew Coffee Co. — the full synthesis

Gathering the chapters: price $18.00, and five verdicts —

| Method | Value | Chapter | One-line story |
|---|---|---|---|
| DCF | $21.86 | [§3](#3-method-1--discounted-cash-flow-dcf) | Steady FCF fading 10%→2.5%, WACC 8.5% |
| Comps | $17.50 | [§4](#4-method-2--comparable-company-analysis-comps) | Priced like a typical defensive |
| Asset-Based | $4.25 | [§5](#5-method-3--asset-based-valuation) | The floor if the business dies |
| DDM | $18.90 | [§6](#6-method-4--dividend-discount-model-ddm) | 4% yield growing 5% vs 9% required |
| Analyst | $21.00 | [§7](#7-method-5--analyst-consensus) | 12 analysts, mild optimism |

Triangulation (as the tool computes it): the $4.25 asset floor sits 4.4× below the
median of the pack — structurally inapplicable to a going-concern coffee chain —
so it's **excluded**. The four survivors span $17.50–$21.86, a tight cluster;
weighted (DCF 35 : Comps 25 : DDM 15 : Analyst **0**, renormalized over the
non-zero weights) they blend to a **fair value estimate of $19.81**, band at the
±15% floor → **range $16.84–$22.79**. Price $18.00 → **FAIRLY VALUED**.

The reading a human should take away: four independent lenses, spanning theory-heavy
(DCF) to market-survey (Analyst), all land within ±12% of each other. That
*agreement* — rarer than you'd hope — is the actual finding. SteadyBrew is priced
about right; the interesting decision is whether its 4% yield and steadiness suit
your purposes, not whether the market has blundered. (Analyst is shown but weighted
0% by default — street opinion stays visible without pulling the center.)

### 9.2 Real case: Apple (AAPL)

The tool, July 2026, price **$333.02**:

| Method | Value | vs. price | What happened |
|---|---|---|---|
| DCF | $68.78 | −79% | Trailing FCF CAGR measured *negative* (−3.9%) → model projects gentle decline |
| Comps | $182.00 | −45% | Even generous tech multiples can't reach $333 from current earnings |
| Asset-Based | $5.02 | −98% | ~$75B book under a $5T market cap |
| DDM | $17.54 | −95% | ~0.3% yield: a token stream, dutifully discounted |
| Analyst | $318.81 | −4% | 43 analysts, range $215–$400 |

The filter excludes Asset-Based and DDM (both >2.5× from the pack); with Analyst at
its default weight of 0 the survivors that move the center are DCF and Comps, still
spanning ~2.6×, so the band hits its ±40% ceiling: estimate **$115.96**, range
~$70–$162, verdict **OVERVALUED — flagged weak**.

This case rewards slow reading, because every number is *individually defensible*:

- The **DCF isn't broken** — it's honestly reporting that backward-looking inputs
  (flat recent FCF, SBC-inflated at that) cannot justify the price. $333 is a claim
  about services growth, new categories, and buyback-shrunk share counts — forward
  stories a historical-CAGR model refuses to invent. At 52.6%, even its terminal
  share is modest; the gap is the *inputs*, not the arithmetic.
- The **DDM at $17.54** is the token-dividend pathology of
  [§6.4](#64-where-ddm-works-and-where-it-lies) in the wild: Apple returns capital
  overwhelmingly via buybacks, which a dividend model is structurally blind to.
- The **analyst consensus at $319** is anchoring in the wild: forty-three
  professionals, mean within 4% of the current price. Information about sentiment,
  not an independent valuation.
- The **±40% band is the tool at its most honest**: when witnesses this qualified
  disagree this much, "OVERVALUED (weak)" means *the market is paying for a future
  that fundamentals-as-filed don't yet show* — which has been true of Apple for
  fifteen years, sometimes profitably for buyers, sometimes not.

What a practitioner does next: rebuild the DCF forward — normalize FCF for SBC,
model buybacks shrinking the share count, test what growth $333 *implies* (a
reverse DCF), and decide whether that implied future is credible. The tool's role
was to surface the question precisely, not to settle it.

### 9.3 Real case: Coca-Cola (KO)

The tool, July 2026, price **$82.25**:

| Method | Value | What happened |
|---|---|---|
| DCF | $6.20 | FCF CAGR measured −17.8% → projection collapses |
| Comps | ~$36 | Defensive multiples on current earnings |
| Asset-Based | $4.22 | Brand nowhere on the ledger |
| DDM | $88 | Six decades of raises: the model's home turf |
| Analyst | $88 | Street agrees with the dividend lens |

Filter excludes DCF and Asset-Based; with Analyst weight 0 the center is the
weighted Comps+DDM blend ≈ **$55.50**, band ±30%, range ~$39–$72 →
**OVERVALUED**.

Two teachable moments. First, **the DCF's collapse is an input wound, not a model
wound**: a recent FCF dip (acquisitions, currency, timing) dragged the *measured*
CAGR to −17.8%, and ten faded years of that produce $6. The tool did warn — the
negative-CAGR caution — and the remedy is a `--growth` override with a normalized
figure after reading *why* FCF dipped. Second, **DDM and Analyst agreeing at $88 on
a 60-year dividend aristocrat is exactly when the DDM deserves its weight** — this
is the mirror image of Apple, where the same model produced noise. Method
applicability isn't academic; it flips company by company.

### 9.4 The bank: "Harborstone Financial"

Constructed: a regional bank at price $45. BVPS $50, tangible BVPS $46, EPS $4.00
(ROE = 4.00/50 = 8%), dividend $1.80 (4% yield), β 1.1 → r = 4.5% + 1.1×5% = 10%.

- **Asset-Based:** (50 + 46)/2 = **$48** — here a *primary* estimate, not a floor:
  a bank's loans and securities are marked near reality, and price-vs-book is the
  native economics ([§5.3](#53-where-asset-based-works-and-where-it-lies)).
- **P/B comps, adjusted:** the sector-median 1.5× would imply $75 — but the median
  bank earns ~12% ROE and Harborstone earns 8%. Justified P/B = (ROE−g)/(r−g) =
  (8−3)/(10−3) ≈ **0.71×** → ~$36. The unadjusted median flatters; the adjustment
  is the entire skill ([§4.3](#43-sub-component-the-peer-multiples-themselves)).
- **DDM:** D1 = 1.80×1.03 = 1.854; ÷(0.10−0.03) = **$26.49** — real information
  (banks pay real dividends) but an undercount: it misses buybacks and assumes
  today's payout forever.
- **DCF: abstain.** Deposits flowing in are "operating cash"; loans going out are
  "investing." FCF for a bank is a category error, and the honest move is the one
  this tool's warnings push toward — skip, don't force.

Synthesis: $26–$48 with the asset and adjusted-book lenses clustered at $36–$48
around a $45 price. A bank at 0.9× book earning 8% ROE is priced *about right* —
below book is not automatically a bargain when returns are below requirement.

### 9.5 Pre-profit: "CloudPipe SaaS"

Constructed: revenue $200M growing 40%, net loss −$50M, FCF −$30M, no dividend,
tangible book $1.20/share, 50M shares, price $30 (market cap $1.5B = 7.5× sales).

Run the five methods and watch them abstain in order: DCF — negative seed,
meaningless. DDM — nothing to discount. Asset-Based — $1.20 floor, 4% of price.
Earnings multiples — no E. What remains: **P/S** (sector median 5.5× → implied $22)
and **two analysts at $35**. The honest summary the tool would give — two methods,
wide band — *is* the analysis: this valuation is a story about year-five revenue
and eventual margins, and no arithmetic on today's statements can carry it. The
practitioner's tool here is a *reverse* DCF — "price implies revenue must reach X
at Y% margin; do I believe that?" — plus unit economics this guide's methods don't
touch. Knowing when the toolbox doesn't apply is using it well.

### 9.6 Cyclical: "PeakCo Drilling"

Constructed: an oil-services firm at price $60, **peak-of-cycle** EPS $8.00 →
trailing P/E 7.5× against an Energy median of 12×. Comps says: implied $96, screaming
bargain — 60% upside!

Now the trap. Mid-cycle EPS, averaged across the last full boom-bust, is $3.00.
At 12×, that's **$36** — the stock at $60 is *expensive* on normalized earnings.
Cyclicals look cheapest on trailing multiples at exactly the moment earnings are
about to halve (and look terrifyingly expensive at the trough — the historic
buying moment). Every trailing-number method inherits the disease: the DCF's base
FCF and measured CAGR are both cycle artifacts (damping helps, but a peak seed is a
peak seed), and even the analyst consensus rides the cycle's mood. The discipline:
value cyclicals on **normalized, mid-cycle** inputs — average earnings and FCF
across 7–10 years — or on asset/replacement value near troughs, and treat sector
medians (Energy's 12× is low *because* the market knows this) as already carrying
the cycle's scars.

---

## 10. Where to Get the Data

Every input in this guide, sourced. Free tiers first — they cover everything a
private investor needs.

### 10.1 Primary sources (authoritative, free)

**SEC EDGAR** — [sec.gov/cgi-bin/browse-edgar](https://www.sec.gov/cgi-bin/browse-edgar)
— every filing of every US public company, as filed. The 10-K (annual) and 10-Q
(quarterly) contain the three statements behind every number in chapters 3–6. For
programmatic access, the XBRL APIs at `data.sec.gov` serve every reported fact as
JSON (`/api/xbrl/companyfacts/CIK{cik}.json`) — free, keyless, 10 req/s, descriptive
User-Agent required. When any two sources disagree, EDGAR wins: it's what the company
signed.

**FRED** (Federal Reserve Economic Data) — [fred.stlouisfed.org](https://fred.stlouisfed.org)
— the macro inputs: `DGS10` (10-year Treasury = risk-free rate; this tool uses it
when `FRED_API_KEY` is set) and `BAA10Y` (corporate spread → cost-of-debt estimates).
Free key.

**Damodaran's data pages** —
[pages.stern.nyu.edu/~adamodar](https://pages.stern.nyu.edu/~adamodar/New_Home_Page/data.html)
— the standard free reference for the *assumption* layer: implied equity risk premium
(updated monthly; 4.23% in Jan 2026), industry-level P/E / EV/EBITDA / P/S / P/B
(`pedata.xls`, `vebitda.xls`, `psdata.xls`, `pbvdata.xls`), industry betas
(`betas.xls`) and costs of capital (`wacc.xls`), refreshed each January. These are
the live versions of the constants this tool hardcodes.

**Company investor-relations pages** — dividend histories, share counts, guidance,
and the annual report as management presents it.

### 10.2 Convenient aggregators

**Yahoo Finance / `yfinance`** — what this tool uses: prices, statements, estimates,
dividends, one keyless call. The trade-offs, for honesty: it's an unofficial wrapper
of undocumented endpoints (fields drift, outages happen), statement labels vary,
SBC isn't deducted from its FCF row, and ADR quote-vs-filing currencies differ (the
tool warns; [§11](#11-honest-limitations-and-further-reading)). Fine for estimation;
verify against EDGAR before conviction.

**Screeners** — [stockanalysis.com](https://stockanalysis.com), Finviz — fast peer
lists and sector medians for the comps of [§4](#4-method-2--comparable-company-analysis-comps).

### 10.3 Paid APIs (when you outgrow the free tier)

| Provider | Free tier | Paid from | Strength |
|---|---|---|---|
| Financial Modeling Prep | 250 calls/day | ~$22/mo | Deep fundamentals, targets, transcripts |
| EODHD | Demo only | $19.99–$59.99/mo | Broadest global coverage + fundamentals |
| Tiingo | Real, US daily data | ~$10/mo | Clean prices, generous limits |
| Finnhub | Real, generous | ~$50/mo | Real-time, estimates, news |

A robust hobbyist stack, for perspective: EDGAR for statements, FRED for rates,
Damodaran for assumptions, Yahoo for quotes — total cost $0.

### 10.4 Cross-checking discipline

Numbers differ across sources for boring reasons — restatements, trailing-twelve-month
vs fiscal-year windows, basic vs diluted shares, ADR ratios — and each divergence can
move a valuation more than any modeling choice. The rule: **one primary source
(EDGAR) plus one aggregator; when they disagree, the primary wins and the size of the
disagreement is itself information about data quality.**

---

## 11. Honest Limitations and Further Reading

### What this entire framework cannot do

**It cannot see the future.** Every method is arithmetic on assumptions; the
arithmetic is exact and the assumptions are guesses. The margin of safety
([§1](#1-what-a-company-is-worth)) exists because the guesses are wrong routinely.

**It prices businesses, not narratives, options, or manias.** Platform winner-take-all
dynamics, drug-trial binaries, meme squeezes — real phenomena, outside this toolbox.
When price is driven by story, fundamental tools measure the gap to the story, not
the story's truth.

**It is US-centric as implemented.** US risk-free rate, 21% tax, US sector medians —
and *no currency conversion*: an ADR quoting in USD while filing in EUR will produce
per-share values off by the exchange rate. The tool detects and warns loudly; the
warning means *stop*.

**Cheap can stay cheap.** A verdict of UNDERVALUED is a claim about value, not a
timetable. Markets correct mispricings on their schedule, not yours — and sometimes
the "mispricing" was your model all along. The five-witness disagreement, the band
width, the excluded methods: those are the tool telling you which it suspects.

### Further reading

- **Benjamin Graham, *The Intelligent Investor*** — margin of safety and Mr. Market;
  the temperament layer under all of this.
- **Aswath Damodaran, *The Little Book of Valuation*** (accessible) and *Investment
  Valuation* (the reference) — plus his free data, blog, and full lecture videos.
- **McKinsey, *Valuation: Measuring and Managing the Value of Companies*** — the
  practitioner's DCF bible; definitive on ROIC and value drivers.
- **Michael Mauboussin's essays** (*Expectations Investing*, "Measuring the Moat") —
  the reverse-DCF mindset used in [§9.2](#92-real-case-apple-aapl).
- **Piotroski (2000), "Value Investing: The Use of Historical Financial Statement
  Information"** — the original F-Score paper, readable by non-academics.

*Companion documents: `USER_GUIDE.md` — operating the calculator that implements all
of the above; `CLAUDE.md` — the codebase map for modifying it.*

