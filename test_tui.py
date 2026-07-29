#!/usr/bin/env python3
"""
Headless Textual tests for tui.py — run with:  python3 test_tui.py

Uses App.run_test() so no real TTY is required. Network is never touched: fields
are filled manually and recompute() drives core.run_all_methods on synthetic data.
"""

from __future__ import annotations

import asyncio
import sys

from textual.widgets import Input

import core
from tui import ValuationApp, _fmt, _parse


def test_parse_money_and_pct():
    ok, v = _parse("money", "1.5B")
    assert ok and abs(v - 1.5e9) < 1.0
    ok, v = _parse("pct", "12")
    assert ok and abs(v - 0.12) < 1e-9
    ok, v = _parse("pct", "")
    assert ok and v is None
    ok, v = _parse("num", "not-a-number")
    assert not ok


def test_fmt_roundtrip_pct():
    assert _fmt("pct", 0.085) == "8.50"


async def _drive_manual_valuation() -> None:
    app = ValuationApp()
    async with app.run_test() as pilot:
        await pilot.pause()
        # Seed a tiny profitable company via the editable fields.
        app._loading = True
        app.data.update(dict(
            ticker="TEST", name="Test Co", sector="Technology",
            price=100.0, shares=1e9, mktcap=1e11, beta=1.0,
            eps=5.0, feps=5.5, revenue=5e10, ebitda=1.5e10, bvps=20.0,
            total_debt=1e10, cash=5e9, div_rate=0.0,
            analyst_mean=110.0, analyst_count=8,
            manual_fcf=8e9,
        ))
        app.query_one("#f-price", Input).value = _fmt("num", 100.0)
        app.query_one("#f-shares", Input).value = _fmt("money", 1e9)
        app.query_one("#f-fcf", Input).value = _fmt("money", 8e9)
        app.query_one("#f-eps", Input).value = _fmt("num", 5.0)
        app.query_one("#ov-rf", Input).value = _fmt("pct", 0.04)
        app.rf = 0.04
        app._loading = False
        app.recompute()
        await pilot.pause()

        results, rf = app._current_results()
        assert abs(rf - 0.04) < 1e-9
        assert any(r["method"] == "DCF" and r["value"] and r["value"] > 0 for r in results)
        s = core.summarize(results, price=100.0, weights=core.DEFAULT_WEIGHTS)
        assert s["center"] is not None and s["center"] > 0
        assert app.data["price"] == 100.0
        assert app.data["manual_fcf"] == 8e9


def test_tui_manual_recompute():
    asyncio.run(_drive_manual_valuation())


def main() -> int:
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    failed = 0
    for fn in tests:
        name = fn.__name__
        try:
            fn()
            print(f"  \033[32m✔\033[0m {name}")
        except Exception as exc:
            failed += 1
            print(f"  \033[31m✘\033[0m {name}  ({type(exc).__name__}: {exc})")
    total = len(tests)
    passed = total - failed
    print()
    if failed:
        print(f"\033[31mFAIL\033[0m {passed}/{total} passed")
        return 1
    print(f"\033[32mOK\033[0m {passed}/{total} passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
