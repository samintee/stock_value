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
from datetime import date, datetime
from pathlib import Path
from typing import NotRequired, TypedDict

import numpy as np
import pandas as pd

# yfinance is noisy on import and during fetches (urllib3/pandas chatter that the
# caller can do nothing about). Suppress only that, and only here — a blanket
# filterwarnings("ignore") at module scope hides real deprecations from every
# program that imports this module, which is how the pandas 3 `errors="ignore"`
# removal below went unnoticed until the cache had been silently dead for a while.
with warnings.catch_warnings():
    warnings.simplefilter("ignore")
    import yfinance as yf

CACHE_DIR = Path.home() / ".stock_value_cache"
CACHE_TTL = 86_400  # 24 hours

# Built-in sector median multiples. SECTOR_MEDIANS_AS_OF is the vintage of this
# table; override at runtime via $STOCK_VALUE_SECTOR_MEDIANS (JSON path) — see
# load_sector_medians(). Keys per sector: pe, fpe, ev_ebitda, ps, pb.
SECTOR_MEDIANS_AS_OF = "2025-01"
_BUILTIN_SECTOR_MEDIANS: dict[str, dict[str, float]] = {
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

# Default method weights (renormalised across whichever methods produce valid results).
# Analyst defaults to 0: consensus targets are street opinion, not an independent
# model — still computed and shown, but excluded from the fair-value center unless
# the user raises the weight (--weights / GUI slider).
DEFAULT_WEIGHTS = {"DCF": 0.35, "Comps": 0.25, "Asset-Based": 0.15, "DDM": 0.15, "Analyst": 0.0}

# Equity risk premium. Override with $STOCK_VALUE_ERP (e.g. "0.0423" for Damodaran).
_DEFAULT_ERP = 0.05
def _erp_from_env() -> float:
    raw = os.environ.get("STOCK_VALUE_ERP")
    if not raw:
        return _DEFAULT_ERP
    try:
        v = float(raw)
        return v if v > 0 else _DEFAULT_ERP
    except ValueError:
        return _DEFAULT_ERP

MARKET_RISK_PREMIUM  = _erp_from_env()
TERMINAL_GROWTH_RATE = 0.025
# Fallback when interest expense ÷ debt cannot be computed from the statements.
COST_OF_DEBT_FALLBACK = 0.05
COST_OF_DEBT         = COST_OF_DEBT_FALLBACK  # alias kept for USER_GUIDE / importers
CORPORATE_TAX_RATE   = 0.21
DCF_YEARS            = 10
# Bound measured kd so a one-off refinancing year cannot nuke WACC.
COST_OF_DEBT_MIN     = 0.01
COST_OF_DEBT_MAX     = 0.20

# Fair-value band. FAIR_VALUE_BAND is the *minimum* half-width; when the surviving
# methods disagree the band widens toward FAIR_VALUE_BAND_MAX in proportion to that
# disagreement, so "the methods span 3×" no longer reports the same ±15% confidence
# as "the methods agree within 2%".
FAIR_VALUE_BAND      = 0.15
FAIR_VALUE_BAND_MAX  = 0.40

# A method whose estimate is more than OUTLIER_RATIO× away from the median of the
# other methods is treated as structurally inapplicable to this company rather than
# as a valid opinion, and is excluded from the central estimate (it is still shown).
# This is what stops a $4.50 book value on an asset-light company from dragging the
# average of $186/$138 estimates down far enough to flip the verdict.
OUTLIER_RATIO             = 2.5
MIN_METHODS_FOR_OUTLIERS  = 3

# Warn when this much of the DCF value comes from the terminal value: past this
# point the "10-year projection" is mostly a perpetuity in disguise.
TERMINAL_SHARE_WARN = 0.75

RF_FALLBACK   = 0.045
BETA_FALLBACK = 1.0
CAGR_FALLBACK = 0.05


def load_sector_medians(
    path: str | Path | None = None,
) -> tuple[dict[str, dict[str, float]], str]:
    """Return (sector→multiples, source label).

    Loads from ``path``, or ``$STOCK_VALUE_SECTOR_MEDIANS``, else the built-in
    table. JSON shape: ``{"as_of": "YYYY-MM", "sectors": {"Technology": {"pe": …}, …}}``
    or a bare ``{"Technology": {"pe": …}, …}`` object. Unknown sectors are merged
    over the builtins so a partial refresh still has a ``default`` entry.
    """
    p = Path(path) if path else None
    if p is None:
        env = os.environ.get("STOCK_VALUE_SECTOR_MEDIANS")
        if env:
            p = Path(env)
    merged = {k: dict(v) for k, v in _BUILTIN_SECTOR_MEDIANS.items()}
    if p is None or not p.is_file():
        return merged, f"builtin ({SECTOR_MEDIANS_AS_OF})"
    try:
        raw = json.loads(p.read_text())
    except Exception as exc:
        warnings.warn(f"Could not read sector medians from {p}: {exc}", RuntimeWarning)
        return merged, f"builtin ({SECTOR_MEDIANS_AS_OF})"
    as_of = raw.get("as_of") if isinstance(raw, dict) else None
    sectors = raw.get("sectors") if isinstance(raw, dict) and "sectors" in raw else raw
    if not isinstance(sectors, dict):
        warnings.warn(f"Sector medians file {p} has unexpected shape", RuntimeWarning)
        return merged, f"builtin ({SECTOR_MEDIANS_AS_OF})"
    for name, mults in sectors.items():
        if isinstance(mults, dict):
            base = merged.get(name, dict(merged["default"]))
            for k in ("pe", "fpe", "ev_ebitda", "ps", "pb"):
                if k in mults and mults[k] is not None:
                    try:
                        base[k] = float(mults[k])
                    except (TypeError, ValueError):
                        pass
            merged[name] = base
    label = f"file:{p.name}" + (f" ({as_of})" if as_of else "")
    return merged, label


SECTOR_MEDIANS, SECTOR_MEDIANS_SOURCE = load_sector_medians()


class FinancialData(TypedDict):
    """Central data-dict contract shared by fetch, manual entry, and all methods."""
    ticker: str
    name: str
    sector: str
    currency: str | None
    financial_currency: str | None
    price: float | None
    shares: float | None
    mktcap: float | None
    beta: float
    eps: float | None
    feps: float | None
    revenue: float | None
    ebitda: float | None
    bvps: float | None
    tangible_bvps: float | None
    pe: float | None
    ev_ebitda: float | None
    ps: float | None
    pb: float | None
    ev: float | None
    current_ratio: float | None
    total_debt: float
    cash: float
    div_rate: float
    manual_div_growth: float | None
    manual_fcf: float | None
    custom_medians: dict[str, float] | None
    analyst_mean: float | None
    analyst_high: float | None
    analyst_low: float | None
    analyst_count: int
    analyst_rating: float | None
    pct_institutional: float | None
    pct_insider: float | None
    cashflow_df: object | None
    income_stmt_df: object | None
    balance_sheet_df: object | None
    dividends: object | None
    warnings: list[str]
    fx_rate: NotRequired[float | None]
    fx_converted: NotRequired[bool]
    cost_of_debt: NotRequired[float | None]
    cost_of_debt_source: NotRequired[str | None]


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
        # errors="coerce", not "ignore": the latter was removed in pandas 3.0 and
        # raises. Financial-statement cells are numeric-or-missing, so coercing an
        # unparseable cell to NaN matches what every consumer already expects.
        df[col] = pd.to_numeric(df[col], errors="coerce")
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
    except Exception as exc:
        # A cache miss must never be fatal, but it must not be *invisible* either:
        # a systematically unreadable cache (e.g. a breaking pandas change) looks
        # exactly like a cold cache and silently re-fetches on every single run.
        warnings.warn(f"Discarding unreadable cache file {p.name}: {exc}", RuntimeWarning)
        try:
            p.unlink()          # corrupt entry — drop it so the next run self-heals
        except OSError:
            pass
        return None


def _prune_cache(ticker: str, keep: Path) -> None:
    """Delete this ticker's cache files from other dates.

    Entries are keyed {TICKER}_{DATE}.json, so yesterday's file is never read
    again — without this it would sit on disk forever.
    """
    try:
        for old in CACHE_DIR.glob(f"{ticker}_*.json"):
            if old != keep:
                old.unlink()
    except OSError:
        pass


def save_to_cache(ticker: str, data: dict) -> None:
    try:
        p = _cache_path(ticker)
        p.write_text(json.dumps(_serialize_data(data), indent=2, default=str))
        _prune_cache(ticker, keep=p)
    except Exception:
        pass


# ═══════════════════════════════════════════════════════════════════════════════
#  DATA FETCHING
# ═══════════════════════════════════════════════════════════════════════════════

_TICKER_CACHE: dict[str, "yf.Ticker"] = {}


def _ticker(symbol: str) -> "yf.Ticker":
    """Shared yf.Ticker per symbol for this process.

    yfinance memoises .info on the instance, so reusing it means resolve_ticker()
    and get_financial_data() cost one HTTP round trip between them instead of two.
    """
    key = symbol.upper()
    if key not in _TICKER_CACHE:
        _TICKER_CACHE[key] = yf.Ticker(key)
    return _TICKER_CACHE[key]


def resolve_ticker(query: str) -> str | None:
    t = _ticker(query.upper())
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


def _first(df: pd.DataFrame, labels: list[str]) -> float | None:
    """Row value from the most-recent column.

    Delegates to _col_at so both helpers agree on which column is "most recent".
    This used to read df.iloc[:, 0], trusting yfinance's column order; whenever
    that order was ascending it silently returned the *oldest* balance sheet.
    """
    return _col_at(df, labels, 0)


def _warn_currency_mismatch(data: dict) -> None:
    """Append a warning when the share price and the financial statements are
    denominated in different currencies *and* FX conversion did not run.

    Prefer ``_convert_financials_to_quote_currency`` — this is the fallback path
    when no FX rate is available.
    """
    quote, filing = data.get("currency"), data.get("financial_currency")
    if quote and filing and quote != filing and not data.get("fx_converted"):
        data["warnings"].append(
            f"Price is quoted in {quote} but financials are reported in {filing}. "
            f"Could not fetch an FX rate — DCF, Comps (P/S, EV/EBITDA) and Asset-Based "
            f"values remain in {filing} and are NOT comparable to the {quote} price. "
            "Treat this valuation as unreliable."
        )


def fetch_fx_rate(from_ccy: str, to_ccy: str) -> float | None:
    """Units of ``to_ccy`` per 1 unit of ``from_ccy`` (Yahoo ``FROMTO=X`` convention)."""
    if not from_ccy or not to_ccy:
        return None
    a, b = from_ccy.upper(), to_ccy.upper()
    if a == b:
        return 1.0

    def _spot(pair: str) -> float | None:
        try:
            info = _ticker(pair).info
            rate = info.get("regularMarketPrice") or info.get("previousClose")
            if rate and float(rate) > 0:
                return float(rate)
        except Exception:
            return None
        return None

    direct = _spot(f"{a}{b}=X")
    if direct:
        return direct
    inverse = _spot(f"{b}{a}=X")
    if inverse:
        return 1.0 / inverse
    return None


# Scalar fields that come from filings / info in reporting currency and feed
# per-share valuation math. Price, mktcap, analyst targets, and ratio multiples
# stay in quote currency. Dividends/div_rate are left alone — for ADRs Yahoo
# usually already quotes them in the trading currency.
_FX_SCALAR_KEYS = (
    "revenue", "ebitda", "total_debt", "cash", "eps", "feps", "bvps", "tangible_bvps",
)


def _scale_df(df: pd.DataFrame | None, rate: float) -> pd.DataFrame | None:
    if df is None or rate == 1.0:
        return df
    out = df.copy()
    for col in out.columns:
        out[col] = pd.to_numeric(out[col], errors="coerce") * rate
    return out


def _convert_financials_to_quote_currency(data: dict) -> None:
    """Multiply reporting-currency figures by FX so they match ``currency`` (quote).

    Mutates ``data`` in place. Sets ``fx_rate`` / ``fx_converted``. On failure,
    leaves figures untouched and lets ``_warn_currency_mismatch`` flag it.
    """
    quote, filing = data.get("currency"), data.get("financial_currency")
    data.setdefault("fx_rate", None)
    data.setdefault("fx_converted", False)
    if not quote or not filing or quote == filing:
        data["fx_converted"] = True  # nothing to do — currencies already align
        data["fx_rate"] = 1.0
        return

    rate = fetch_fx_rate(filing, quote)
    if rate is None or rate <= 0:
        return

    for key in _FX_SCALAR_KEYS:
        v = data.get(key)
        if v is not None:
            try:
                data[key] = float(v) * rate
            except (TypeError, ValueError):
                pass

    data["cashflow_df"] = _scale_df(data.get("cashflow_df"), rate)
    data["income_stmt_df"] = _scale_df(data.get("income_stmt_df"), rate)
    data["balance_sheet_df"] = _scale_df(data.get("balance_sheet_df"), rate)

    data["fx_rate"] = rate
    data["fx_converted"] = True
    data["warnings"].append(
        f"Converted financials from {filing} → {quote} at {rate:.4f} {quote}/{filing} "
        f"(Yahoo {filing}{quote}=X). Price, market cap, dividends and analyst targets "
        "were left in quote currency."
    )


def estimate_cost_of_debt(data: dict) -> tuple[float, str]:
    """Pre-tax cost of debt: interest expense ÷ total debt when both are available.

    Falls back to ``COST_OF_DEBT_FALLBACK`` (5%) when the statements don't support
    a measurement. Result is clipped to ``[COST_OF_DEBT_MIN, COST_OF_DEBT_MAX]``.
    """
    debt = data.get("total_debt") or 0.0
    if debt <= 0:
        return COST_OF_DEBT_FALLBACK, "fallback (no debt)"

    interest = None
    inc = data.get("income_stmt_df")
    if inc is not None:
        interest = _first(inc, [
            "Interest Expense",
            "Interest Expense Non Operating",
            "Interest Expense Net",
            "Net Interest Income",
        ])
        # Net Interest Income is typically negative for borrowers; take abs.
        if interest is not None:
            interest = abs(float(interest))

    if interest is None or interest <= 0:
        return COST_OF_DEBT_FALLBACK, "fallback (no interest expense)"

    kd = float(np.clip(interest / debt, COST_OF_DEBT_MIN, COST_OF_DEBT_MAX))
    return kd, "interest/debt"


def get_financial_data(ticker: str) -> dict:
    t    = _ticker(ticker)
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

    # Quote currency and reporting currency frequently differ for ADRs / foreign
    # issuers (e.g. SAP quotes USD, files EUR). Convert statement + filing scalars
    # into quote currency after the statements are loaded; warn if FX is missing.
    data["currency"]           = info.get("currency")
    data["financial_currency"] = info.get("financialCurrency")
    data["fx_rate"]            = None
    data["fx_converted"]       = False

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

    _convert_financials_to_quote_currency(data)
    _warn_currency_mismatch(data)

    kd, kd_src = estimate_cost_of_debt(data)
    data["cost_of_debt"] = kd
    data["cost_of_debt_source"] = kd_src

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
        "currency": None,
        "financial_currency": None,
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
        "pe": None,
        "ev_ebitda": None,
        "ps": None,
        "pb": None,
        "ev": None,
        "current_ratio": None,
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
        "fx_rate": None,
        "fx_converted": False,
        "cost_of_debt": None,
        "cost_of_debt_source": None,
    }


# ═══════════════════════════════════════════════════════════════════════════════
#  SHARED HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def safe_cagr_flagged(values: list[float], cap: float = 0.30) -> tuple[float, bool]:
    """(growth rate, is_fallback).

    ``is_fallback`` is True when there was not enough usable history to derive a
    rate at all and CAGR_FALLBACK was substituted. Callers surface that as a
    warning — an assumed 5% must not look like a measured 5%.
    """
    clean = [v for v in values if v is not None and not math.isnan(v)]
    if len(clean) < 2:
        return CAGR_FALLBACK, True
    start, end, n = clean[0], clean[-1], len(clean) - 1
    if start > 0 and end > 0:
        return float(np.clip((end / start) ** (1 / n) - 1, -0.20, cap)), False
    yoy = [
        (clean[i] - clean[i - 1]) / clean[i - 1]
        for i in range(1, len(clean))
        if clean[i - 1] > 0
    ]
    if not yoy:
        return CAGR_FALLBACK, True
    return float(np.clip(np.mean(yoy), -0.20, cap)), False


def safe_cagr(values: list[float], cap: float = 0.30) -> float:
    return safe_cagr_flagged(values, cap)[0]


def capm_cost_of_equity(beta: float, rf: float) -> float:
    return rf + beta * MARKET_RISK_PREMIUM


def calc_wacc(data: dict, rf: float) -> float:
    ke    = capm_cost_of_equity(data["beta"], rf)
    debt  = data["total_debt"]
    mcap  = data["mktcap"] or ((data["price"] or 0) * (data["shares"] or 0))
    total = mcap + debt
    if total <= 0 or debt <= 0:
        return max(ke, 0.06)
    if data.get("cost_of_debt") is not None:
        kd = float(data["cost_of_debt"])
    else:
        kd, src = estimate_cost_of_debt(data)
        data["cost_of_debt"] = kd
        data["cost_of_debt_source"] = src
    kd_after_tax = kd * (1 - CORPORATE_TAX_RATE)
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


def growth_path(growth: float, years: int) -> list[float]:
    """Per-year growth rates, fading linearly from ``growth`` to TERMINAL_GROWTH_RATE.

    A flat rate for the whole horizon followed by an abrupt drop to perpetual growth
    implies a company growing at (say) 25% in year 10 and 2.5% in year 11, which
    inflates the terminal value off an unreachable final-year cash flow. Fading the
    rate across the horizon is the standard treatment and removes the discontinuity:
    year 1 grows at ``growth``, the final year grows at TERMINAL_GROWTH_RATE.
    """
    if years <= 1:
        return [growth]
    step = (TERMINAL_GROWTH_RATE - growth) / (years - 1)
    return [growth + step * i for i in range(years)]


def _dcf_components(
    base_fcf: float, growth: float, disc: float, years: int, net_cash: float, shares: float
) -> dict:
    """One pass over the projection, returning every piece the callers need.

    Previously the projection was computed twice — once for the value, once again
    inline to fill in the assumptions dict — which meant the two could silently
    disagree if either copy was edited.
    """
    pv_fcfs, fcf = 0.0, base_fcf
    projected: list[float] = []
    for yr, g in enumerate(growth_path(growth, years), start=1):
        fcf *= (1 + g)
        projected.append(fcf)
        pv_fcfs += fcf / (1 + disc) ** yr
    terminal    = projected[-1] * (1 + TERMINAL_GROWTH_RATE) / (disc - TERMINAL_GROWTH_RATE)
    pv_terminal = terminal / (1 + disc) ** years
    enterprise  = pv_fcfs + pv_terminal
    return {
        "value_per_share": (enterprise + net_cash) / shares,
        "pv_fcfs":         pv_fcfs,
        "pv_terminal":     pv_terminal,
        "projected":       projected,
        "terminal_share":  (pv_terminal / enterprise) if enterprise > 0 else None,
    }


def _dcf_equity_per_share(
    base_fcf: float, growth: float, disc: float, years: int, net_cash: float, shares: float
) -> float:
    return _dcf_components(base_fcf, growth, disc, years, net_cash, shares)["value_per_share"]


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

    growth_is_fallback = False
    if override_growth is not None:
        growth = override_growth
    else:
        growth, growth_is_fallback = safe_cagr_flagged(fcf_series, cap=0.25)
        if growth_is_fallback:
            result["warnings"].append(
                f"Not enough FCF history to measure a growth rate — assumed "
                f"{CAGR_FALLBACK:.0%}. This is a placeholder, not a finding."
            )

    disc     = override_wacc if override_wacc is not None else calc_wacc(data, rf)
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

    comp = _dcf_components(base_fcf, growth, disc, years, net_cash, shares)
    val  = comp["value_per_share"]
    result["value"] = val if val > 0 else None
    if val <= 0:
        result["warnings"].append("DCF produced negative equity value — shown as N/A")

    tv_share = comp["terminal_share"]
    if tv_share is not None and tv_share > TERMINAL_SHARE_WARN:
        result["warnings"].append(
            f"{tv_share:.0%} of the DCF value comes from the terminal value — i.e. from "
            f"cash flows beyond year {years}, not from the projection itself. "
            "The estimate is really a bet on the perpetual growth and WACC assumptions."
        )

    # Raw internals (underscore-prefixed keys are ignored by all display/export-of-assumptions code)
    result["_growth"]       = growth
    result["_disc"]         = disc
    result["_base_fcf"]     = base_fcf
    result["_cost_equity"]  = cost_eq
    result["_net_cash"]     = net_cash
    result["_pv_fcfs"]      = comp["pv_fcfs"]
    result["_pv_terminal"]  = comp["pv_terminal"]
    result["_terminal_share"] = tv_share
    result["_years"]        = years
    result["_growth_fallback"] = growth_is_fallback
    result["_growth_override"] = override_growth is not None
    result["_wacc_override"]   = override_wacc is not None

    path = growth_path(growth, years)
    result["assumptions"] = {
        "Base FCF":              f"${base_fcf/1e9:.2f}B",
        "FCF growth rate":       f"{growth:.1%}" + (" [override]" if override_growth is not None else "")
                                                 + (" [assumed]" if growth_is_fallback else ""),
        "Growth path":           f"{path[0]:.1%} yr1 → {path[-1]:.1%} yr{years} (linear fade)",
        "WACC":                  f"{disc:.2%}" + (" [override]" if override_wacc is not None else ""),
        "Cost of equity (CAPM)": f"{cost_eq:.2%}",
        "Cost of debt (pre-tax)": f"{(data.get('cost_of_debt') if data.get('cost_of_debt') is not None else COST_OF_DEBT_FALLBACK):.2%}"
                                 + (f" [{data['cost_of_debt_source']}]" if data.get("cost_of_debt_source") else ""),
        "Risk-free rate":        f"{rf:.2%}",
        "Beta":                  f"{data['beta']:.2f}",
        "Terminal growth":       f"{TERMINAL_GROWTH_RATE:.1%}",
        "Projection years":      str(years),
        "PV of FCFs":            f"${comp['pv_fcfs']/1e9:.2f}B",
        "PV of terminal value":  f"${comp['pv_terminal']/1e9:.2f}B"
                                 + (f" ({tv_share:.0%} of value)" if tv_share is not None else ""),
        "Net cash adj.":         f"${net_cash/1e9:.2f}B",
    }
    return result


def _sensitivity_axis(base: float, offsets: list[float], floor: float) -> list[float]:
    """Five distinct axis values around ``base``, shifted (not clipped) to respect ``floor``.

    Clamping each value independently silently collapses the axis: a company with a
    −3.9% FCF CAGR and a 1% floor mapped all five growth offsets onto 1%, printing a
    5×5 grid of five identical rows — precisely when a declining-cash-flow business
    most needs its sensitivity examined. Shifting the whole window keeps the spacing.
    """
    lowest = base + offsets[0]
    shift  = max(0.0, floor - lowest)
    return [base + o + shift for o in offsets]


def dcf_sensitivity(data: dict, base_growth: float, base_disc: float, years: int) -> pd.DataFrame:
    """5×5 grid of DCF per-share values around base growth / WACC."""
    base_fcf, _ = _extract_fcf(data)
    shares = data["shares"]
    if base_fcf is None or not shares:
        return pd.DataFrame()

    net_cash = data["cash"] - data["total_debt"]
    g_offsets = [-0.04, -0.02, 0.0, +0.02, +0.04]
    w_offsets = [-0.02, -0.01, 0.0, +0.01, +0.02]
    growths = _sensitivity_axis(base_growth, g_offsets, floor=-0.20)
    waccs   = _sensitivity_axis(base_disc,   w_offsets, floor=TERMINAL_GROWTH_RATE + 0.01)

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

    # Collapse the five multiples into the four *independent* things they measure,
    # then take the median across those. Two reasons this beats a flat mean of all
    # five: trailing and forward P/E are the same earnings story told twice, so a
    # plain mean gives earnings 2 of 5 votes; and a median is not dragged by one
    # extreme multiple (typically P/S on a low-margin company).
    buckets = {
        "Earnings": [implied[k] for k in ("P/E (trailing)", "P/E (forward)") if k in implied],
        "EBITDA":   [implied[k] for k in ("EV/EBITDA",) if k in implied],
        "Sales":    [implied[k] for k in ("P/S",) if k in implied],
        "Book":     [implied[k] for k in ("P/B",) if k in implied],
    }
    bucket_vals = {k: float(np.mean(v)) for k, v in buckets.items() if v}

    result["value"] = float(np.median(list(bucket_vals.values())))
    result["component_values"] = implied
    result["_bucket_values"] = bucket_vals
    result["_medians"] = dict(medians)
    result["_custom_medians"] = data.get("custom_medians") is not None
    result["assumptions"] = {
        "Sector": sector,
        "Source": "Custom multiples" if data.get("custom_medians")
                  else f"Sector medians · {SECTOR_MEDIANS_SOURCE}",
        "Combination": "median across "
                       + ", ".join(bucket_vals) + " (trailing/forward P/E averaged first)",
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
    result["_book_equity"]     = book_equity
    result["_tangible_equity"] = tangible_equity if tangible_equity is not None else book_equity
    result["_bvps"]            = bvps
    result["_tbvps"]           = tbvps
    result["_total_assets"]    = total_assets
    result["_total_liabs"]     = total_liabs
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
    result["_d0"] = D0
    result["_d1"] = D1
    result["_g"]  = div_growth
    result["_r"]  = r
    result["_g_manual"] = data.get("manual_div_growth") is not None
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

    # Score against the signals that could actually be computed, not a hardcoded 9.
    # Reporting "6/9" when three inputs were missing scores unmeasurable signals as
    # failures, making sparse data look like a financially weak company.
    return {
        "score":    score,
        "max":      len(signals),
        "possible": 9,
        "missing":  9 - len(signals),
        "signals":  signals,
    }


def piotroski_label(p: dict) -> str:
    """strong / neutral / weak, judged on the fraction passed so a partially
    computable score is graded on the same scale as a complete one."""
    if not p or not p.get("max"):
        return "n/a"
    ratio = p["score"] / p["max"]
    return "strong" if ratio >= 7 / 9 else ("neutral" if ratio >= 5 / 9 else "weak")


def confidence_label(result: dict, data: dict) -> str:
    """HIGH / MED / LOW data-quality grade for one method's result.

    Lives here rather than in a front end because it was previously duplicated
    verbatim in valuation.py and app.py, where the two copies could drift.
    Returns a bare label; each front end applies its own colouring.
    """
    if result["value"] is None:
        return "—"
    if data.get("ticker") == "MANUAL":
        return "MANUAL INPUT"

    m = result["method"]
    if m == "DCF":
        cf = data.get("cashflow_df")
        if cf is None:
            return "LOW"
        for label in ("Free Cash Flow", "Operating Cash Flow"):
            if label in cf.index:
                pos = sum(1 for v in cf.loc[label].dropna() if float(v) > 0)
                return "HIGH" if pos >= 4 else ("MED" if pos >= 2 else "LOW")
        return "LOW"
    if m == "Comps":
        n = len(result.get("component_values", {}))
        return "HIGH" if n >= 4 else ("MED" if n >= 2 else "LOW")
    if m == "Asset-Based":
        return "MED" if data.get("balance_sheet_df") is not None else "LOW"
    if m == "DDM":
        divs = data.get("dividends")
        if divs is not None and len(divs) >= 20:
            return "HIGH"
        if divs is not None and len(divs) >= 8:
            return "MED"
        return "LOW"
    if m == "Analyst":
        c = data.get("analyst_count", 0)
        return "HIGH" if c >= 10 else ("MED" if c >= 4 else "LOW")
    return "MED"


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


def _split_outliers(valid: list[tuple[str, float]]) -> tuple[list, list]:
    """Partition (method, value) pairs into (kept, excluded).

    A method is excluded when its estimate sits more than OUTLIER_RATIO× away from
    the median of the others — the signature of a method that does not apply to this
    kind of company (book value on an asset-light firm, a Gordon-model value built on
    a token dividend) rather than a genuine difference of opinion. Symmetric: a
    runaway DCF or an outlandish analyst target goes on the same rule.

    Removal is *iterative*, worst offender first, because a single pass against the
    median of all values fails exactly when it matters most. Apple's five methods
    span $5 to $319; two near-zero estimates drag the median down onto the DCF, so a
    one-pass filter flags four of five as outliers and has to give up entirely.
    Dropping one at a time and re-taking the median converges on the real cluster.

    At most half the methods can ever be excluded, which bounds how much of the
    picture this is allowed to discard.
    """
    if len(valid) < MIN_METHODS_FOR_OUTLIERS:
        return list(valid), []

    kept: list[tuple[str, float]] = list(valid)
    excluded: list[tuple[str, float]] = []
    max_excludable = len(valid) // 2

    def distance(v: float, med: float) -> float:
        """Multiplicative distance from the median, direction-agnostic."""
        if v <= 0 or med <= 0:
            return math.inf
        return max(v / med, med / v)

    while len(excluded) < max_excludable:
        med = float(np.median([v for _, v in kept]))
        if med <= 0:
            break
        worst = max(range(len(kept)), key=lambda i: distance(kept[i][1], med))
        if distance(kept[worst][1], med) <= OUTLIER_RATIO:
            break
        excluded.append(kept.pop(worst))

    return kept, excluded


def summarize(
    results: list[dict],
    price: float | None = None,
    weights: dict[str, float] | None = None,
) -> dict:
    """Aggregate method results into the headline estimate, band and verdict.

    Single source of truth for all three front ends and the CSV log, so the number
    on screen and the number in the log can never drift apart.

    The central estimate is the *weighted* average of the methods that survive the
    outlier filter. Two consequences worth knowing:

    - custom weights (CLI ``--weights``, GUI sliders) now move the verdict, which
      previously ignored them because the band was built on the simple average;
    - the band widens when the surviving methods disagree, so a wide spread reports
      as honest uncertainty instead of false precision at a fixed ±15%.
    """
    weights = weights or DEFAULT_WEIGHTS
    valid = [(r["method"], r["value"]) for r in results if r["value"] and r["value"] > 0]

    out: dict = {
        "methods_used":     len(valid),
        "simple_average":   None,
        "weighted_average": None,
        "center":           None,
        "band_pct":         FAIR_VALUE_BAND,
        "low":              None,
        "high":             None,
        "verdict":          "",
        "kept":             [],
        "excluded":         [],
    }
    if not valid:
        return out

    kept, excluded = _split_outliers(valid)
    out["kept"]     = [m for m, _ in kept]
    out["excluded"] = [{"method": m, "value": v} for m, v in excluded]

    # Reported for continuity with earlier versions; the verdict no longer uses it.
    out["simple_average"] = float(np.mean([v for _, v in valid]))

    kept_results = [r for r in results if r["method"] in {m for m, _ in kept}]
    center = weighted_avg(kept_results, weights)
    if center is None or center <= 0:
        center = float(np.mean([v for _, v in kept]))
    out["weighted_average"] = weighted_avg(results, weights)
    out["center"] = center

    kept_vals = [v for _, v in kept]
    med = float(np.median(kept_vals))
    rel_spread = (max(kept_vals) - min(kept_vals)) / med if med > 0 else 0.0
    band = float(np.clip(rel_spread / 2, FAIR_VALUE_BAND, FAIR_VALUE_BAND_MAX))
    out["band_pct"] = band
    out["low"]      = center * (1 - band)
    out["high"]     = center * (1 + band)

    if price and price > 0:
        if price < out["low"]:
            out["verdict"] = "UNDERVALUED"
        elif price > out["high"]:
            out["verdict"] = "OVERVALUED"
        else:
            out["verdict"] = "FAIRLY VALUED"
    return out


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
    def _cell(v) -> str:
        # `if v` would blank out a legitimate 0.0 result as though it were missing.
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return ""
        return f"{v:.4f}"

    for item in batch:
        d = item["data"]
        row: list = [d["ticker"], d["name"], d["price"], d["sector"]]
        vals = []
        for m in methods:
            v = next((r["value"] for r in item["results"] if r["method"] == m), None)
            row.append(_cell(v))
            if v is not None and not (isinstance(v, float) and math.isnan(v)):
                vals.append(v)
        row.append(f"{np.mean(vals):.4f}" if vals else "")
        writer.writerow(row)
    return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
#  APPEND-ONLY EXPORT LOG
# ═══════════════════════════════════════════════════════════════════════════════
# A single CSV file that accumulates one row per export across sessions. Every
# input, method output, assumption, and quality metric is flattened into a fixed,
# wide column schema so the file opens cleanly in a spreadsheet and stays stable
# as it grows. Used by all three front ends (CLI --log, GUI button, TUI Ctrl+E).

LOG_FILENAME     = "valuations_log.csv"
LOG_ENV_VAR      = "STOCK_VALUE_LOG"


def default_log_path() -> Path:
    """Resolve where the shared append-log lives.

    Precedence: the STOCK_VALUE_LOG env var (a full file path), otherwise
    ``valuations_log.csv`` in the current working directory.
    """
    env = os.environ.get(LOG_ENV_VAR)
    if env:
        return Path(env).expanduser()
    return Path.cwd() / LOG_FILENAME


def _num(x, nd: int = 4):
    """Round a number for CSV output; pass through bools/strings; None → ''."""
    if x is None:
        return ""
    if isinstance(x, bool):
        return x
    if isinstance(x, (int, float)):
        if isinstance(x, float) and math.isnan(x):
            return ""
        return round(float(x), nd)
    return x


def build_export_record(
    data: dict, results: list[dict], rf: float,
    weights: dict[str, float] | None = None,
) -> dict:
    """Flatten one company's inputs + all five methods + assumptions + quality
    metrics into a single ordered dict (one CSV row). All numeric values are raw
    numbers, not formatted strings."""
    weights = weights or DEFAULT_WEIGHTS

    def by(method: str) -> dict:
        return next((r for r in results if r["method"] == method), {}) or {}

    dcf, comps  = by("DCF"), by("Comps")
    asset, ddm  = by("Asset-Based"), by("DDM")
    analyst     = by("Analyst")

    # Aggregates + verdict come from the same summarize() the front ends render, so
    # a logged row can never disagree with what was displayed when it was written.
    price = data.get("price")
    s     = summarize(results, price=price, weights=weights)

    # Quality metrics (discount rate = DCF's WACC when available, else recomputed)
    w_rate = dcf.get("_disc") or calc_wacc(data, rf)
    qm     = compute_quality_metrics(data, w_rate)
    piotro = qm.get("piotroski") or {}

    comp_vals = comps.get("component_values", {}) or {}
    medians   = comps.get("_medians", {}) or {}

    all_warn = data.get("warnings", []) + [w for r in results for w in r.get("warnings", [])]
    seen: set = set()
    warnings = "; ".join(w for w in all_warn if not (w in seen or seen.add(w)))

    return {
        # ── identity / market ──────────────────────────────────────────────
        "timestamp":                    datetime.now().isoformat(timespec="seconds"),
        "ticker":                       data.get("ticker", ""),
        "name":                         data.get("name", ""),
        "sector":                       data.get("sector", ""),
        "price":                        _num(price, 4),
        "shares":                       _num(data.get("shares"), 0),
        "beta":                         _num(data.get("beta"), 4),
        "risk_free_rate":               _num(rf, 6),
        # ── method fair values ─────────────────────────────────────────────
        "dcf_value":                    _num(dcf.get("value"), 4),
        "comps_value":                  _num(comps.get("value"), 4),
        "asset_based_value":            _num(asset.get("value"), 4),
        "ddm_value":                    _num(ddm.get("value"), 4),
        "analyst_value":                _num(analyst.get("value"), 4),
        # ── aggregates / verdict ───────────────────────────────────────────
        "methods_used":                 s["methods_used"],
        "simple_average":               _num(s["simple_average"], 4),
        "weighted_average":             _num(s["weighted_average"], 4),
        "fair_value_center":            _num(s["center"], 4),
        "fair_value_band_pct":          _num(s["band_pct"], 6),
        "fair_value_low":               _num(s["low"], 4),
        "fair_value_high":              _num(s["high"], 4),
        "methods_in_estimate":          "; ".join(s["kept"]),
        "methods_excluded":             "; ".join(e["method"] for e in s["excluded"]),
        "verdict":                      s["verdict"],
        # ── DCF assumptions ────────────────────────────────────────────────
        "dcf_base_fcf":                 _num(dcf.get("_base_fcf"), 2),
        "dcf_growth_used":              _num(dcf.get("_growth"), 6),
        "dcf_wacc_used":                _num(dcf.get("_disc"), 6),
        "dcf_cost_of_equity":           _num(dcf.get("_cost_equity"), 6),
        "dcf_terminal_growth":          _num(TERMINAL_GROWTH_RATE if dcf.get("value") is not None else None, 6),
        "dcf_projection_years":         _num(dcf.get("_years"), 0),
        "dcf_pv_fcfs":                  _num(dcf.get("_pv_fcfs"), 2),
        "dcf_pv_terminal":              _num(dcf.get("_pv_terminal"), 2),
        "dcf_terminal_share":           _num(dcf.get("_terminal_share"), 4),
        "dcf_growth_is_fallback":       dcf.get("_growth_fallback", ""),
        "dcf_net_cash":                 _num(dcf.get("_net_cash"), 2),
        "dcf_growth_overridden":        dcf.get("_growth_override", ""),
        "dcf_wacc_overridden":          dcf.get("_wacc_override", ""),
        # ── Comps assumptions ──────────────────────────────────────────────
        "comps_custom_multiples":       comps.get("_custom_medians", ""),
        "comps_median_pe":              _num(medians.get("pe"), 3),
        "comps_median_fpe":             _num(medians.get("fpe"), 3),
        "comps_median_ev_ebitda":       _num(medians.get("ev_ebitda"), 3),
        "comps_median_ps":              _num(medians.get("ps"), 3),
        "comps_median_pb":              _num(medians.get("pb"), 3),
        "comps_implied_pe_trailing":    _num(comp_vals.get("P/E (trailing)"), 4),
        "comps_implied_pe_forward":     _num(comp_vals.get("P/E (forward)"), 4),
        "comps_implied_ev_ebitda":      _num(comp_vals.get("EV/EBITDA"), 4),
        "comps_implied_ps":             _num(comp_vals.get("P/S"), 4),
        "comps_implied_pb":             _num(comp_vals.get("P/B"), 4),
        # ── Asset-Based assumptions ────────────────────────────────────────
        "asset_book_equity":            _num(asset.get("_book_equity"), 2),
        "asset_book_value_per_share":   _num(asset.get("_bvps"), 4),
        "asset_tangible_equity":        _num(asset.get("_tangible_equity"), 2),
        "asset_tangible_bv_per_share":  _num(asset.get("_tbvps"), 4),
        "asset_total_assets":           _num(asset.get("_total_assets"), 2),
        "asset_total_liabilities":      _num(asset.get("_total_liabs"), 2),
        # ── DDM assumptions ────────────────────────────────────────────────
        "ddm_d0":                       _num(ddm.get("_d0"), 6),
        "ddm_d1":                       _num(ddm.get("_d1"), 6),
        "ddm_growth_g":                 _num(ddm.get("_g"), 6),
        "ddm_required_return":          _num(ddm.get("_r"), 6),
        "ddm_growth_manual":            ddm.get("_g_manual", ""),
        # ── Analyst assumptions ────────────────────────────────────────────
        "analyst_mean":                 _num(data.get("analyst_mean"), 4),
        "analyst_count":                _num(data.get("analyst_count"), 0),
        "analyst_high":                 _num(data.get("analyst_high"), 4),
        "analyst_low":                  _num(data.get("analyst_low"), 4),
        "analyst_rating":               _num(data.get("analyst_rating"), 3),
        # ── Quality metrics ────────────────────────────────────────────────
        "quality_roic":                 _num(qm.get("roic"), 6),
        "quality_roic_wacc_spread":     _num(qm.get("roic_spread"), 6),
        "quality_gross_margin_latest":  _num(qm.get("gross_margin_latest"), 6),
        "quality_gross_margin_trend":   _num(qm.get("gross_margin_trend"), 6),
        "quality_piotroski_score":      _num(piotro.get("score"), 0),
        "quality_piotroski_max":        _num(piotro.get("max"), 0),
        "quality_pct_institutional":    _num(qm.get("pct_institutional"), 6),
        "quality_pct_insider":          _num(qm.get("pct_insider"), 6),
        # ── warnings ───────────────────────────────────────────────────────
        "warnings":                     warnings,
    }


def append_export_csv(
    batch: list[dict], rf: float,
    path: str | Path | None = None,
    weights: dict[str, float] | None = None,
) -> Path:
    """Append one row per item to the shared log CSV, creating it (with a header)
    if it doesn't exist yet. ``batch`` items are ``{"data", "results"}`` dicts —
    the same shape produced by ``run_ticker`` / ``run_all_methods`` callers.
    Returns the resolved path written to."""
    target = Path(path).expanduser() if path else default_log_path()
    records = [build_export_record(item["data"], item["results"], rf, weights) for item in batch]
    if not records:
        return target

    target.parent.mkdir(parents=True, exist_ok=True)

    existing_header = None
    if target.exists() and target.stat().st_size > 0:
        with open(target, newline="", encoding="utf-8") as f:
            existing_header = next(csv.reader(f), None)

    # Align to the file's existing header when appending, so columns never
    # shift even if the schema changes in a later version; write a fresh header
    # (from the record's own key order) for a brand-new file.
    fieldnames = existing_header or list(records[0].keys())
    if existing_header is not None:
        dropped = [k for k in records[0] if k not in existing_header]
        if dropped:
            warnings.warn(
                f"{target.name} was created by an older version and has no column for: "
                f"{', '.join(dropped)}. Those values are omitted to keep existing rows "
                "aligned — start a new log file to capture them.",
                RuntimeWarning,
            )
    with open(target, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        if existing_header is None:
            writer.writeheader()
        writer.writerows(records)
    return target
