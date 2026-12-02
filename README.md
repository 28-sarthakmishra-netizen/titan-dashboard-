# Titan Company Limited — Live Financial Dashboard (FY2017–FY2026)

A Streamlit dashboard on Titan Company Limited (NSE: TITAN, BSE: 500114), built for the Financial Insights team project.
Ten years of consolidated financials (₹ crore) from Titan's annual reports, a red-flag check, a forecast studio with a
bad-case stress test, and a full source register.

**Live app:** https://titan-sarthak.streamlit.app

## Tabs, and where the brief's 8 required pages are

| Required page | Tab | Code |
|---|---|---|
| 1 Company brief | 🏛️ Overview (+ ✨ Why Titan) | `with tab_over` / `showcase.py` |
| 2 Summary cockpit | 🧭 Summary | `summary_tab()` |
| 3 10-year performance | 💰 P&L and 💎 Segments | `with tab_pl`, `pl_extras()`, `with tab_seg` |
| 4 Profitability & health | 🩺 Health Check | `with tab_ratio`, `health_extras()` |
| 5 Balance sheet & cash flow | 🏦 Balance Sheet | `with tab_bs`, `bs_extras()` |
| 6 Red flag check | 🚩 Red Flags | `flags_tab()` + `redflags.py` |
| 7 Forecast studio + bad case | 🔮 Forecast | `with tab_fc`, `bad_case_studio()` + `forecast.py` |
| 8 Source register | 📚 Data | `with tab_data`, `sources_extras()` |

Extras: 💬 Ask TitanBot (`chatbot.py`) and 📈 Share Price (live, Yahoo Finance).

## Run it on your laptop

```
pip install -r requirements.txt
streamlit run app.py
```

Or double-click `run_dashboard.bat` (Windows) / `run_dashboard.command` (Mac).

## Files

| File | What it is |
|------|------------|
| `app.py` | The dashboard: settings (Section 1), styling, data loading, ratios, then one block per tab (Section 7) |
| `redflags.py` | Beneish M-Score and the other red-flag tests |
| `forecast.py` | Scenario forecast, bad-case stress test, trend regression |
| `chatbot.py` | TitanBot — rule-based, no API key needed |
| `showcase.py` | Product drawings and facts for the "Why Titan" page |
| `data/titan_financials.csv` | P&L, balance sheet, cash flow, FY17–FY26 (₹ crore) |
| `data/titan_segments.csv` | Segment revenue and profit |
| `data/titan_shareholding.csv` | Shareholding pattern |
| `data/source_register.csv` | Where every number came from (shown in the Data tab) |
| `data/crosscheck.csv` | Screener.in cross-check — type Screener's values in the `screener` column |
| `data/Titan_Financials_FY17_FY26.xlsx` | The submission data file: all data, ratios and red flags as Excel formulas, checks, and a Sources sheet |

## Notes

* Annual reports up to FY2020-21 are in ₹ lakhs; lakhs ÷ 100 = crore.
* FY17–FY18 revenue is net of excise duty (pre-GST). Segment profit is before exceptional items.
* Titan reports the change in "gold on loan" inside operating cash flow; the dashboard shows CFO with and without it.
* Red-flag results are screening signals — a "warning sign" or "needs checking", never a conclusion.
* For academic use only. Not investment advice.
