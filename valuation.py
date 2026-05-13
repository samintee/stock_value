#!/usr/bin/env python3
"""
Stock Intrinsic Value Calculator
Estimates fair value using DCF, Comps, Asset-Based, and DDM methods.
"""

import sys
import warnings
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import yfinance as yf
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

# ── Sector median multiples used when no peer data is available ───────────────
SECTOR_MEDIANS: dict[str, dict[str, float]] = {
    "Technology":             {"pe": 28.0, "ev_ebitda": 18.0, "ps": 5.5,  "pb": 5.0},
    "Healthcare":             {"pe": 22.0, "ev_ebitda": 15.0, "ps": 3.5,  "pb": 3.5},
    "Financial Services":     {"pe": 14.0, "ev_ebitda": 12.0, "ps": 2.5,  "pb": 1.5},
    "Consumer Cyclical":      {"pe": 18.0, "ev_ebitda": 11.0, "ps": 1.2,  "pb": 3.0},
    "Consumer Defensive":     {"pe": 20.0, "ev_ebitda": 13.0, "ps": 1.5,  "pb": 3.5},
    "Industrials":            {"pe": 20.0, "ev_ebitda": 13.0, "ps": 1.5,  "pb": 3.0},
    "Energy":                 {"pe": 12.0, "ev_ebitda":  8.0, "ps": 1.0,  "pb": 1.5},
    "Utilities":              {"pe": 18.0, "ev_ebitda": 11.0, "ps": 2.0,  "pb": 1.8},
    "Real Estate":            {"pe": 35.0, "ev_ebitda": 20.0, "ps": 5.0,  "pb": 2.0},
    "Basic Materials":        {"pe": 15.0, "ev_ebitda":  9.0, "ps": 1.2,  "pb": 2.0},
    "Communication Services": {"pe": 20.0, "ev_ebitda": 12.0, "ps": 2.5,  "pb": 3.0},
    "default":                {"pe": 18.0, "ev_ebitda": 12.0, "ps": 2.0,  "pb": 2.5},
}

MARKET_RISK_PREMIUM  = 0.05   # assumed equity risk premium
TERMINAL_GROWTH_RATE = 0.025  # Gordon Growth perpetual rate
COST_OF_DEBT         = 0.05   # pre-tax cost of debt (flat estimate)
CORPORATE_TAX_RATE   = 0.21
DCF_YEARS            = 10
FAIR_VALUE_BAND      = 0.15   # ±15% around average


# ═══════════════════════════════════════════════════════════════════════════════
#  DATA FETCHING
# ═══════════════════════════════════════════════════════════════════════════════

def resolve_ticker(query: str) -> str | None:
    """Return a valid ticker for the given name or symbol, or None."""
    # Try the query as-is first (fast path for direct ticker input)
    t = yf.Ticker(query.upper())
    info = t.info
    if info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose"):
        return query.upper()

    # Fall back to Yahoo Finance search
    try:
        results = yf.Search(query, max_results=5)
        for quote in results.quotes:
            # Prefer US equities
            if quote.get("quoteType") == "EQUITY" and quote.get("exchange") in (
                "NMS", "NYQ", "NGM", "NCM", "ASE", "PCX"
            ):
                return quote["symbol"]
        if results.quotes:
            return results.quotes[0]["symbol"]
    except Exception:
        pass

    return None


def fetch_risk_free_rate() -> float:
    """Fetch the current 10-year US Treasury yield from Yahoo Finance (^TNX)."""
    try:
        rate = yf.Ticker("^TNX").info.get("regularMarketPrice") or yf.Ticker("^TNX").info.get("previousClose")
        if rate:
            return float(rate) / 100
    except Exception:
        pass
    return 0.045  # fallback: 4.5%


def _first(df: pd.DataFrame, labels: list[str]) -> float | None:
    """Return the first row value (most-recent column) that exists in the DataFrame."""
    for label in labels:
        if label in df.index:
            val = df.iloc[:, 0].get(label)
            if val is not None and not (isinstance(val, float) and np.isnan(val)):
                return float(val)
    return None


def get_financial_data(ticker: str) -> dict:
    """Fetch and normalise all required data from yfinance into a flat dict."""
    t    = yf.Ticker(ticker)
    info = t.info

    data: dict = {"ticker": ticker, "warnings": []}

    # ── Basic identifiers ────────────────────────────────────────────────────
    data["name"]    = info.get("longName") or info.get("shortName", ticker)
    data["sector"]  = info.get("sector", "default") or "default"
    data["price"]   = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
    data["shares"]  = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")
    data["mktcap"]  = info.get("marketCap")
    data["beta"]    = float(info.get("beta") or 1.0)

    # ── Income / valuation metrics ───────────────────────────────────────────
    data["eps"]      = info.get("trailingEps")
    data["revenue"]  = info.get("totalRevenue")
    data["ebitda"]   = info.get("ebitda")
    data["bvps"]     = info.get("bookValue")          # book value per share
    data["pe"]       = info.get("trailingPE") or info.get("forwardPE")
    data["ev_ebitda"]= info.get("enterpriseToEbitda")
    data["ps"]       = info.get("priceToSalesTrailing12Months")
    data["pb"]       = info.get("priceToBook")
    data["ev"]       = info.get("enterpriseValue")

    # ── Debt / cash ──────────────────────────────────────────────────────────
    data["total_debt"] = float(info.get("totalDebt") or 0)
    data["cash"]       = float(info.get("totalCash") or info.get("cash") or 0)

    # ── Dividends ────────────────────────────────────────────────────────────
    data["div_rate"] = float(info.get("trailingAnnualDividendRate") or 0)

    # ── Cash flow statement ──────────────────────────────────────────────────
    try:
        cf = t.cashflow
        data["cashflow_df"] = cf if not cf.empty else None
        if cf.empty:
            data["warnings"].append("Cash flow statement is empty")
    except Exception as exc:
        data["cashflow_df"] = None
        data["warnings"].append(f"Cash flow fetch failed: {exc}")

    # ── Balance sheet ────────────────────────────────────────────────────────
    try:
        bs = t.balance_sheet
        data["balance_sheet_df"] = bs if not bs.empty else None
        if bs.empty:
            data["warnings"].append("Balance sheet is empty")
    except Exception as exc:
        data["balance_sheet_df"] = None
        data["warnings"].append(f"Balance sheet fetch failed: {exc}")

    # ── Dividend history ─────────────────────────────────────────────────────
    try:
        divs = t.dividends
        data["dividends"] = divs if not divs.empty else None
    except Exception:
        data["dividends"] = None

    return data


# ═══════════════════════════════════════════════════════════════════════════════
#  SHARED HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def safe_cagr(values: list[float], cap: float = 0.30) -> float:
    """
    Compute CAGR from a list of annual values (oldest→newest).
    Falls back to average YoY growth when signs differ. Clamps to [-20%, cap].
    """
    clean = [v for v in values if v is not None and not np.isnan(v)]
    if len(clean) < 2:
        return 0.05  # default 5 % if insufficient history

    start, end, n = clean[0], clean[-1], len(clean) - 1

    if start > 0 and end > 0:
        return float(np.clip((end / start) ** (1 / n) - 1, -0.20, cap))

    # Fallback: mean of positive-base YoY rates
    yoy = [
        (clean[i] - clean[i - 1]) / clean[i - 1]
        for i in range(1, len(clean))
        if clean[i - 1] > 0
    ]
    return float(np.clip(np.mean(yoy), -0.20, cap)) if yoy else 0.05


def capm_cost_of_equity(beta: float, rf: float) -> float:
    return rf + beta * MARKET_RISK_PREMIUM


def wacc(data: dict, rf: float) -> float:
    """Estimate WACC. Falls back to cost of equity when debt data is absent."""
    ke = capm_cost_of_equity(data["beta"], rf)
    debt  = data["total_debt"]
    mcap  = data["mktcap"] or ((data["price"] or 0) * (data["shares"] or 0))
    total = mcap + debt

    if total <= 0 or debt <= 0:
        return max(ke, 0.06)

    kd_after_tax = COST_OF_DEBT * (1 - CORPORATE_TAX_RATE)
    w = max((mcap / total) * ke + (debt / total) * kd_after_tax, 0.06)
    return float(w)


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 1 — DISCOUNTED CASH FLOW
# ═══════════════════════════════════════════════════════════════════════════════

def dcf_valuation(data: dict, rf: float) -> dict:
    result = {"method": "DCF", "value": None, "assumptions": {}, "warnings": list(data["warnings"])}

    cf = data.get("cashflow_df")
    shares = data["shares"]

    if cf is None:
        result["warnings"].append("No cash flow data — DCF skipped")
        return result
    if not shares:
        result["warnings"].append("Shares outstanding missing — DCF skipped")
        return result

    # Extract annual FCF — yfinance 1.x provides it directly
    fcf_row: pd.Series | None = None
    for label in ("Free Cash Flow", "Operating Cash Flow"):
        if label in cf.index:
            fcf_row = cf.loc[label]
            break

    if fcf_row is None:
        result["warnings"].append("Could not locate FCF/OCF row — DCF skipped")
        return result

    # If we're using Operating Cash Flow, subtract CapEx
    if fcf_row.name == "Operating Cash Flow" and "Capital Expenditure" in cf.index:
        capex_row = cf.loc["Capital Expenditure"]
        fcf_row = fcf_row + capex_row  # CapEx is stored as negative

    # Sort columns oldest→newest and build a clean list
    fcf_series = (
        fcf_row.dropna()
             .sort_index()
             .tolist()
    )
    fcf_series = [float(v) for v in fcf_series]

    if not fcf_series:
        result["warnings"].append("FCF series is empty — DCF skipped")
        return result

    base_fcf = fcf_series[-1]
    if base_fcf <= 0:
        result["warnings"].append(
            f"Most-recent FCF is negative (${base_fcf/1e9:.2f}B) — DCF estimate unreliable"
        )

    fcf_growth = safe_cagr(fcf_series, cap=0.25)
    if fcf_growth < 0:
        result["warnings"].append(
            f"Historical FCF CAGR is negative ({fcf_growth:.1%}). "
            "DCF projects declining cash flows — treat estimate with caution."
        )
    disc_rate  = wacc(data, rf)
    cost_eq    = capm_cost_of_equity(data["beta"], rf)

    # Project FCF for DCF_YEARS years and discount each to PV
    projected, pv_fcfs = [], 0.0
    fcf = base_fcf
    for yr in range(1, DCF_YEARS + 1):
        fcf *= (1 + fcf_growth)
        projected.append(fcf)
        pv_fcfs += fcf / (1 + disc_rate) ** yr

    # Terminal value via Gordon Growth Model, then discount back
    terminal_fcf   = projected[-1] * (1 + TERMINAL_GROWTH_RATE)
    terminal_value = terminal_fcf / (disc_rate - TERMINAL_GROWTH_RATE)
    pv_terminal    = terminal_value / (1 + disc_rate) ** DCF_YEARS

    # Equity value = PV of FCFs + PV of terminal + net cash
    net_cash     = data["cash"] - data["total_debt"]
    equity_value = pv_fcfs + pv_terminal + net_cash

    result["value"] = equity_value / shares
    result["assumptions"] = {
        "Base FCF":           f"${base_fcf/1e9:.2f}B",
        "FCF growth rate":    f"{fcf_growth:.1%}",
        "WACC":               f"{disc_rate:.2%}",
        "Cost of equity (CAPM)": f"{cost_eq:.2%}",
        "Risk-free rate":     f"{rf:.2%}",
        "Beta":               f"{data['beta']:.2f}",
        "Terminal growth":    f"{TERMINAL_GROWTH_RATE:.1%}",
        "PV of FCFs":         f"${pv_fcfs/1e9:.2f}B",
        "PV of terminal value": f"${pv_terminal/1e9:.2f}B",
        "Net cash adj.":      f"${net_cash/1e9:.2f}B",
    }
    return result


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 2 — COMPARABLE COMPANY ANALYSIS (COMPS)
# ═══════════════════════════════════════════════════════════════════════════════

def comps_valuation(data: dict) -> dict:
    result = {"method": "Comps", "value": None, "assumptions": {}, "warnings": []}

    sector  = data["sector"]
    medians = SECTOR_MEDIANS.get(sector, SECTOR_MEDIANS["default"])
    shares  = data["shares"]
    price   = data["price"]

    if not shares or not price:
        result["warnings"].append("Missing shares or price — Comps skipped")
        return result

    debt = data["total_debt"]
    cash = data["cash"]
    implied: dict[str, float] = {}

    # P/E → implied price = EPS × sector median P/E
    if data["eps"] and data["eps"] > 0:
        implied["P/E"] = data["eps"] * medians["pe"]

    # EV/EBITDA → implied equity value = (EBITDA × multiple) − debt + cash
    if data["ebitda"] and data["ebitda"] > 0 and shares:
        implied_ev = data["ebitda"] * medians["ev_ebitda"]
        implied["EV/EBITDA"] = (implied_ev - debt + cash) / shares

    # P/S → implied market cap = Revenue × multiple → price per share
    if data["revenue"] and data["revenue"] > 0 and shares:
        implied["P/S"] = (data["revenue"] * medians["ps"]) / shares

    # P/B → implied price = book value per share × sector median P/B
    if data["bvps"] and data["bvps"] > 0:
        implied["P/B"] = data["bvps"] * medians["pb"]

    if not implied:
        result["warnings"].append("No metrics available for Comps")
        return result

    result["value"] = float(np.mean(list(implied.values())))
    result["assumptions"] = {
        "Sector":  sector,
        "Source":  "Yahoo Finance sector median multiples (hardcoded fallbacks)",
        **{f"Median {k}": f"{v:.1f}×" for k, v in medians.items()},
        **{f"Implied via {k}": f"${v:.2f}" for k, v in implied.items()},
    }
    result["component_values"] = implied
    return result


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 3 — ASSET-BASED VALUATION
# ═══════════════════════════════════════════════════════════════════════════════

def asset_based_valuation(data: dict) -> dict:
    result = {"method": "Asset-Based", "value": None, "assumptions": {}, "warnings": []}

    shares = data["shares"]
    if not shares:
        result["warnings"].append("Shares outstanding missing — Asset-Based skipped")
        return result

    bs = data.get("balance_sheet_df")

    # Try to read directly from balance sheet DataFrame
    total_assets = total_liabs = book_equity = tangible_equity = None

    if bs is not None:
        total_assets    = _first(bs, ["Total Assets"])
        total_liabs     = _first(bs, ["Total Liabilities Net Minority Interest", "Total Liabilities"])
        book_equity     = _first(bs, ["Common Stock Equity", "Stockholders Equity"])
        tangible_equity = _first(bs, ["Tangible Book Value", "Net Tangible Assets"])

    # Fall back to info dict values (already per-share, so scale up)
    if book_equity is None and data["bvps"] and shares:
        book_equity = data["bvps"] * shares

    # If we still have assets+liabilities but not equity, compute it
    if book_equity is None and total_assets and total_liabs:
        book_equity = total_assets - total_liabs

    if book_equity is None:
        result["warnings"].append("Could not compute book equity — Asset-Based skipped")
        return result

    bvps = book_equity / shares

    # Tangible book value removes goodwill + intangibles
    if tangible_equity is not None:
        tbvps = tangible_equity / shares
    else:
        # No intangibles breakdown available — use book value as proxy
        tbvps = bvps
        result["warnings"].append("Intangibles/goodwill breakdown unavailable; tangible BV = book BV")

    # Simple average of the two as the valuation estimate
    result["value"] = (bvps + tbvps) / 2
    result["assumptions"] = {
        "Book equity":            f"${book_equity/1e9:.2f}B",
        "Book value / share":     f"${bvps:.2f}",
        "Tangible equity":        f"${(tangible_equity or book_equity)/1e9:.2f}B",
        "Tangible BV / share":    f"${tbvps:.2f}",
        "Estimate (avg of both)": f"${result['value']:.2f}",
    }
    if total_assets and total_liabs:
        result["assumptions"]["Total assets"]  = f"${total_assets/1e9:.2f}B"
        result["assumptions"]["Total liabs"]   = f"${total_liabs/1e9:.2f}B"

    return result


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 4 — DIVIDEND DISCOUNT MODEL
# ═══════════════════════════════════════════════════════════════════════════════

def ddm_valuation(data: dict, rf: float) -> dict:
    result = {"method": "DDM", "value": None, "assumptions": {}, "warnings": []}

    if not data["div_rate"] or data["div_rate"] <= 0:
        result["warnings"].append("Company pays no dividend — DDM not applicable")
        return result

    r = capm_cost_of_equity(data["beta"], rf)  # required return

    # Estimate dividend growth from historical annual dividends
    div_growth = 0.04  # fallback
    divs = data.get("dividends")
    if divs is not None and len(divs) >= 4:
        try:
            # Resample to annual totals; exclude the current partial year so it
            # doesn't falsely drag the growth rate negative (e.g. Jan–May only)
            annual = divs.resample("YE").sum()
            current_year = pd.Timestamp.now().year
            annual = annual[(annual > 0) & (annual.index.year < current_year)].tail(6)
            if len(annual) >= 2:
                div_growth = safe_cagr(annual.tolist(), cap=0.15)
        except Exception:
            pass

    # Gordon Growth Model is only defined when r > g
    if r <= div_growth:
        result["warnings"].append(
            f"Required return ({r:.2%}) ≤ dividend growth ({div_growth:.2%}) — DDM undefined"
        )
        return result

    D0 = data["div_rate"]
    D1 = D0 * (1 + div_growth)        # next year's expected dividend
    ddm_value = D1 / (r - div_growth)

    result["value"] = ddm_value
    result["assumptions"] = {
        "Trailing annual dividend (D0)": f"${D0:.4f}",
        "Expected dividend D1":          f"${D1:.4f}",
        "Dividend growth rate (g)":      f"{div_growth:.2%}",
        "Required return r (CAPM)":      f"{r:.2%}",
        "Risk-free rate":                f"{rf:.2%}",
        "Beta":                          f"{data['beta']:.2f}",
    }
    return result


# ═══════════════════════════════════════════════════════════════════════════════
#  OUTPUT
# ═══════════════════════════════════════════════════════════════════════════════

def _pct_color(pct: float) -> str:
    if pct > 5:
        return "green"
    if pct < -5:
        return "red"
    return "yellow"


def print_report(data: dict, results: list[dict], rf: float) -> None:
    price  = data["price"]
    ticker = data["ticker"]
    name   = data["name"]

    console.print()
    console.print(Panel(
        f"[bold cyan]{name}[/]  ([yellow]{ticker}[/])\n"
        f"Current price: [bold green]${price:.2f}[/]   "
        f"Sector: [dim]{data['sector']}[/]   "
        f"Risk-free rate: [dim]{rf:.2%}[/]",
        title="[bold]Intrinsic Value Analysis[/]",
        border_style="blue",
        padding=(0, 2),
    ))

    # ── Results table ────────────────────────────────────────────────────────
    tbl = Table(
        title="Valuation Results",
        box=box.ROUNDED,
        header_style="bold magenta",
        show_lines=True,
    )
    tbl.add_column("Method",          style="cyan",  min_width=14)
    tbl.add_column("Fair Value Est.", justify="right", style="bold", min_width=14)
    tbl.add_column("vs. Market",      justify="right", min_width=11)
    tbl.add_column("Key Assumptions", style="dim")

    for r in results:
        val = r["value"]
        if val is None or val <= 0:
            note = "; ".join(r["warnings"]) if r["warnings"] else "N/A"
            tbl.add_row(r["method"], "[dim]N/A[/]", "[dim]—[/]", note[:90])
            continue

        pct  = (val - price) / price * 100
        col  = _pct_color(pct)
        diff = f"[{col}]{pct:+.1f}%[/]"

        # Pick the 3 most informative assumption entries to display inline
        items    = [(k, v) for k, v in r["assumptions"].items() if "Source" not in k and "Sector" not in k]
        summary  = "  |  ".join(f"{k}: {v}" for k, v in items[:3])
        tbl.add_row(r["method"], f"${val:.2f}", diff, summary)

    console.print(tbl)

    # ── Detailed assumptions ─────────────────────────────────────────────────
    for r in results:
        if not r.get("assumptions"):
            continue
        lines = "\n".join(f"  [dim]{k}:[/]  {v}" for k, v in r["assumptions"].items())
        console.print(Panel(
            lines,
            title=f"[bold]{r['method']} — Assumptions[/]",
            border_style="dim",
            padding=(0, 1),
        ))

    # ── Summary and verdict ──────────────────────────────────────────────────
    valid = [r["value"] for r in results if r["value"] and r["value"] > 0]
    if valid:
        avg  = np.mean(valid)
        low  = avg * (1 - FAIR_VALUE_BAND)
        high = avg * (1 + FAIR_VALUE_BAND)

        summary_tbl = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2))
        summary_tbl.add_column("Label", style="bold")
        summary_tbl.add_column("Value", style="cyan")
        summary_tbl.add_row("Methods used",             str(len(valid)))
        summary_tbl.add_row("Simple average",           f"${avg:.2f}")
        summary_tbl.add_row(f"Fair value range (±{FAIR_VALUE_BAND:.0%})", f"${low:.2f} – ${high:.2f}")
        summary_tbl.add_row("Current market price",     f"${price:.2f}")

        console.print()
        console.print(Panel(summary_tbl, title="[bold]Summary[/]", border_style="green"))

        if price < low:
            margin  = (low / price - 1) * 100
            verdict = f"[bold green]UNDERVALUED[/] — stock trades {margin:.1f}% below the fair value floor (${low:.2f})"
        elif price > high:
            premium = (price / high - 1) * 100
            verdict = f"[bold red]OVERVALUED[/] — stock trades {premium:.1f}% above the fair value ceiling (${high:.2f})"
        else:
            verdict = f"[bold yellow]FAIRLY VALUED[/] — market price is within the estimated fair value range (${low:.2f} – ${high:.2f})"

        console.print(Panel(verdict, title="[bold]Verdict[/]", border_style="cyan"))
    else:
        console.print(Panel(
            "[red]Not enough valid valuation results to produce a fair value range.[/]",
            title="[bold]Summary[/]", border_style="red",
        ))

    # ── Collect and show all warnings ────────────────────────────────────────
    all_warnings = data.get("warnings", []) + [w for r in results for w in r.get("warnings", [])]
    if all_warnings:
        warn_lines = "\n".join(f"  [yellow]⚠[/]  {w}" for w in all_warnings)
        console.print(Panel(warn_lines, title="[bold yellow]Warnings[/]", border_style="yellow"))


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    console.print(Panel(
        "[bold]Stock Intrinsic Value Calculator[/]\n"
        "[dim]Methods: DCF · Comps · Asset-Based · DDM[/]",
        border_style="cyan",
        padding=(0, 2),
    ))

    query = console.input("\n[bold cyan]Enter company name or ticker:[/] ").strip()
    if not query:
        console.print("[red]No input provided. Exiting.[/]")
        sys.exit(1)

    with console.status(f"[cyan]Resolving ticker for '{query}'…"):
        ticker = resolve_ticker(query)

    if not ticker:
        console.print(
            f"[red]Could not resolve '{query}' to a valid ticker.\n"
            "Tip: try the ticker symbol directly (e.g. AAPL, MSFT, TSLA).[/]"
        )
        sys.exit(1)

    console.print(f"[green]✔[/] Resolved to [bold]{ticker}[/]")

    with console.status(f"[cyan]Fetching financial data for {ticker}…"):
        data = get_financial_data(ticker)
        rf   = fetch_risk_free_rate()

    if not data["price"]:
        console.print("[red]Could not fetch a current price. The ticker may be invalid or delisted.[/]")
        sys.exit(1)

    console.print(f"[green]✔[/] Data loaded — running valuations…")

    results = [
        dcf_valuation(data, rf),
        comps_valuation(data),
        asset_based_valuation(data),
        ddm_valuation(data, rf),
    ]

    print_report(data, results, rf)


if __name__ == "__main__":
    main()
