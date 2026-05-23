#!/usr/bin/env python3
"""
Stock Intrinsic Value Calculator
Estimates fair value using DCF, Comps, Asset-Based, DDM, and Analyst Consensus methods.
"""

import argparse
import csv
import io
import json
import math
import os
import sys
import time
import warnings
from datetime import date
from pathlib import Path

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import yfinance as yf
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

console = Console()

CACHE_DIR = Path.home() / ".stock_value_cache"
CACHE_TTL = 86_400  # 24 hours

SECTOR_MEDIANS: dict[str, dict[str, float]] = {
    "Technology":             {"pe": 28.0, "fpe": 24.0, "ev_ebitda": 18.0, "ps": 5.5,  "pb": 5.0},
    "Healthcare":             {"pe": 22.0, "fpe": 19.0, "ev_ebitda": 15.0, "ps": 3.5,  "pb": 3.5},
    "Financial Services":     {"pe": 14.0, "fpe": 12.0, "ev_ebitda": 12.0, "ps": 2.5,  "pb": 1.5},
    "Consumer Cyclical":      {"pe": 18.0, "fpe": 15.0, "ev_ebitda": 11.0, "ps": 1.2,  "pb": 3.0},
    "Consumer Defensive":     {"pe": 20.0, "fpe": 17.0, "ev_ebitda": 13.0, "ps": 1.5,  "pb": 3.5},
    "Industrials":            {"pe": 20.0, "fpe": 17.0, "ev_ebitda": 13.0, "ps": 1.5,  "pb": 3.0},
    "Energy":                 {"pe": 12.0, "fpe": 10.0, "ev_ebitda":  8.0, "ps": 1.0,  "pb": 1.5},
    "Utilities":              {"pe": 18.0, "fpe": 16.0, "ev_ebitda": 11.0, "ps": 2.0,  "pb": 1.8},
    "Real Estate":            {"pe": 35.0, "fpe": 30.0, "ev_ebitda": 20.0, "ps": 5.0,  "pb": 2.0},
    "Basic Materials":        {"pe": 15.0, "fpe": 13.0, "ev_ebitda":  9.0, "ps": 1.2,  "pb": 2.0},
    "Communication Services": {"pe": 20.0, "fpe": 17.0, "ev_ebitda": 12.0, "ps": 2.5,  "pb": 3.0},
    "default":                {"pe": 18.0, "fpe": 15.0, "ev_ebitda": 12.0, "ps": 2.0,  "pb": 2.5},
}

# Default method weights (renormalised across whichever methods produce valid results)
DEFAULT_WEIGHTS = {"DCF": 0.35, "Comps": 0.25, "Asset-Based": 0.15, "DDM": 0.15, "Analyst": 0.10}

MARKET_RISK_PREMIUM  = 0.05
TERMINAL_GROWTH_RATE = 0.025
COST_OF_DEBT         = 0.05
CORPORATE_TAX_RATE   = 0.21
DCF_YEARS            = 10
FAIR_VALUE_BAND      = 0.15


# ═══════════════════════════════════════════════════════════════════════════════
#  CLI
# ═══════════════════════════════════════════════════════════════════════════════

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="valuation",
        description="Stock intrinsic value calculator — DCF, Comps, Asset-Based, DDM, Analyst",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  python3 valuation.py                         # interactive prompt
  python3 valuation.py AAPL                    # single ticker
  python3 valuation.py AAPL MSFT GOOGL         # batch comparison
  python3 valuation.py AAPL --growth 0.12      # override FCF growth rate
  python3 valuation.py AAPL --wacc 0.09        # override WACC
  python3 valuation.py AAPL --years 15         # 15-year DCF projection
  python3 valuation.py AAPL MSFT --csv         # export batch as CSV
  python3 valuation.py AAPL --json             # JSON output
  python3 valuation.py AAPL MSFT --summary-only # batch table only

environment variables:
  FRED_API_KEY   If set, fetches 10-year Treasury from FRED instead of yfinance
""",
    )
    p.add_argument("tickers", nargs="*", metavar="TICKER",
                   help="Ticker symbols or company names (space-separated)")
    p.add_argument("--growth", type=float, metavar="RATE",
                   help="Override FCF growth rate, e.g. 0.12 = 12%%")
    p.add_argument("--wacc", type=float, metavar="RATE",
                   help="Override WACC, e.g. 0.09 = 9%%")
    p.add_argument("--years", type=int, default=DCF_YEARS,
                   help=f"DCF projection years (default {DCF_YEARS})")
    p.add_argument("--weights", type=str, metavar="W",
                   help="Method weights as dcf,comps,asset,ddm,analyst e.g. 0.4,0.3,0.1,0.1,0.1")
    p.add_argument("--json", action="store_true", help="Print results as JSON and exit")
    p.add_argument("--csv",  action="store_true", help="Print results as CSV and exit")
    p.add_argument("--no-cache", action="store_true", dest="no_cache",
                   help="Bypass local data cache")
    p.add_argument("--no-sensitivity", action="store_true", dest="no_sensitivity",
                   help="Skip the DCF sensitivity table")
    p.add_argument("--no-quality", action="store_true", dest="no_quality",
                   help="Skip quality metrics section")
    p.add_argument("--summary-only", action="store_true", dest="summary_only",
                   help="Batch mode: print only the comparison table, skip per-ticker detail")
    return p.parse_args()


def _parse_weights(raw: str | None) -> dict[str, float]:
    if not raw:
        return DEFAULT_WEIGHTS
    try:
        parts = [float(x) for x in raw.split(",")]
        if len(parts) != 5:
            raise ValueError
        return dict(zip(["DCF", "Comps", "Asset-Based", "DDM", "Analyst"], parts))
    except ValueError:
        console.print("[yellow]Warning: --weights must be 5 comma-separated floats; using defaults.[/]")
        return DEFAULT_WEIGHTS


# ═══════════════════════════════════════════════════════════════════════════════
#  CACHE
# ═══════════════════════════════════════════════════════════════════════════════

def _val_to_json(v):
    if v is None:
        return None
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    if isinstance(v, (np.integer, np.floating)):
        return float(v)
    if hasattr(v, "isoformat"):
        return str(v)
    return v


def _serialize_df(df: pd.DataFrame) -> dict:
    return {
        "__type__": "dataframe",
        "index":    [str(i) for i in df.index],
        "columns":  [str(c) for c in df.columns],
        "data":     [[_val_to_json(v) for v in row] for row in df.values.tolist()],
    }


def _deserialize_df(d: dict) -> pd.DataFrame:
    try:
        cols = pd.to_datetime(d["columns"])
    except Exception:
        cols = d["columns"]
    df = pd.DataFrame(d["data"], index=d["index"], columns=cols)
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="ignore")
    return df


def _serialize_series(s: pd.Series) -> dict:
    return {
        "__type__": "series",
        "index":    [str(i) for i in s.index],
        "values":   [_val_to_json(v) for v in s.values.tolist()],
    }


def _deserialize_series(d: dict) -> pd.Series:
    try:
        idx = pd.to_datetime(d["index"])
    except Exception:
        idx = d["index"]
    return pd.Series(d["values"], index=idx)


def _serialize_data(data: dict) -> dict:
    out = {}
    for k, v in data.items():
        if isinstance(v, pd.DataFrame):
            out[k] = _serialize_df(v)
        elif isinstance(v, pd.Series):
            out[k] = _serialize_series(v)
        elif isinstance(v, (np.integer, np.floating)):
            out[k] = float(v)
        else:
            out[k] = v
    return out


def _deserialize_data(raw: dict) -> dict:
    out = {}
    for k, v in raw.items():
        if isinstance(v, dict) and v.get("__type__") == "dataframe":
            out[k] = _deserialize_df(v)
        elif isinstance(v, dict) and v.get("__type__") == "series":
            out[k] = _deserialize_series(v)
        else:
            out[k] = v
    return out


def _cache_path(ticker: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    return CACHE_DIR / f"{ticker}_{date.today()}.json"


def load_from_cache(ticker: str) -> dict | None:
    p = _cache_path(ticker)
    if not p.exists():
        return None
    if time.time() - p.stat().st_mtime > CACHE_TTL:
        return None
    try:
        return _deserialize_data(json.loads(p.read_text()))
    except Exception:
        return None


def save_to_cache(ticker: str, data: dict) -> None:
    try:
        _cache_path(ticker).write_text(
            json.dumps(_serialize_data(data), indent=2, default=str)
        )
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════════════
#  DATA FETCHING
# ═══════════════════════════════════════════════════════════════════════════════

def resolve_ticker(query: str) -> str | None:
    t = yf.Ticker(query.upper())
    info = t.info
    if info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose"):
        return query.upper()
    try:
        results = yf.Search(query, max_results=5)
        for quote in results.quotes:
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
    """10-year US Treasury yield. Uses FRED if FRED_API_KEY env var is set, else yfinance."""
    fred_key = os.environ.get("FRED_API_KEY")
    if fred_key:
        try:
            import urllib.request
            url = (
                "https://api.stlouisfed.org/fred/series/observations"
                f"?series_id=DGS10&api_key={fred_key}&sort_order=desc&limit=1&file_type=json"
            )
            with urllib.request.urlopen(url, timeout=5) as resp:
                obs = json.loads(resp.read())["observations"][0]["value"]
            return float(obs) / 100
        except Exception:
            pass
    try:
        tnx = yf.Ticker("^TNX").info
        rate = tnx.get("regularMarketPrice") or tnx.get("previousClose")
        if rate:
            return float(rate) / 100
    except Exception:
        pass
    return 0.045


def _first(df: pd.DataFrame, labels: list[str]) -> float | None:
    """First row value from the most-recent column."""
    for label in labels:
        if label in df.index:
            val = df.iloc[:, 0].get(label)
            if val is not None and not (isinstance(val, float) and math.isnan(val)):
                return float(val)
    return None


def _col_at(df: pd.DataFrame, labels: list[str], year_idx: int = 0) -> float | None:
    """Value at year_idx offset from the most-recent column (0 = most recent)."""
    cols = sorted(df.columns, reverse=True)
    if year_idx >= len(cols):
        return None
    col = cols[year_idx]
    for label in labels:
        if label in df.index:
            v = df.loc[label, col]
            if v is not None and not (isinstance(v, float) and math.isnan(v)):
                return float(v)
    return None


def get_financial_data(ticker: str) -> dict:
    t    = yf.Ticker(ticker)
    info = t.info

    data: dict = {"ticker": ticker, "warnings": []}

    data["name"]    = info.get("longName") or info.get("shortName", ticker)
    data["sector"]  = info.get("sector", "default") or "default"
    data["price"]   = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
    data["shares"]  = info.get("sharesOutstanding") or info.get("impliedSharesOutstanding")
    data["mktcap"]  = info.get("marketCap")
    data["beta"]    = float(info.get("beta") or 1.0)

    data["eps"]           = info.get("trailingEps")
    data["feps"]          = info.get("forwardEps")
    data["revenue"]       = info.get("totalRevenue")
    data["ebitda"]        = info.get("ebitda")
    data["bvps"]          = info.get("bookValue")
    data["pe"]            = info.get("trailingPE") or info.get("forwardPE")
    data["ev_ebitda"]     = info.get("enterpriseToEbitda")
    data["ps"]            = info.get("priceToSalesTrailing12Months")
    data["pb"]            = info.get("priceToBook")
    data["ev"]            = info.get("enterpriseValue")
    data["current_ratio"] = info.get("currentRatio")

    data["total_debt"] = float(info.get("totalDebt") or 0)
    data["cash"]       = float(info.get("totalCash") or info.get("cash") or 0)

    data["div_rate"] = float(info.get("trailingAnnualDividendRate") or 0)

    data["analyst_mean"]   = info.get("targetMeanPrice")
    data["analyst_high"]   = info.get("targetHighPrice")
    data["analyst_low"]    = info.get("targetLowPrice")
    data["analyst_count"]  = int(info.get("numberOfAnalystOpinions") or 0)
    data["analyst_rating"] = info.get("recommendationMean")

    data["pct_institutional"] = info.get("heldPercentInstitutions")
    data["pct_insider"]       = info.get("heldPercentInsiders")

    try:
        cf = t.cashflow
        data["cashflow_df"] = cf if not cf.empty else None
        if cf.empty:
            data["warnings"].append("Cash flow statement is empty")
    except Exception as exc:
        data["cashflow_df"] = None
        data["warnings"].append(f"Cash flow fetch failed: {exc}")

    try:
        inc = t.income_stmt
        data["income_stmt_df"] = inc if not inc.empty else None
    except Exception:
        data["income_stmt_df"] = None

    try:
        bs = t.balance_sheet
        data["balance_sheet_df"] = bs if not bs.empty else None
        if bs.empty:
            data["warnings"].append("Balance sheet is empty")
    except Exception as exc:
        data["balance_sheet_df"] = None
        data["warnings"].append(f"Balance sheet fetch failed: {exc}")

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
    clean = [v for v in values if v is not None and not math.isnan(v)]
    if len(clean) < 2:
        return 0.05
    start, end, n = clean[0], clean[-1], len(clean) - 1
    if start > 0 and end > 0:
        return float(np.clip((end / start) ** (1 / n) - 1, -0.20, cap))
    yoy = [
        (clean[i] - clean[i - 1]) / clean[i - 1]
        for i in range(1, len(clean))
        if clean[i - 1] > 0
    ]
    return float(np.clip(np.mean(yoy), -0.20, cap)) if yoy else 0.05


def capm_cost_of_equity(beta: float, rf: float) -> float:
    return rf + beta * MARKET_RISK_PREMIUM


def calc_wacc(data: dict, rf: float) -> float:
    ke    = capm_cost_of_equity(data["beta"], rf)
    debt  = data["total_debt"]
    mcap  = data["mktcap"] or ((data["price"] or 0) * (data["shares"] or 0))
    total = mcap + debt
    if total <= 0 or debt <= 0:
        return max(ke, 0.06)
    kd_after_tax = COST_OF_DEBT * (1 - CORPORATE_TAX_RATE)
    return float(max((mcap / total) * ke + (debt / total) * kd_after_tax, 0.06))


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 1 — DISCOUNTED CASH FLOW
# ═══════════════════════════════════════════════════════════════════════════════

def _extract_fcf(data: dict) -> tuple[float | None, list[float]]:
    cf = data.get("cashflow_df")
    if cf is None:
        return None, []
    for label in ("Free Cash Flow", "Operating Cash Flow"):
        if label in cf.index:
            row = cf.loc[label]
            if label == "Operating Cash Flow" and "Capital Expenditure" in cf.index:
                row = row + cf.loc["Capital Expenditure"]
            vals = [float(v) for v in row.dropna().sort_index().tolist()]
            if vals:
                return vals[-1], vals
    return None, []


def _dcf_equity_per_share(
    base_fcf: float, growth: float, disc: float, years: int, net_cash: float, shares: float
) -> float:
    pv_fcfs, projected = 0.0, []
    fcf = base_fcf
    for yr in range(1, years + 1):
        fcf *= (1 + growth)
        projected.append(fcf)
        pv_fcfs += fcf / (1 + disc) ** yr
    terminal = projected[-1] * (1 + TERMINAL_GROWTH_RATE) / (disc - TERMINAL_GROWTH_RATE)
    pv_terminal = terminal / (1 + disc) ** years
    return (pv_fcfs + pv_terminal + net_cash) / shares


def dcf_valuation(
    data: dict, rf: float,
    override_growth: float | None = None,
    override_wacc: float | None = None,
    years: int = DCF_YEARS,
) -> dict:
    result = {"method": "DCF", "value": None, "assumptions": {}, "warnings": list(data["warnings"])}

    shares = data["shares"]
    if not shares:
        result["warnings"].append("Shares outstanding missing — DCF skipped")
        return result

    base_fcf, fcf_series = _extract_fcf(data)
    if base_fcf is None:
        result["warnings"].append("No cash flow data — DCF skipped")
        return result

    if base_fcf <= 0:
        result["warnings"].append(
            f"Most-recent FCF is negative (${base_fcf/1e9:.2f}B) — DCF estimate unreliable"
        )

    growth   = override_growth if override_growth is not None else safe_cagr(fcf_series, cap=0.25)
    disc     = override_wacc   if override_wacc   is not None else calc_wacc(data, rf)
    cost_eq  = capm_cost_of_equity(data["beta"], rf)
    net_cash = data["cash"] - data["total_debt"]

    if growth < 0 and override_growth is None:
        result["warnings"].append(
            f"Historical FCF CAGR is negative ({growth:.1%}). "
            "DCF projects declining cash flows — treat estimate with caution."
        )

    if disc <= TERMINAL_GROWTH_RATE:
        result["warnings"].append("WACC ≤ terminal growth rate — DCF undefined")
        return result

    val = _dcf_equity_per_share(base_fcf, growth, disc, years, net_cash, shares)
    result["value"] = val if val > 0 else None
    if val <= 0:
        result["warnings"].append("DCF produced negative equity value — shown as N/A")

    # Store internals for sensitivity table
    result["_growth"] = growth
    result["_disc"]   = disc

    pv_fcfs, projected = 0.0, []
    fcf_tmp = base_fcf
    for yr in range(1, years + 1):
        fcf_tmp *= (1 + growth)
        projected.append(fcf_tmp)
        pv_fcfs += fcf_tmp / (1 + disc) ** yr
    terminal    = projected[-1] * (1 + TERMINAL_GROWTH_RATE) / (disc - TERMINAL_GROWTH_RATE)
    pv_terminal = terminal / (1 + disc) ** years

    result["assumptions"] = {
        "Base FCF":              f"${base_fcf/1e9:.2f}B",
        "FCF growth rate":       f"{growth:.1%}" + (" [override]" if override_growth is not None else ""),
        "WACC":                  f"{disc:.2%}" + (" [override]" if override_wacc is not None else ""),
        "Cost of equity (CAPM)": f"{cost_eq:.2%}",
        "Risk-free rate":        f"{rf:.2%}",
        "Beta":                  f"{data['beta']:.2f}",
        "Terminal growth":       f"{TERMINAL_GROWTH_RATE:.1%}",
        "Projection years":      str(years),
        "PV of FCFs":            f"${pv_fcfs/1e9:.2f}B",
        "PV of terminal value":  f"${pv_terminal/1e9:.2f}B",
        "Net cash adj.":         f"${net_cash/1e9:.2f}B",
    }
    return result


def dcf_sensitivity(data: dict, base_growth: float, base_disc: float, years: int) -> pd.DataFrame:
    """5×5 grid of DCF per-share values around base growth / WACC."""
    base_fcf, _ = _extract_fcf(data)
    shares = data["shares"]
    if base_fcf is None or not shares:
        return pd.DataFrame()

    net_cash = data["cash"] - data["total_debt"]
    g_offsets = [-0.04, -0.02, 0.0, +0.02, +0.04]
    w_offsets = [-0.02, -0.01, 0.0, +0.01, +0.02]
    growths = [max(0.01, base_growth + g) for g in g_offsets]
    waccs   = [max(TERMINAL_GROWTH_RATE + 0.01, base_disc + w) for w in w_offsets]

    rows = []
    for g in growths:
        row = []
        for w in waccs:
            try:
                v = _dcf_equity_per_share(base_fcf, g, w, years, net_cash, shares)
                row.append(v if v > 0 else None)
            except Exception:
                row.append(None)
        rows.append(row)

    df = pd.DataFrame(
        rows,
        index=[f"{g:.0%}" for g in growths],
        columns=[f"{w:.1%}" for w in waccs],
    )
    df.index.name = "FCF Growth \\ WACC"
    return df


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 2 — COMPARABLE COMPANY ANALYSIS (COMPS)
# ═══════════════════════════════════════════════════════════════════════════════

def comps_valuation(data: dict) -> dict:
    result = {"method": "Comps", "value": None, "assumptions": {}, "warnings": []}
    sector  = data["sector"]
    medians = SECTOR_MEDIANS.get(sector, SECTOR_MEDIANS["default"])
    shares, price = data["shares"], data["price"]

    if not shares or not price:
        result["warnings"].append("Missing shares or price — Comps skipped")
        return result

    debt, cash = data["total_debt"], data["cash"]
    implied: dict[str, float] = {}

    if data.get("eps") and data["eps"] > 0:
        implied["P/E (trailing)"] = data["eps"] * medians["pe"]

    if data.get("feps") and data["feps"] > 0:
        implied["P/E (forward)"] = data["feps"] * medians["fpe"]

    if data.get("ebitda") and data["ebitda"] > 0:
        implied["EV/EBITDA"] = (data["ebitda"] * medians["ev_ebitda"] - debt + cash) / shares

    if data.get("revenue") and data["revenue"] > 0:
        implied["P/S"] = (data["revenue"] * medians["ps"]) / shares

    if data.get("bvps") and data["bvps"] > 0:
        implied["P/B"] = data["bvps"] * medians["pb"]

    if not implied:
        result["warnings"].append("No metrics available for Comps")
        return result

    result["value"] = float(np.mean(list(implied.values())))
    result["component_values"] = implied
    result["assumptions"] = {
        "Sector": sector,
        "Source": "Hardcoded sector median multiples",
        **{f"Median {k}": f"{v:.1f}×" for k, v in medians.items()},
        **{f"Implied via {k}": f"${v:.2f}" for k, v in implied.items()},
    }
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
    total_assets = total_liabs = book_equity = tangible_equity = None

    if bs is not None:
        total_assets    = _first(bs, ["Total Assets"])
        total_liabs     = _first(bs, ["Total Liabilities Net Minority Interest", "Total Liabilities"])
        book_equity     = _first(bs, ["Common Stock Equity", "Stockholders Equity"])
        tangible_equity = _first(bs, ["Tangible Book Value", "Net Tangible Assets"])

    if book_equity is None and data.get("bvps"):
        book_equity = data["bvps"] * shares
    if book_equity is None and total_assets and total_liabs:
        book_equity = total_assets - total_liabs

    if book_equity is None:
        result["warnings"].append("Could not compute book equity — Asset-Based skipped")
        return result

    bvps  = book_equity / shares
    tbvps = (tangible_equity / shares) if tangible_equity is not None else bvps
    if tangible_equity is None:
        result["warnings"].append("Intangibles/goodwill breakdown unavailable; tangible BV = book BV")

    result["value"] = (bvps + tbvps) / 2
    result["assumptions"] = {
        "Book equity":            f"${book_equity/1e9:.2f}B",
        "Book value / share":     f"${bvps:.2f}",
        "Tangible equity":        f"${(tangible_equity or book_equity)/1e9:.2f}B",
        "Tangible BV / share":    f"${tbvps:.2f}",
        "Estimate (avg of both)": f"${result['value']:.2f}",
    }
    if total_assets and total_liabs:
        result["assumptions"]["Total assets"] = f"${total_assets/1e9:.2f}B"
        result["assumptions"]["Total liabs"]  = f"${total_liabs/1e9:.2f}B"
    return result


# ═══════════════════════════════════════════════════════════════════════════════
#  METHOD 4 — DIVIDEND DISCOUNT MODEL
# ═══════════════════════════════════════════════════════════════════════════════

def ddm_valuation(data: dict, rf: float) -> dict:
    result = {"method": "DDM", "value": None, "assumptions": {}, "warnings": []}

    if not data["div_rate"] or data["div_rate"] <= 0:
        result["warnings"].append("Company pays no dividend — DDM not applicable")
        return result

    r = capm_cost_of_equity(data["beta"], rf)
    div_growth = 0.04
    divs = data.get("dividends")
    if divs is not None and len(divs) >= 4:
        try:
            annual = divs.resample("YE").sum()
            current_year = pd.Timestamp.now().year
            annual = annual[(annual > 0) & (annual.index.year < current_year)].tail(6)
            if len(annual) >= 2:
                div_growth = safe_cagr(annual.tolist(), cap=0.15)
        except Exception:
            pass

    if r <= div_growth:
        result["warnings"].append(
            f"Required return ({r:.2%}) ≤ dividend growth ({div_growth:.2%}) — DDM undefined"
        )
        return result

    D0 = data["div_rate"]
    D1 = D0 * (1 + div_growth)
    result["value"] = D1 / (r - div_growth)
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
#  METHOD 5 — ANALYST CONSENSUS
# ═══════════════════════════════════════════════════════════════════════════════

def analyst_valuation(data: dict) -> dict:
    result = {"method": "Analyst", "value": None, "assumptions": {}, "warnings": []}
    mean  = data.get("analyst_mean")
    count = data.get("analyst_count", 0)

    if not mean or mean <= 0:
        result["warnings"].append("No analyst price targets available")
        return result
    if count < 3:
        result["warnings"].append(f"Only {count} analyst(s) covering this stock — low confidence")

    result["value"] = float(mean)
    assump: dict[str, str] = {
        "Consensus target (mean)": f"${mean:.2f}",
        "# Analysts":              str(count),
    }
    if data.get("analyst_high"):
        assump["High target"] = f"${data['analyst_high']:.2f}"
    if data.get("analyst_low"):
        assump["Low target"]  = f"${data['analyst_low']:.2f}"
    if data.get("analyst_rating"):
        labels = {1: "Strong Buy", 2: "Buy", 3: "Hold", 4: "Sell", 5: "Strong Sell"}
        rv = data["analyst_rating"]
        assump["Consensus rating"] = labels.get(round(float(rv)), f"{rv:.1f}")
    result["assumptions"] = assump
    return result


# ═══════════════════════════════════════════════════════════════════════════════
#  QUALITY METRICS
# ═══════════════════════════════════════════════════════════════════════════════

def _piotroski(data: dict) -> dict | None:
    inc = data.get("income_stmt_df")
    bs  = data.get("balance_sheet_df")
    cf  = data.get("cashflow_df")
    if inc is None or bs is None or cf is None:
        return None

    score = 0
    signals: dict[str, str] = {}

    ta0  = _col_at(bs,  ["Total Assets"], 0)
    ta1  = _col_at(bs,  ["Total Assets"], 1)
    ni0  = _col_at(inc, ["Net Income", "Net Income Common Stockholders"], 0)
    ni1  = _col_at(inc, ["Net Income", "Net Income Common Stockholders"], 1)
    ocf0 = _col_at(cf,  ["Operating Cash Flow"], 0)
    gp0  = _col_at(inc, ["Gross Profit"], 0)
    gp1  = _col_at(inc, ["Gross Profit"], 1)
    rev0 = _col_at(inc, ["Total Revenue", "Revenue"], 0)
    rev1 = _col_at(inc, ["Total Revenue", "Revenue"], 1)
    ltd0 = _col_at(bs,  ["Long Term Debt", "Long-Term Debt"], 0)
    ltd1 = _col_at(bs,  ["Long Term Debt", "Long-Term Debt"], 1)
    ca0  = _col_at(bs,  ["Current Assets", "Total Current Assets"], 0)
    ca1  = _col_at(bs,  ["Current Assets", "Total Current Assets"], 1)
    cl0  = _col_at(bs,  ["Current Liabilities", "Total Current Liabilities"], 0)
    cl1  = _col_at(bs,  ["Current Liabilities", "Total Current Liabilities"], 1)
    sh0  = _col_at(bs,  ["Ordinary Shares Number", "Share Issued", "Common Stock Shares Outstanding"], 0)
    sh1  = _col_at(bs,  ["Ordinary Shares Number", "Share Issued", "Common Stock Shares Outstanding"], 1)

    def tick(f: bool) -> str:
        return "✓" if f else "✗"

    if ta0 and ni0:
        roa0 = ni0 / ta0
        f = roa0 > 0; score += f
        signals["F1 ROA > 0"] = f"{tick(f)} ({roa0:.1%})"

    if ocf0:
        f = ocf0 > 0; score += f
        signals["F2 OCF > 0"] = f"{tick(f)} (${ocf0/1e9:.1f}B)"

    if ta0 and ta1 and ni0 and ni1:
        roa0, roa1 = ni0 / ta0, ni1 / ta1
        f = roa0 > roa1; score += f
        signals["F3 ΔROA > 0"] = f"{tick(f)} ({roa1:.1%} → {roa0:.1%})"

    if ocf0 and ni0 and ta0:
        accrual = (ni0 - ocf0) / ta0
        f = accrual < 0; score += f
        signals["F4 Low accruals"] = f"{tick(f)} ({accrual:.1%})"

    if ltd0 is not None and ltd1 is not None and ta0 and ta1:
        lev0, lev1 = ltd0 / ta0, ltd1 / ta1
        f = lev0 < lev1; score += f
        signals["F5 Leverage ↓"] = f"{tick(f)} ({lev1:.1%} → {lev0:.1%})"

    if ca0 and cl0 and ca1 and cl1:
        cr0, cr1 = ca0 / cl0, ca1 / cl1
        f = cr0 > cr1; score += f
        signals["F6 Current ratio ↑"] = f"{tick(f)} ({cr1:.2f} → {cr0:.2f})"

    if sh0 and sh1:
        dilution = (sh0 - sh1) / sh1
        f = sh0 <= sh1 * 1.02; score += f
        signals["F7 No dilution"] = f"{tick(f)} ({dilution:+.1%} shares)"

    if gp0 and gp1 and rev0 and rev1 and rev0 > 0 and rev1 > 0:
        gm0, gm1 = gp0 / rev0, gp1 / rev1
        f = gm0 > gm1; score += f
        signals["F8 Gross margin ↑"] = f"{tick(f)} ({gm1:.1%} → {gm0:.1%})"

    if rev0 and rev1 and ta0 and ta1:
        at0, at1 = rev0 / ta0, rev1 / ta1
        f = at0 > at1; score += f
        signals["F9 Asset turnover ↑"] = f"{tick(f)} ({at1:.2f}x → {at0:.2f}x)"

    return {"score": score, "max": 9, "signals": signals}


def compute_quality_metrics(data: dict, w_rate: float) -> dict:
    metrics: dict = {}
    inc = data.get("income_stmt_df")
    bs  = data.get("balance_sheet_df")

    # ROIC
    if inc is not None and bs is not None:
        ebit = _col_at(inc, ["EBIT", "Operating Income"], 0)
        ta   = _col_at(bs,  ["Total Assets"], 0)
        cl   = _col_at(bs,  ["Current Liabilities", "Total Current Liabilities"], 0)
        if ebit and ta and cl and (ta - cl) > 0:
            roic = ebit * (1 - CORPORATE_TAX_RATE) / (ta - cl)
            metrics["roic"]       = roic
            metrics["roic_spread"] = roic - w_rate

    # Gross margin trend (up to 4 years, oldest→newest)
    if inc is not None:
        margins = []
        for yi in range(3, -1, -1):
            gp  = _col_at(inc, ["Gross Profit"], yi)
            rev = _col_at(inc, ["Total Revenue", "Revenue"], yi)
            if gp is not None and rev and rev > 0:
                margins.append(gp / rev)
        if len(margins) >= 2:
            metrics["gross_margin_latest"] = margins[-1]
            metrics["gross_margin_trend"]  = margins[-1] - margins[0]

    # Piotroski
    p = _piotroski(data)
    if p:
        metrics["piotroski"] = p

    if data.get("pct_institutional") is not None:
        metrics["pct_institutional"] = data["pct_institutional"]
    if data.get("pct_insider") is not None:
        metrics["pct_insider"] = data["pct_insider"]

    return metrics


# ═══════════════════════════════════════════════════════════════════════════════
#  OUTPUT HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def _pct_color(pct: float) -> str:
    if pct > 5:  return "green"
    if pct < -5: return "red"
    return "yellow"


def _confidence(result: dict, data: dict) -> str:
    if result["value"] is None:
        return "[dim]—[/]"
    m = result["method"]
    if m == "DCF":
        cf = data.get("cashflow_df")
        if cf is None:
            return "[red]LOW[/]"
        for label in ("Free Cash Flow", "Operating Cash Flow"):
            if label in cf.index:
                pos = sum(1 for v in cf.loc[label].dropna() if float(v) > 0)
                if pos >= 4: return "[green]HIGH[/]"
                if pos >= 2: return "[yellow]MED[/]"
                return "[red]LOW[/]"
        return "[red]LOW[/]"
    if m == "Comps":
        n = len(result.get("component_values", {}))
        if n >= 4: return "[green]HIGH[/]"
        if n >= 2: return "[yellow]MED[/]"
        return "[red]LOW[/]"
    if m == "Asset-Based":
        return "[yellow]MED[/]" if data.get("balance_sheet_df") is not None else "[red]LOW[/]"
    if m == "DDM":
        divs = data.get("dividends")
        if divs is not None and len(divs) >= 20: return "[green]HIGH[/]"
        if divs is not None and len(divs) >= 8:  return "[yellow]MED[/]"
        return "[red]LOW[/]"
    if m == "Analyst":
        c = data.get("analyst_count", 0)
        if c >= 10: return "[green]HIGH[/]"
        if c >= 4:  return "[yellow]MED[/]"
        return "[red]LOW[/]"
    return "[yellow]MED[/]"


def _bar(val: float | None, max_val: float, width: int = 16) -> str:
    if val is None or val <= 0 or max_val <= 0:
        return "[dim]" + "─" * width + "[/]"
    filled = min(int(round(val / max_val * width)), width)
    return "[cyan]" + "█" * filled + "[/][dim]" + "░" * (width - filled) + "[/]"


def _weighted_avg(results: list[dict], weights: dict[str, float]) -> float | None:
    valid = [(r["method"], r["value"]) for r in results if r["value"] and r["value"] > 0]
    if not valid:
        return None
    total_w = sum(weights.get(m, 1.0) for m, _ in valid)
    if total_w <= 0:
        return None
    return sum(weights.get(m, 1.0) * v for m, v in valid) / total_w


# ═══════════════════════════════════════════════════════════════════════════════
#  PRINT REPORT
# ═══════════════════════════════════════════════════════════════════════════════

def print_report(
    data: dict, results: list[dict], rf: float,
    weights: dict[str, float], args: argparse.Namespace,
) -> None:
    price = data["price"]

    console.print()
    console.print(Panel(
        f"[bold cyan]{data['name']}[/]  ([yellow]{data['ticker']}[/])\n"
        f"Current price: [bold green]${price:.2f}[/]   "
        f"Sector: [dim]{data['sector']}[/]   "
        f"Risk-free rate: [dim]{rf:.2%}[/]",
        title="[bold]Intrinsic Value Analysis[/]",
        border_style="blue",
        padding=(0, 2),
    ))

    # ── Results table ─────────────────────────────────────────────────────────
    max_val = max((r["value"] for r in results if r["value"] and r["value"] > 0), default=1.0)

    tbl = Table(title="Valuation Results", box=box.ROUNDED,
                header_style="bold magenta", show_lines=True)
    tbl.add_column("Method",          style="cyan",   min_width=12)
    tbl.add_column("Fair Value",      justify="right", style="bold", min_width=10)
    tbl.add_column("Confidence",      justify="center", min_width=10)
    tbl.add_column("vs. Market",      justify="right",  min_width=10)
    tbl.add_column("Value Bar",       min_width=18)
    tbl.add_column("Key Assumptions", style="dim")

    for r in results:
        val  = r["value"]
        conf = _confidence(r, data)
        if val is None or val <= 0:
            note = "; ".join(r["warnings"]) if r["warnings"] else "N/A"
            tbl.add_row(r["method"], "[dim]N/A[/]", conf, "[dim]—[/]",
                        "[dim]" + "─" * 16 + "[/]", note[:80])
            continue
        pct  = (val - price) / price * 100
        col  = _pct_color(pct)
        items = [(k, v) for k, v in r["assumptions"].items()
                 if k not in ("Source", "Sector", "Projection years")]
        summary = "  |  ".join(f"{k}: {v}" for k, v in items[:3])
        tbl.add_row(r["method"], f"${val:.2f}", conf,
                    f"[{col}]{pct:+.1f}%[/]", _bar(val, max_val), summary)

    console.print(tbl)

    # ── DCF sensitivity table ─────────────────────────────────────────────────
    if not args.no_sensitivity:
        dcf_res = next((r for r in results if r["method"] == "DCF" and r["value"]), None)
        if dcf_res:
            sg = dcf_res.get("_growth", 0.05)
            sd = dcf_res.get("_disc",   0.09)
            sens = dcf_sensitivity(data, sg, sd, args.years)
            if not sens.empty:
                stbl = Table(
                    title="DCF Sensitivity  (fair value per share)",
                    box=box.ROUNDED, header_style="bold magenta", show_lines=True,
                    caption="Rows = FCF growth, Cols = WACC  |  [green]green[/] > mkt price, [red]red[/] < mkt price",
                )
                stbl.add_column(sens.index.name or "Growth \\ WACC", style="bold", min_width=16)
                for c in sens.columns:
                    stbl.add_column(c, justify="right", min_width=8)
                mid_g, mid_w = sens.index[len(sens)//2], sens.columns[len(sens.columns)//2]
                for idx, row in sens.iterrows():
                    cells = [str(idx)]
                    for col_name, v in row.items():
                        is_center = (idx == mid_g and col_name == mid_w)
                        if v is None or (isinstance(v, float) and math.isnan(v)) or v <= 0:
                            cells.append("[dim]—[/]")
                        else:
                            pct = (v - price) / price * 100
                            c = _pct_color(pct)
                            txt = f"[{c}]${v:.0f}[/]"
                            cells.append(f"[underline]{txt}[/underline]" if is_center else txt)
                    stbl.add_row(*cells)
                console.print()
                console.print(stbl)

    # ── Detailed assumptions ──────────────────────────────────────────────────
    for r in results:
        if not r.get("assumptions"):
            continue
        lines = "\n".join(
            f"  [dim]{k}:[/]  {v}" for k, v in r["assumptions"].items()
            if not k.startswith("_")
        )
        console.print(Panel(lines,
                            title=f"[bold]{r['method']} — Assumptions[/]",
                            border_style="dim", padding=(0, 1)))

    # ── Quality metrics ───────────────────────────────────────────────────────
    if not args.no_quality:
        w_rate = next(
            (r.get("_disc", 0.09) for r in results if r["method"] == "DCF" and r.get("_disc")),
            calc_wacc(data, rf),
        )
        metrics = compute_quality_metrics(data, w_rate)
        if metrics:
            lines = []
            if "roic" in metrics:
                roic = metrics["roic"]; spread = metrics["roic_spread"]
                c = "green" if spread > 0 else "red"
                desc = "value creation" if spread > 0 else "value destruction"
                lines.append(f"  [dim]ROIC:[/]  [{c}]{roic:.1%}[/]  "
                             f"(WACC spread: [{c}]{spread:+.1%}[/] — {desc})")
            if "gross_margin_latest" in metrics:
                gm = metrics["gross_margin_latest"]; trend = metrics["gross_margin_trend"]
                sym = "↑" if trend > 0.005 else ("↓" if trend < -0.005 else "→")
                c   = "green" if trend > 0.005 else ("red" if trend < -0.005 else "yellow")
                lines.append(f"  [dim]Gross margin:[/]  {gm:.1%}  [{c}]{sym} {trend:+.1%} trend[/]")
            if "piotroski" in metrics:
                p = metrics["piotroski"]; s = p["score"]
                c, label = ("green","strong") if s >= 7 else (("yellow","neutral") if s >= 5 else ("red","weak"))
                lines.append(f"  [dim]Piotroski F-Score:[/]  [{c}]{s}/9 ({label})[/]")
                for sig, val in p["signals"].items():
                    lines.append(f"    [dim]{sig}:[/]  {val}")
            if "pct_institutional" in metrics:
                lines.append(f"  [dim]Institutional ownership:[/]  {metrics['pct_institutional']:.1%}")
            if "pct_insider" in metrics:
                lines.append(f"  [dim]Insider ownership:[/]  {metrics['pct_insider']:.1%}")
            if lines:
                console.print()
                console.print(Panel("\n".join(lines), title="[bold]Quality Metrics[/]",
                                    border_style="blue", padding=(0, 1)))

    # ── Summary ───────────────────────────────────────────────────────────────
    valid = [r["value"] for r in results if r["value"] and r["value"] > 0]
    if valid:
        simple_avg = float(np.mean(valid))
        w_avg      = _weighted_avg(results, weights)
        low, high  = simple_avg * (1 - FAIR_VALUE_BAND), simple_avg * (1 + FAIR_VALUE_BAND)

        stbl = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2))
        stbl.add_column("Label", style="bold")
        stbl.add_column("Value", style="cyan")
        stbl.add_row("Methods used",                        str(len(valid)))
        stbl.add_row("Simple average",                      f"${simple_avg:.2f}")
        if w_avg is not None:
            stbl.add_row("Weighted average (DCF↑ Asset↓)", f"${w_avg:.2f}")
        stbl.add_row(f"Fair value range (±{FAIR_VALUE_BAND:.0%})", f"${low:.2f} – ${high:.2f}")
        stbl.add_row("Current market price",                f"${price:.2f}")
        console.print()
        console.print(Panel(stbl, title="[bold]Summary[/]", border_style="green"))

        if price < low:
            margin  = (low / price - 1) * 100
            verdict = f"[bold green]UNDERVALUED[/] — stock trades {margin:.1f}% below the fair value floor (${low:.2f})"
        elif price > high:
            premium = (price / high - 1) * 100
            verdict = f"[bold red]OVERVALUED[/] — stock trades {premium:.1f}% above the fair value ceiling (${high:.2f})"
        else:
            verdict = (f"[bold yellow]FAIRLY VALUED[/] — market price is within the estimated "
                       f"range (${low:.2f} – ${high:.2f})")
        console.print(Panel(verdict, title="[bold]Verdict[/]", border_style="cyan"))
    else:
        console.print(Panel("[red]Not enough valid results to produce a fair value range.[/]",
                            title="[bold]Summary[/]", border_style="red"))

    # ── Warnings ─────────────────────────────────────────────────────────────
    all_warnings = data.get("warnings", []) + [w for r in results for w in r.get("warnings", [])]
    if all_warnings:
        warn_lines = "\n".join(f"  [yellow]⚠[/]  {w}" for w in all_warnings)
        console.print(Panel(warn_lines, title="[bold yellow]Warnings[/]", border_style="yellow"))


def print_batch_comparison(batch: list[dict]) -> None:
    tbl = Table(
        title="Batch Comparison",
        box=box.ROUNDED, header_style="bold magenta", show_lines=True,
        caption="Values are fair-value estimates per share. Color = direction vs. current price.",
    )
    tbl.add_column("Ticker",     style="cyan", min_width=7)
    tbl.add_column("Price",      justify="right", min_width=8)
    for m in ("DCF", "Comps", "Asset-Based", "DDM", "Analyst"):
        tbl.add_column(m, justify="right", min_width=9)
    tbl.add_column("Avg",        justify="right", min_width=8)
    tbl.add_column("Verdict",    min_width=12)

    for item in batch:
        d, res = item["data"], item["results"]
        price = d["price"] or 0

        def fmt(method: str) -> str:
            for r in res:
                if r["method"] == method and r["value"] and r["value"] > 0:
                    pct = (r["value"] - price) / price * 100 if price else 0
                    c = _pct_color(pct)
                    return f"[{c}]${r['value']:.0f}[/]"
            return "[dim]—[/]"

        vals = [r["value"] for r in res if r["value"] and r["value"] > 0]
        avg  = float(np.mean(vals)) if vals else None
        if avg and price:
            low, high = avg * (1 - FAIR_VALUE_BAND), avg * (1 + FAIR_VALUE_BAND)
            if   price < low:  verdict = "[green]UNDER[/]"
            elif price > high: verdict = "[red]OVER[/]"
            else:              verdict = "[yellow]FAIR[/]"
            avg_str = f"${avg:.0f}"
        else:
            verdict, avg_str = "[dim]—[/]", "—"

        tbl.add_row(
            d["ticker"], f"${price:.2f}",
            fmt("DCF"), fmt("Comps"), fmt("Asset-Based"), fmt("DDM"), fmt("Analyst"),
            avg_str, verdict,
        )
    console.print()
    console.print(tbl)


# ═══════════════════════════════════════════════════════════════════════════════
#  EXPORT
# ═══════════════════════════════════════════════════════════════════════════════

def export_json(batch: list[dict]) -> str:
    out = []
    for item in batch:
        d = item["data"]
        entry = {
            "ticker":   d["ticker"],
            "name":     d["name"],
            "price":    d["price"],
            "sector":   d["sector"],
            "methods":  {},
            "warnings": d.get("warnings", []),
        }
        for r in item["results"]:
            entry["methods"][r["method"]] = {
                "value":       r["value"],
                "assumptions": {k: v for k, v in r.get("assumptions", {}).items()
                                if not k.startswith("_")},
                "warnings":    r.get("warnings", []),
            }
        out.append(entry)
    return json.dumps(out, indent=2, default=str)


def export_csv(batch: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    methods = ["DCF", "Comps", "Asset-Based", "DDM", "Analyst"]
    writer.writerow(["Ticker", "Name", "Price", "Sector"] + methods + ["SimpleAverage"])
    for item in batch:
        d = item["data"]
        row: list = [d["ticker"], d["name"], d["price"], d["sector"]]
        vals = []
        for m in methods:
            v = next((r["value"] for r in item["results"] if r["method"] == m), None)
            row.append(f"{v:.4f}" if v else "")
            if v:
                vals.append(v)
        row.append(f"{np.mean(vals):.4f}" if vals else "")
        writer.writerow(row)
    return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ═══════════════════════════════════════════════════════════════════════════════

def run_ticker(ticker: str, args: argparse.Namespace, rf: float) -> dict | None:
    if not args.no_cache:
        cached = load_from_cache(ticker)
        if cached:
            console.print(f"  [dim](using cached data from today)[/]")
            data = cached
        else:
            with console.status(f"[cyan]Fetching data for {ticker}…"):
                data = get_financial_data(ticker)
            save_to_cache(ticker, data)
    else:
        with console.status(f"[cyan]Fetching data for {ticker}…"):
            data = get_financial_data(ticker)

    if not data["price"]:
        console.print(f"[red]No price data for {ticker} — skipping.[/]")
        return None

    results = [
        dcf_valuation(data, rf,
                      override_growth=args.growth,
                      override_wacc=args.wacc,
                      years=args.years),
        comps_valuation(data),
        asset_based_valuation(data),
        ddm_valuation(data, rf),
        analyst_valuation(data),
    ]
    return {"data": data, "results": results}


def main() -> None:
    args    = parse_args()
    weights = _parse_weights(args.weights)

    console.print(Panel(
        "[bold]Stock Intrinsic Value Calculator[/]\n"
        "[dim]Methods: DCF · Comps · Asset-Based · DDM · Analyst Consensus[/]",
        border_style="cyan",
        padding=(0, 2),
    ))

    queries = args.tickers
    if not queries:
        q = console.input("\n[bold cyan]Enter company name or ticker:[/] ").strip()
        if not q:
            console.print("[red]No input provided. Exiting.[/]")
            sys.exit(1)
        queries = [q]

    tickers: list[str] = []
    for q in queries:
        with console.status(f"[cyan]Resolving '{q}'…"):
            t = resolve_ticker(q)
        if not t:
            console.print(f"[red]Could not resolve '{q}' — skipped.[/]")
        else:
            console.print(f"[green]✔[/] [bold]{q}[/] → [bold]{t}[/]")
            tickers.append(t)

    if not tickers:
        sys.exit(1)

    with console.status("[cyan]Fetching risk-free rate…"):
        rf = fetch_risk_free_rate()
    console.print(f"[green]✔[/] Risk-free rate: [bold]{rf:.2%}[/]")

    batch: list[dict] = []
    for ticker in tickers:
        item = run_ticker(ticker, args, rf)
        if item:
            batch.append(item)

    if not batch:
        console.print("[red]No valid results.[/]")
        sys.exit(1)

    if args.json:
        print(export_json(batch))
        return

    if args.csv:
        print(export_csv(batch))
        return

    is_batch = len(batch) > 1

    if not (is_batch and args.summary_only):
        for item in batch:
            print_report(item["data"], item["results"], rf, weights, args)

    if is_batch:
        print_batch_comparison(batch)


if __name__ == "__main__":
    main()
