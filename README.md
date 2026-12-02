# Titan Company Limited — Live Financial Dashboard (FY2017–FY2026)

A Streamlit dashboard on Titan Company Limited (NSE: TITAN, BSE: 500114), built for the Financial Insights team project.
Ten years of consolidated financials (₹ crore) from Titan's annual reports, a red-flag check, a forecast studio with a
bad-case stress test, and a full source register.

**Live app:** https://titan-sarthak.streamlit.app

## The 8 pages (as required by the brief)

| # | Page | What it shows | Code |
|---|------|---------------|------|
| 1 | Company brief | Business, brands, key facts, shareholding, milestones, why we chose Titan | `page_brief()` |
| 2 | Summary cockpit | Verdict, 12 KPIs, 10-year mini charts, traffic-light signals, final view | `page_cockpit()` |
| 3 | 10-year performance | Growth, CAGR windows, P&L charts, waterfall, segments, 10-year table | `page_perf()` |
| 4 | Profitability & health | Margins, ROE/ROCE, DuPont, health score, leverage, working capital, ratio explorer | `page_health()` |
| 5 | Balance sheet & cash flow | Funding mix, balance sheet at a glance, cash flows, CFO with/without gold loans | `page_bs()` |
| 6 | Red flag check | Beneish M-Score, accruals ratio, CFO ÷ PAT, receivables vs revenue growth | `page_flags()` + `redflags.py` |
| 7 | Forecast studio | Bear/Base/Bull scenarios, sensitivity, trend regression, **bad-case stress test** | `page_forecast()` + `forecast.py` |
| 8 | Source register | Source for every number, Screener cross-check, automatic data checks, downloads | `page_sources()` |

Extras: live share price (Yahoo Finance), TitanBot chatbot (English/Hinglish, `chatbot.py`), "Why Titan" showcase (`showcase.py`).

## Run it on your laptop

```
pip install -r requirements.txt
streamlit run app.py
```

Or double-click `run_dashboard.bat` (Windows) / `run_dashboard.command` (Mac).

## Files

| File | What it is |
|------|------------|
| `app.py` | The dashboard: settings (Section 1), styling, data loading, ratios, pages (Section 8), navigation (Section 9) |
| `redflags.py` | Beneish M-Score and the other red-flag tests |
| `forecast.py` | Scenario forecast, bad-case stress test, trend regression |
| `chatbot.py` | TitanBot — rule-based, no API key needed |
| `showcase.py` | Product drawings and facts for the "Why Titan" page |
| `data/titan_financials.csv` | P&L, balance sheet, cash flow, FY17–FY26 (₹ crore) |
| `data/titan_segments.csv` | Segment revenue and profit |
| `data/titan_shareholding.csv` | Shareholding pattern |
| `data/source_register.csv` | Where every number came from (shown on page 8) |
| `data/crosscheck.csv` | Screener.in cross-check — type Screener's values in the `screener` column |
| `data/Titan_Financials_FY17_FY26.xlsx` | The submission data file: all data, ratios and red flags as Excel formulas, checks, and a Sources sheet |

## Notes

* Annual reports up to FY2020-21 are in ₹ lakhs; lakhs ÷ 100 = crore.
* FY17–FY18 revenue is net of excise duty (pre-GST). Segment profit is before exceptional items.
* Titan reports the change in "gold on loan" inside operating cash flow; the dashboard shows CFO with and without it.
* Red-flag results are screening signals — a "warning sign" or "needs checking", never a conclusion.
* For academic use only. Not investment advice.
