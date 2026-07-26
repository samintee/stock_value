#!/usr/bin/env python3
"""
Stock Intrinsic Value Calculator
Estimates fair value using DCF, Comps, Asset-Based, DDM, and Analyst Consensus methods.
"""

import argparse
import math
import sys

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

import core
from core import (
    DEFAULT_WEIGHTS,
    FAIR_VALUE_BAND,
    DCF_YEARS,
    analyst_valuation,
    append_export_csv,
    asset_based_valuation,
    calc_wacc,
    comps_valuation,
    compute_quality_metrics,
    dcf_sensitivity,
    dcf_valuation,
    ddm_valuation,
    export_csv,
    export_json,
    fetch_risk_free_rate,
    get_financial_data,
    load_from_cache,
    resolve_ticker,
    save_to_cache,
)

console = Console()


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

  python3 -m streamlit run app.py              # launch the graphical interface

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
    p.add_argument("--log", action="store_true",
                   help="Append one row per ticker to a single growing CSV log (see --log-path)")
    p.add_argument("--log-path", metavar="PATH", dest="log_path", default=None,
                   help="Path for the --log file (default: ./valuations_log.csv or $STOCK_VALUE_LOG)")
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
#  OUTPUT HELPERS
# ═══════════════════════════════════════════════════════════════════════════════

def _pct_color(pct: float) -> str:
    if pct > 5:  return "green"
    if pct < -5: return "red"
    return "yellow"


_CONF_COLOR = {"HIGH": "green", "MED": "yellow", "LOW": "red", "MANUAL INPUT": "cyan"}


def _confidence(result: dict, data: dict) -> str:
    """Rich-markup wrapper around core.confidence_label (the grading itself is
    shared with the GUI so the two can't disagree)."""
    label = core.confidence_label(result, data)
    if label == "—":
        return "[dim]—[/]"
    return f"[{_CONF_COLOR.get(label, 'yellow')}]{label}[/]"


def _bar(val: float | None, max_val: float, width: int = 16) -> str:
    if val is None or val <= 0 or max_val <= 0:
        return "[dim]" + "─" * width + "[/]"
    filled = min(int(round(val / max_val * width)), width)
    return "[cyan]" + "█" * filled + "[/][dim]" + "░" * (width - filled) + "[/]"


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
                p = metrics["piotroski"]
                label = core.piotroski_label(p)
                c = {"strong": "green", "neutral": "yellow"}.get(label, "red")
                missing = f"  [dim]({p['missing']} signal(s) not computable)[/]" if p["missing"] else ""
                lines.append(f"  [dim]Piotroski F-Score:[/]  [{c}]{p['score']}/{p['max']} ({label})[/]{missing}")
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
    s = core.summarize(results, price=price, weights=weights)
    if s["methods_used"]:
        stbl = Table(box=box.SIMPLE_HEAVY, show_header=False, padding=(0, 2))
        stbl.add_column("Label", style="bold")
        stbl.add_column("Value", style="cyan")
        stbl.add_row("Methods used",   str(s["methods_used"]))
        stbl.add_row("Simple average", f"${s['simple_average']:.2f}  [dim](all methods, unweighted)[/]")
        if s["weighted_average"] is not None:
            stbl.add_row("Weighted average", f"${s['weighted_average']:.2f}  [dim](all methods)[/]")
        if s["excluded"]:
            dropped = ", ".join(f"{e['method']} (${e['value']:.2f})" for e in s["excluded"])
            stbl.add_row("Excluded as outliers", f"[yellow]{dropped}[/]")
        stbl.add_row("Fair value estimate", f"[bold]${s['center']:.2f}[/]  [dim](weighted, "
                                            f"{', '.join(s['kept'])})[/]")
        stbl.add_row(f"Fair value range (±{s['band_pct']:.0%})",
                     f"${s['low']:.2f} – ${s['high']:.2f}")
        stbl.add_row("Current market price", f"${price:.2f}")
        console.print()
        console.print(Panel(stbl, title="[bold]Summary[/]", border_style="green"))

        low, high = s["low"], s["high"]
        if s["verdict"] == "UNDERVALUED":
            margin  = (low / price - 1) * 100
            verdict = f"[bold green]UNDERVALUED[/] — stock trades {margin:.1f}% below the fair value floor (${low:.2f})"
        elif s["verdict"] == "OVERVALUED":
            premium = (price / high - 1) * 100
            verdict = f"[bold red]OVERVALUED[/] — stock trades {premium:.1f}% above the fair value ceiling (${high:.2f})"
        else:
            verdict = (f"[bold yellow]FAIRLY VALUED[/] — market price is within the estimated "
                       f"range (${low:.2f} – ${high:.2f})")
        if s["band_pct"] > FAIR_VALUE_BAND + 1e-9:
            verdict += (f"\n[dim]Band widened to ±{s['band_pct']:.0%} because the methods "
                        "disagree — treat this verdict as weak.[/]")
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

        s = core.summarize(res, price=price)
        if s["center"] and price:
            verdict = {"UNDERVALUED": "[green]UNDER[/]",
                       "OVERVALUED":  "[red]OVER[/]"}.get(s["verdict"], "[yellow]FAIR[/]")
            avg_str = f"${s['center']:.0f}"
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
        "[dim]Methods: DCF · Comps · Asset-Based · DDM · Analyst Consensus[/]\n"
        "[dim]Tip: run `python3 -m streamlit run app.py` for the graphical interface[/]",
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

    if args.log:
        try:
            target = append_export_csv(batch, rf, path=args.log_path, weights=weights)
            if not (args.json or args.csv):     # keep piped JSON/CSV on stdout clean
                console.print(f"[green]✔[/] Appended {len(batch)} row(s) to [bold]{target}[/]")
        except Exception as exc:
            Console(stderr=True).print(f"[red]Could not write log: {exc}[/]")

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
