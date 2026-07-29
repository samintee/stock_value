#!/usr/bin/env python3
"""
Stock Intrinsic Value Calculator — interactive terminal UI.

A persistent, full-screen version of the calculator: type a ticker/company name
to fetch live financials, then edit any input field and watch all five valuation
methods (DCF, Comps, Asset-Based, DDM, Analyst) recompute instantly. Leave the
ticker blank and just fill in fields by hand for a private company or a
what-if scenario — it drives the exact same `core.run_all_methods()` path as the
CLI and the Streamlit GUI.

Run:  python3 tui.py           (or:  python3 tui.py AAPL  to load one on start)
"""

from __future__ import annotations

import sys

from rich.console import Group
from rich.panel import Panel
from rich.table import Table
from rich import box
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.widgets import Footer, Header, Input, Label, Select, Static

import core

# ═══════════════════════════════════════════════════════════════════════════════
#  FIELD DEFINITIONS
# ═══════════════════════════════════════════════════════════════════════════════
# kind ∈ {money, num, pct, int}.  A field maps either to a key in the data dict
# ("data") or to a DCF override held on the app itself ("override").

# (input id, label, kind, data-dict key)
DATA_FIELDS: list[tuple[str, str, str, str]] = [
    ("f-price",         "Price ($)",            "num",   "price"),
    ("f-shares",        "Shares out",           "money", "shares"),
    ("f-beta",          "Beta",                 "num",   "beta"),
    ("f-eps",           "EPS (trailing)",       "num",   "eps"),
    ("f-feps",          "EPS (forward)",        "num",   "feps"),
    ("f-revenue",       "Revenue",              "money", "revenue"),
    ("f-ebitda",        "EBITDA",               "money", "ebitda"),
    ("f-bvps",          "Book value / share",   "num",   "bvps"),
    ("f-debt",          "Total debt",           "money", "total_debt"),
    ("f-cash",          "Cash",                 "money", "cash"),
    ("f-div",           "Dividend / yr ($)",    "num",   "div_rate"),
    ("f-fcf",           "FCF override (base)",  "money", "manual_fcf"),
    ("f-divg",          "Div growth override",  "pct",   "manual_div_growth"),
    ("f-amean",         "Analyst target",       "num",   "analyst_mean"),
    ("f-acount",        "# Analysts",           "int",   "analyst_count"),
]

# (input id, label, kind, override attribute)
OVERRIDE_FIELDS: list[tuple[str, str, str, str]] = [
    ("ov-growth", "DCF growth (%)",   "pct", "ov_growth"),
    ("ov-wacc",   "WACC (%)",         "pct", "ov_wacc"),
    ("ov-years",  "DCF years",        "int", "years"),
    ("ov-rf",     "Risk-free (%)",    "pct", "rf"),
]

SECTORS = list(core.SECTOR_MEDIANS.keys())


# ═══════════════════════════════════════════════════════════════════════════════
#  PARSING / FORMATTING
# ═══════════════════════════════════════════════════════════════════════════════

def _parse(kind: str, raw: str) -> tuple[bool, object]:
    """Return (ok, value). Empty string → (True, None). Bad string → (False, None)."""
    s = raw.strip()
    if not s:
        return True, None
    if kind == "int":
        try:
            return True, int(float(s.replace(",", "")))
        except ValueError:
            return False, None
    if kind == "pct":
        try:
            return True, float(s.replace("%", "").strip()) / 100.0
        except ValueError:
            return False, None
    # money / num — allow $, commas and T/B/M/K suffixes
    s = s.replace(",", "").replace("$", "").strip().upper()
    mult = 1.0
    if s and s[-1] in "TBMK":
        mult = {"T": 1e12, "B": 1e9, "M": 1e6, "K": 1e3}[s[-1]]
        s = s[:-1].strip()
    try:
        return True, float(s) * mult
    except ValueError:
        return False, None


def _fmt(kind: str, v) -> str:
    if v is None:
        return ""
    if kind == "int":
        return str(int(v))
    if kind == "pct":
        return f"{v * 100:.2f}"
    if kind == "money":
        a = abs(v)
        if a >= 1e12: return f"{v / 1e12:.2f}T"
        if a >= 1e9:  return f"{v / 1e9:.2f}B"
        if a >= 1e6:  return f"{v / 1e6:.2f}M"
        if a >= 1e3:  return f"{v / 1e3:.2f}K"
        return f"{v:.2f}"
    # num
    return f"{v:.4g}"


# ═══════════════════════════════════════════════════════════════════════════════
#  APP
# ═══════════════════════════════════════════════════════════════════════════════

class ValuationApp(App):
    TITLE = "Stock Intrinsic Value Calculator"
    SUB_TITLE = "edit any field — results update live"

    CSS = """
    Screen { layout: horizontal; }

    #left {
        width: 42;
        border-right: solid $accent;
        padding: 0 1;
    }
    #right { padding: 0 1; }

    .row { height: 3; }
    .row Label { width: 20; content-align: left middle; height: 3; }
    .row Input { width: 1fr; }
    Input.bad { border: tall $error; }

    .section { color: $accent; text-style: bold; margin: 1 0 0 0; }
    #status { height: 1; color: $text-muted; }
    #ticker { border: tall $success; }
    #results { height: auto; }
    """

    BINDINGS = [
        ("q", "quit", "Quit"),
        ("ctrl+e", "export", "Append to log"),
        ("ctrl+r", "reset", "Reset to blank"),
    ]

    def __init__(self, initial: str | None = None) -> None:
        super().__init__()
        self.data: dict = core.blank_manual_data()
        self.rf: float | None = None
        self.ov_growth: float | None = None
        self.ov_wacc: float | None = None
        self.years: int | None = core.DCF_YEARS
        self._loading = False           # suppress recompute while bulk-populating
        self._initial = initial
        self._field_map = {fid: (kind, "data", key) for fid, _, kind, key in DATA_FIELDS}
        self._field_map.update({fid: (kind, "override", attr) for fid, _, kind, attr in OVERRIDE_FIELDS})

    # ── layout ────────────────────────────────────────────────────────────────
    def compose(self) -> ComposeResult:
        yield Header()
        with VerticalScroll(id="left"):
            yield Label("Company name or ticker — Enter to fetch:", classes="section")
            yield Input(placeholder="e.g. AAPL or Apple", id="ticker")
            yield Static("", id="status")

            yield Label("Valuation drivers", classes="section")
            for fid, label, kind, _ in DATA_FIELDS:
                with Horizontal(classes="row"):
                    yield Label(label)
                    yield Input(id=fid)

            with Horizontal(classes="row"):
                yield Label("Sector")
                yield Select(
                    [(s, s) for s in SECTORS], value="default",
                    allow_blank=False, id="f-sector",
                )

            yield Label("DCF overrides (blank = auto)", classes="section")
            for fid, label, kind, _ in OVERRIDE_FIELDS:
                with Horizontal(classes="row"):
                    yield Label(label)
                    yield Input(id=fid)

            yield Label("Export — Ctrl+E appends one row to this CSV", classes="section")
            with Horizontal(classes="row"):
                yield Label("Log CSV path")
                yield Input(value=str(core.default_log_path()), id="log-path")

        with VerticalScroll(id="right"):
            yield Static(id="results")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#ov-years", Input).value = str(core.DCF_YEARS)
        self._set_status("Fetching risk-free rate…")
        self.fetch_rf()
        self.recompute()
        if self._initial:
            self.query_one("#ticker", Input).value = self._initial
            self.fetch_ticker(self._initial)
        else:
            self.query_one("#ticker", Input).focus()

    # ── network workers ─────────────────────────────────────────────────────────
    @work(thread=True)
    def fetch_rf(self) -> None:
        rf = core.fetch_risk_free_rate()
        self.call_from_thread(self._apply_rf, rf)

    @work(exclusive=True, thread=True)
    def fetch_ticker(self, query: str) -> None:
        self.call_from_thread(self._set_status, f"Resolving “{query}”…")
        ticker = core.resolve_ticker(query)
        if not ticker:
            self.call_from_thread(self._set_status, f"Could not resolve “{query}”.", True)
            return
        cached = core.load_from_cache(ticker)
        if cached:
            data, src = cached, "cache"
        else:
            self.call_from_thread(self._set_status, f"{query} → {ticker} · fetching…")
            data = core.get_financial_data(ticker)
            core.save_to_cache(ticker, data)
            src = "Yahoo Finance"
        self.call_from_thread(self._apply_fetched, data, src)

    # ── worker callbacks (run on UI thread) ──────────────────────────────────────
    def _apply_rf(self, rf: float) -> None:
        self.rf = rf
        self._loading = True
        self.query_one("#ov-rf", Input).value = _fmt("pct", rf)
        self._loading = False
        self._set_status(f"Risk-free rate: {rf:.2%}")
        self.recompute()

    def _apply_fetched(self, data: dict, src: str) -> None:
        merged = core.blank_manual_data()
        merged.update(data)                 # fetched values win; manual-only keys stay None
        self.data = merged
        self.ov_growth = None               # let DCF auto-compute from the fetched cash flows
        self.ov_wacc = None

        self._loading = True
        for fid, _, kind, key in DATA_FIELDS:
            self.query_one(f"#{fid}", Input).value = _fmt(kind, merged.get(key))
        self.query_one("#f-sector", Select).value = (
            merged.get("sector") if merged.get("sector") in SECTORS else "default"
        )
        for fid in ("ov-growth", "ov-wacc"):
            self.query_one(f"#{fid}", Input).value = ""
        self._loading = False

        self._set_status(f"{merged.get('name')} ({merged.get('ticker')}) · loaded from {src}")
        self.recompute()

    # ── events ────────────────────────────────────────────────────────────────
    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "ticker":
            q = event.value.strip()
            if q:
                self.fetch_ticker(q)

    def on_input_changed(self, event: Input.Changed) -> None:
        fid = event.input.id
        if self._loading or fid not in self._field_map:   # skips ticker + log-path
            return
        kind, dest, target = self._field_map[fid]
        ok, value = _parse(kind, event.value)
        event.input.set_class(not ok, "bad")
        if not ok:
            return
        if dest == "data":
            self.data[target] = 0.0 if (value is None and target in ("total_debt", "cash", "div_rate")) else value
            if target == "analyst_count":
                self.data[target] = int(value or 0)
        else:
            setattr(self, target, value)
        self.recompute()

    def on_select_changed(self, event: Select.Changed) -> None:
        if event.select.id == "f-sector" and not self._loading:
            self.data["sector"] = event.value
            self.recompute()

    # ── actions ────────────────────────────────────────────────────────────────
    def action_reset(self) -> None:
        self.data = core.blank_manual_data()
        self.ov_growth = self.ov_wacc = None
        self.years = core.DCF_YEARS
        self._loading = True
        for fid, _, kind, key in DATA_FIELDS:
            self.query_one(f"#{fid}", Input).value = _fmt(kind, self.data.get(key))
        for fid in ("ov-growth", "ov-wacc"):
            self.query_one(f"#{fid}", Input).value = ""
        self.query_one("#ov-years", Input).value = str(core.DCF_YEARS)
        self.query_one("#f-sector", Select).value = "default"
        self.query_one("#ticker", Input).value = ""
        self._loading = False
        self._set_status("Reset — manual entry mode.")
        self.recompute()

    # ── helpers ────────────────────────────────────────────────────────────────
    def _set_status(self, msg: str, error: bool = False) -> None:
        self.query_one("#status", Static).update(
            f"[red]{msg}[/]" if error else f"[dim]{msg}[/]"
        )

    def _current_results(self) -> tuple[list[dict], float]:
        rf = self.rf if self.rf is not None else core.RF_FALLBACK
        years = self.years or core.DCF_YEARS
        results = core.run_all_methods(
            self.data, rf,
            override_growth=self.ov_growth,
            override_wacc=self.ov_wacc,
            years=years,
        )
        return results, rf

    def recompute(self) -> None:
        if self._loading:
            return
        try:
            results, rf = self._current_results()
        except Exception as exc:  # never let a bad partial input crash the UI
            self.query_one("#results", Static).update(
                Panel(f"[red]Could not compute: {exc}[/]", border_style="red")
            )
            return
        self.query_one("#results", Static).update(self._render(results, rf))

    def action_export(self) -> None:
        try:
            results, rf = self._current_results()
        except Exception as exc:
            self._set_status(f"Cannot export: {exc}", True)
            return
        if not any(r["value"] and r["value"] > 0 for r in results):
            self._set_status("Nothing to export yet — fetch a ticker or enter values.", True)
            return
        path = self.query_one("#log-path", Input).value.strip() or None
        try:
            target = core.append_export_csv(
                [{"data": self.data, "results": results}], rf, path=path
            )
            self._set_status(f"Appended {self.data.get('ticker', 'row')} → {target}")
        except Exception as exc:
            self._set_status(f"Could not write log: {exc}", True)

    def _render(self, results: list[dict], rf: float):
        data = self.data
        price = data.get("price")

        header = (
            f"[bold cyan]{data.get('name', '—')}[/]  "
            f"([yellow]{data.get('ticker', '—')}[/])\n"
            f"Price: [bold green]{'$%.2f' % price if price else '—'}[/]   "
            f"Sector: [dim]{data.get('sector')}[/]   "
            f"Risk-free: [dim]{rf:.2%}[/]"
        )
        quote_ccy, filing_ccy = data.get("currency"), data.get("financial_currency")
        if quote_ccy and filing_ccy and quote_ccy != filing_ccy:
            if data.get("fx_converted") and data.get("fx_rate"):
                header += (f"\n[dim]Financials converted {filing_ccy} → {quote_ccy} "
                           f"@ {data['fx_rate']:.4f}[/]")
            else:
                header += (f"\n[bold red]⚠ Price in {quote_ccy}, financials in {filing_ccy} — "
                           "FX unavailable; values below are not comparable.[/]")

        max_val = max((r["value"] for r in results if r["value"] and r["value"] > 0), default=1.0)
        tbl = Table(box=box.ROUNDED, header_style="bold magenta", show_lines=False, expand=True)
        tbl.add_column("Method", style="cyan", no_wrap=True)
        tbl.add_column("Fair Value", justify="right", style="bold")
        tbl.add_column("vs. Price", justify="right")
        tbl.add_column("", ratio=1)
        tbl.add_column("Key assumption", style="dim", ratio=2)

        for r in results:
            val = r["value"]
            if not val or val <= 0:
                note = (r["warnings"][0] if r["warnings"] else "N/A")
                tbl.add_row(r["method"], "[dim]N/A[/]", "[dim]—[/]", "[dim]────────[/]", note[:52])
                continue
            pct = (val - price) / price * 100 if price else None
            col = "green" if (pct or 0) > 5 else ("red" if (pct or 0) < -5 else "yellow")
            pct_s = f"[{col}]{pct:+.1f}%[/]" if pct is not None else "[dim]—[/]"
            filled = min(int(round(val / max_val * 12)), 12) if max_val > 0 else 0
            bar = "[cyan]" + "█" * filled + "[/][dim]" + "░" * (12 - filled) + "[/]"
            items = [(k, v) for k, v in r["assumptions"].items()
                     if not k.startswith("_") and k not in ("Source", "Sector", "Projection years")]
            key = f"{items[0][0]}: {items[0][1]}" if items else ""
            tbl.add_row(r["method"], f"${val:.2f}", pct_s, bar, key)

        # summary
        s = core.summarize(results, price=price, weights=core.DEFAULT_WEIGHTS)
        if s["methods_used"]:
            low, high = s["low"], s["high"]
            stbl = Table(box=box.SIMPLE, show_header=False, padding=(0, 1))
            stbl.add_column(style="bold")
            stbl.add_column(style="cyan")
            stbl.add_row("Methods used", str(s["methods_used"]))
            stbl.add_row("Fair value estimate", f"${s['center']:.2f}")
            stbl.add_row("Simple average", f"${s['simple_average']:.2f}")
            if s["excluded"]:
                stbl.add_row("Excluded", ", ".join(e["method"] for e in s["excluded"]))
            stbl.add_row(f"Fair range (±{s['band_pct']:.0%})", f"${low:.2f} – ${high:.2f}")
            if price:
                if s["verdict"] == "UNDERVALUED":
                    verdict = f"[bold green]UNDERVALUED[/] — {(low/price-1)*100:.1f}% below fair floor"
                elif s["verdict"] == "OVERVALUED":
                    verdict = f"[bold red]OVERVALUED[/] — {(price/high-1)*100:.1f}% above fair ceiling"
                else:
                    verdict = "[bold yellow]FAIRLY VALUED[/] — within the estimated range"
                if s["band_pct"] > core.FAIR_VALUE_BAND + 1e-9:
                    verdict += "\n[dim]Band widened — methods disagree, verdict is weak.[/]"
            else:
                verdict = "[dim]Enter a price to get a verdict.[/]"
            summary = Panel(Group(stbl, verdict), title="[bold]Summary[/]", border_style="green")
        else:
            summary = Panel(
                "[yellow]Not enough inputs yet — fetch a ticker or fill in fields.[/]",
                title="[bold]Summary[/]", border_style="yellow",
            )

        warns = data.get("warnings", []) + [w for r in results for w in r.get("warnings", [])]
        parts = [Panel(header, border_style="blue", padding=(0, 1)), tbl, summary]
        if warns:
            seen, uniq = set(), []
            for wtext in warns:
                if wtext not in seen:
                    seen.add(wtext); uniq.append(wtext)
            parts.append(Panel(
                "\n".join(f"[yellow]⚠[/] {w}" for w in uniq[:6]),
                title="[bold yellow]Warnings[/]", border_style="yellow", padding=(0, 1),
            ))
        return Group(*parts)


def main() -> None:
    initial = sys.argv[1] if len(sys.argv) > 1 else None
    ValuationApp(initial).run()


if __name__ == "__main__":
    main()
