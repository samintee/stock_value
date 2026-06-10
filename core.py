"""
Stock Intrinsic Value Calculator — Core Library
Shared data fetching and valuation logic used by both the CLI (valuation.py)
and the GUI (app.py). Contains no CLI/console/UI-specific code.
"""

import csv
import io
import json
import math
import os
import time
import warnings
from datetime import date
from pathlib import Path

warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
import yfinance as yf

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

RF_FALLBACK   = 0.045
BETA_FALLBACK = 1.0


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
    return RF_FALLBACK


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
#  MANUAL DATA ENTRY
# ═══════════════════════════════════════════════════════════════════════════════

def blank_manual_data() -> dict:
    """A data dict with every key the valuation methods expect, defaulted to
    None/empty so it can be filled in piecemeal from a manual-entry form."""
    return {
        "ticker": "MANUAL",
        "name": "Manual Entry",
        "sector": "default",
        "price": None,
        "shares": None,
        "mktcap": None,
        "beta": BETA_FALLBACK,
        "eps": None,
        "feps": None,
        "revenue": None,
        "ebitda": None,
        "bvps": None,
        "tangible_bvps": None,
        "total_debt": 0.0,
        "cash": 0.0,
        "div_rate": 0.0,
        "manual_div_growth": None,
        "manual_fcf": None,
        "custom_medians": None,
        "analyst_mean": None,
        "analyst_high": None,
        "analyst_low": None,
        "analyst_count": 0,
        "analyst_rating": None,
        "pct_institutional": None,
        "pct_insider": None,
        "cashflow_df": None,
        "income_stmt_df": None,
        "balance_sheet_df": None,
        "dividends": None,
        "warnings": [],
    }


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
    if data.get("manual_fcf") is not None:
        return float(data["manual_fcf"]), [float(data["manual_fcf"])]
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
    medians = data.get("custom_medians") or SECTOR_MEDIANS.get(sector, SECTOR_MEDIANS["default"])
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
        "Source": "Custom multiples" if data.get("custom_medians") else "Hardcoded sector median multiples",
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

    if tangible_equity is None and data.get("tangible_bvps"):
        tangible_equity = data["tangible_bvps"] * shares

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
    if data.get("manual_div_growth") is not None:
        div_growth = float(data["manual_div_growth"])
    else:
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
        "Dividend growth rate (g)":      f"{div_growth:.2%}" + (" [manual]" if data.get("manual_div_growth") is not None else ""),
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
#  AGGREGATION
# ═══════════════════════════════════════════════════════════════════════════════

def run_all_methods(
    data: dict, rf: float,
    override_growth: float | None = None,
    override_wacc: float | None = None,
    years: int = DCF_YEARS,
) -> list[dict]:
    """Run all five valuation methods against a (fetched or manual) data dict."""
    return [
        dcf_valuation(data, rf, override_growth=override_growth, override_wacc=override_wacc, years=years),
        comps_valuation(data),
        asset_based_valuation(data),
        ddm_valuation(data, rf),
        analyst_valuation(data),
    ]


def weighted_avg(results: list[dict], weights: dict[str, float]) -> float | None:
    valid = [(r["method"], r["value"]) for r in results if r["value"] and r["value"] > 0]
    if not valid:
        return None
    total_w = sum(weights.get(m, 1.0) for m, _ in valid)
    if total_w <= 0:
        return None
    return sum(weights.get(m, 1.0) * v for m, v in valid) / total_w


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
