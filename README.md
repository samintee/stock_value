# Stock Intrinsic Value Calculator

Estimates a stock’s fair value five ways — **DCF**, **Comparable Company Analysis**,
**Asset-Based**, **Dividend Discount Model**, and **Analyst Consensus** — from Yahoo
Finance data (or manual inputs). One valuation engine (`core.py`) powers three front
ends.

For what the numbers mean, see [`USER_GUIDE.md`](USER_GUIDE.md). For valuation theory
and worked examples, see [`business_valuation_guide.md`](business_valuation_guide.md).

## Install

```bash
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional: set `FRED_API_KEY` to pull the 10-year Treasury from FRED instead of Yahoo.
Optional: set `STOCK_VALUE_ERP` (e.g. `0.0423`) to override the equity risk premium.
Optional: set `STOCK_VALUE_SECTOR_MEDIANS` to a JSON file path to refresh sector multiples
(see `USER_GUIDE.md` §20).

## Run

```bash
python3 valuation.py              # CLI, interactive prompt
python3 valuation.py AAPL         # CLI, one ticker
python3 valuation.py AAPL MSFT --log

python3 tui.py                    # full-screen terminal UI
python3 tui.py AAPL

python3 -m streamlit run app.py   # browser GUI (localhost:8501)
```

## Test

```bash
python3 test_core.py              # valuation / cache / export (no network)
python3 test_tui.py               # headless Textual pilot (needs textual)
```

## Layout

| File | Role |
|---|---|
| `core.py` | Fetch, cache, five methods, `summarize()`, export |
| `valuation.py` | Rich CLI |
| `tui.py` | Textual TUI |
| `app.py` | Streamlit GUI |
| `test_core.py` / `test_tui.py` | Regression suites |

## License

MIT — see [`LICENSE`](LICENSE).
