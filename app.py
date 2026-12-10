"""
=====================================================================
  TITAN COMPANY LIMITED  -  Financial Insights Dashboard
  Built with Python:  Streamlit (web app)  +  Plotly (interactive charts)
                      +  yfinance (live NSE share price)
=====================================================================

HOW TO RUN (in a terminal / command prompt, inside this folder):
    pip install -r requirements.txt
    streamlit run app.py

HOW TO CHANGE THINGS:
  * All financial numbers are in the  data/  folder (CSV files - open them in Excel).
      - titan_financials.csv   -> P&L, balance sheet, cash flow (FY17 ... FY26)
      - titan_segments.csv     -> segment revenue & profit
      - titan_shareholding.csv -> shareholding pattern
    Add a new year?  Just add a new column (e.g. FY27) to every CSV - the
    dashboard picks it up automatically.
  * Colours, company name, your name etc. are in SECTION 1 below.
  * Every chart lives in its own small block inside SECTION 7 - search for
    the chart title to find it.

Numbers: consolidated, Rs crore, taken from Titan's Annual Reports
(FY2016-17 to FY2025-26). Share prices: Yahoo Finance via yfinance.
"""

import base64
import math
import warnings
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

import forecast as fc                   # 'Forecast' tab: scenario & trend forecasts + bad case
import redflags as rf                   # 'Red Flags' tab: Beneish M-Score, accruals, CFO/PAT, receivables
import showcase                         # 'Why Titan' tab: drawings, cards, facts
from chatbot import SUGGESTIONS, TitanBot  # 'Ask TitanBot' tab: the chatbot brain

# Hide harmless "this will change in a future version" messages from pandas / yfinance
warnings.simplefilter("ignore", FutureWarning)
warnings.simplefilter("ignore", DeprecationWarning)
try:
    from pandas.errors import Pandas4Warning
    warnings.simplefilter("ignore", Pandas4Warning)
except ImportError:
    pass

# =====================================================================
# SECTION 1: SETTINGS  (safe to edit)
# =====================================================================
COMPANY = "Titan Company Limited"
NSE_SYMBOL = "TITAN.NS"          # Yahoo Finance code for Titan on NSE
BENCHMARK_SYMBOL = "^NSEI"       # Nifty 50 index
BENCHMARK_NAME = "Nifty 50"
SHARES_OUTSTANDING_CR = 88.78    # number of shares, in crore (face value Rs 1)

PREPARED_BY = "Sarthak Mishra"   # <- your name (shown in the sidebar)
PROGRAMME = "PGDM (FM), FIIB"    # <- your programme / institute

DATA_DIR = Path(__file__).parent / "data"
IST = timezone(timedelta(hours=5, minutes=30))

# Colour palette (series colours are checked for colour-blind safety and read on light and dark backgrounds)
GOLD = "#B8862B"      # series 1 - Jewellery / Titan / main bars
BLUE = "#3987E5"      # series 2 - Watches / Nifty
AQUA = "#199E70"      # series 3 - EyeCare
VIOLET = "#9085E9"    # series 4 - Others
ACCENT = "#D4AF37"    # decorative gold (lines, borders, headings)
# Chart text colours are left to Streamlit's light / dark theme (None = follow the theme),
# so every chart switches automatically when the viewer changes the theme.
INK = None            # main chart text
INK2 = None           # secondary chart text
MUTED = None          # axis labels
SURFACE = "rgba(0,0,0,0)"          # marker / slice outlines (transparent works on both themes)
HATCH = "rgba(184,134,43,0.95)"    # hatching on forecast bars (gold stripes show on light and dark)
NEUTRAL = "rgba(140,128,110,0.45)" # reference lines that must show on light and dark
GOOD, WARN, BAD = "#1A8F3C", "#E09A12", "#CC3333"   # status colours only

SEGMENT_COLORS = {
    "Jewellery": GOLD,
    "Watches & Wearables": BLUE,
    "EyeCare": AQUA,
    "Others": VIOLET,
}

FY_LONG = {f"FY{n:02d}": f"FY20{n-1:02d}-{n:02d}" for n in range(15, 40)}


def fy_end_date(fy: str) -> pd.Timestamp:
    """'FY26' -> 31 March 2026"""
    return pd.Timestamp(2000 + int(fy[2:]), 3, 31)


# =====================================================================
# SECTION 2: PAGE SETUP & LOOK
# =====================================================================
st.set_page_config(
    page_title="Titan · Financial Insights",
    page_icon="⌚",
    layout="wide",
    initial_sidebar_state="expanded",
)

def backdrop_watch_svg(opacity=0.12):
    """Big faint watch for the page background (original drawing)."""
    cx, cy, R = 200, 450, 150
    ticks = []
    for i in range(60):
        a = math.radians(i * 6)
        big = i % 5 == 0
        r1, r2 = (108, 128) if big else (122, 128)
        ticks.append(f'<line x1="{cx + r1*math.sin(a):.1f}" y1="{cy - r1*math.cos(a):.1f}" x2="{cx + r2*math.sin(a):.1f}" '
                     f'y2="{cy - r2*math.cos(a):.1f}" stroke="#B8862B" stroke-width="{6 if big else 1.6}" stroke-linecap="round"/>')
    rays = "".join(f'<line x1="{cx}" y1="{cy}" x2="{cx + 135*math.sin(math.radians(k*7.5)):.1f}" y2="{cy - 135*math.cos(math.radians(k*7.5)):.1f}" '
                   f'stroke="#C9A13F" stroke-width="0.6" opacity="0.35"/>' for k in range(48))
    def hand(deg, length, width, col, tail=18):
        a = math.radians(deg)
        x2, y2 = cx + length*math.sin(a), cy - length*math.cos(a)
        x1, y1 = cx - tail*math.sin(a), cy + tail*math.cos(a)
        return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{col}" stroke-width="{width}" stroke-linecap="round"/>'
    stitches_top = "".join(f'<line x1="132" y1="{y}" x2="132" y2="{y+9}" stroke="#E2C27A" stroke-width="2"/><line x1="268" y1="{y}" x2="268" y2="{y+9}" stroke="#E2C27A" stroke-width="2"/>' for y in range(10, 250, 18))
    stitches_bot = "".join(f'<line x1="132" y1="{y}" x2="132" y2="{y+9}" stroke="#E2C27A" stroke-width="2"/><line x1="268" y1="{y}" x2="268" y2="{y+9}" stroke="#E2C27A" stroke-width="2"/>' for y in range(660, 900, 18))
    holes = "".join(f'<ellipse cx="200" cy="{y}" rx="6" ry="4" fill="#5A4210"/>' for y in (760, 800, 840))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 900" width="400" height="900">
<defs>
 <linearGradient id="strap" x1="0" x2="1"><stop offset="0" stop-color="#6E4F17"/><stop offset=".5" stop-color="#9C7424"/><stop offset="1" stop-color="#6E4F17"/></linearGradient>
 <radialGradient id="case" cx="35%" cy="30%"><stop offset="0" stop-color="#FFF1BF"/><stop offset=".5" stop-color="#D4AF37"/><stop offset="1" stop-color="#7A5A12"/></radialGradient>
 <radialGradient id="dial" cx="45%" cy="38%"><stop offset="0" stop-color="#F7E7B4"/><stop offset="1" stop-color="#C9A13F"/></radialGradient>
</defs>
<g opacity="{opacity}">
 <path d="M122 0 H278 V285 Q278 305 258 310 H142 Q122 305 122 285 Z" fill="url(#strap)"/>
 <path d="M122 900 H278 V615 Q278 595 258 590 H142 Q122 595 122 615 Z" fill="url(#strap)"/>
 {stitches_top}{stitches_bot}{holes}
 <rect x="112" y="278" width="38" height="70" rx="12" fill="url(#case)"/><rect x="250" y="278" width="38" height="70" rx="12" fill="url(#case)"/>
 <rect x="112" y="552" width="38" height="70" rx="12" fill="url(#case)"/><rect x="250" y="552" width="38" height="70" rx="12" fill="url(#case)"/>
 <rect x="346" y="432" width="20" height="36" rx="6" fill="url(#case)"/>
 <circle cx="{cx}" cy="{cy}" r="{R+12}" fill="url(#case)"/>
 <circle cx="{cx}" cy="{cy}" r="{R-6}" fill="url(#dial)" stroke="#7A5A12" stroke-width="2"/>
 {rays}
 {''.join(ticks)}
 <text x="{cx}" y="{cy-52}" text-anchor="middle" font-family="Georgia, 'Times New Roman', serif" font-size="30" letter-spacing="7" fill="#5A4210" opacity="0.7">TITAN</text>
 <text x="{cx}" y="{cy+72}" text-anchor="middle" font-family="Arial, sans-serif" font-size="11" letter-spacing="4" fill="#6E4F17" opacity="0.6">SINCE 1984</text>
 {hand(-60, 72, 9, "#3A2A0C")}{hand(50, 108, 6, "#3A2A0C")}{hand(170, 118, 2.4, "#8A2B1D", 26)}
 <circle cx="{cx}" cy="{cy}" r="9" fill="#3A2A0C"/><circle cx="{cx}" cy="{cy}" r="3.5" fill="#E2C27A"/>
</g></svg>"""


def backdrop_watch_uri() -> str:
    """The watch drawing as a data URI for the CSS background."""
    return "data:image/svg+xml;base64," + base64.b64encode(backdrop_watch_svg().encode()).decode()


def svg_uri(svg: str) -> str:
    """Turn an SVG drawing into a data URI for CSS backgrounds."""
    return "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()


def hero_art_svg() -> str:
    """Gold line-art for the corners of the maroon header: watch rings, a diamond and sparkles (original drawing)."""
    ticks = "".join(f'<line x1="{200 + 58*math.cos(math.radians(a)):.1f}" y1="{58*math.sin(math.radians(a)):.1f}" '
                    f'x2="{200 + 66*math.cos(math.radians(a)):.1f}" y2="{66*math.sin(math.radians(a)):.1f}" stroke-width="1.4"/>'
                    for a in range(90, 181, 15))
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 240" width="200" height="240">
<g opacity="0.34" fill="none" stroke="#F3DFA2" stroke-linecap="round" stroke-linejoin="round">
 <circle cx="200" cy="0" r="48" stroke-width="1.2"/><circle cx="200" cy="0" r="78" stroke-width="0.8" stroke-dasharray="2 6"/>
 <circle cx="200" cy="0" r="96" stroke-width="0.6"/>{ticks}
 <path d="M150 222 l-24 -26 h48 z" stroke-width="1.8"/><path d="M126 196 l10 -13 h28 l10 13" stroke-width="1.8"/>
 <path d="M136 183 l14 13 l14 -13 M150 196 v26" stroke-width="1.1"/>
 <path d="M96 200 l3 8 l8 3 l-8 3 l-3 8 l-3 -8 l-8 -3 l8 -3 z" stroke-width="1.1"/>
 <path d="M186 140 l2.5 6 l6 2.5 l-6 2.5 l-2.5 6 l-2.5 -6 l-6 -2.5 l6 -2.5 z" stroke-width="1"/>
</g></svg>"""


def lattice_svg() -> str:
    """Very faint diamond lattice for the page background."""
    return """<svg xmlns="http://www.w3.org/2000/svg" width="34" height="34" viewBox="0 0 34 34">
<path d="M17 4 L22 17 L17 30 L12 17 Z" fill="none" stroke="#B8862B" stroke-width="0.7" opacity="0.10"/>
<circle cx="0" cy="0" r="1.2" fill="#B8862B" opacity="0.10"/><circle cx="34" cy="34" r="1.2" fill="#B8862B" opacity="0.10"/>
</svg>"""


# Line icons (original, 24 x 24) used on KPI cards and tab banners
ICONS = {
    "rupee":    '<path d="M6 4h12M6 9h12M9 4a5 5 0 0 1 0 10H6l9 7"/>',
    "trend":    '<path d="M3 17l6-6 4 4 8-8"/><path d="M14 7h7v7"/>',
    "trenddn":  '<path d="M3 7l6 6 4-4 8 8"/><path d="M14 17h7v-7"/>',
    "percent":  '<path d="M19 5L5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
    "pie":      '<path d="M12 3v9h9"/><circle cx="12" cy="12" r="9"/>',
    "layers":   '<path d="M12 3l9 5-9 5-9-5 9-5z"/><path d="M3 13l9 5 9-5"/>',
    "coins":    '<ellipse cx="12" cy="6" rx="7" ry="3"/><path d="M5 6v6c0 1.7 3.1 3 7 3s7-1.3 7-3V6"/><path d="M5 12v6c0 1.7 3.1 3 7 3s7-1.3 7-3v-6"/>',
    "gift":     '<rect x="3" y="8" width="18" height="5" rx="1"/><path d="M5 13v8h14v-8M12 8v13"/><path d="M12 8C10 3 6 4 7.5 6.5S12 8 12 8zM12 8c2-5 6-4 4.5-1.5S12 8 12 8z"/>',
    "scale":    '<path d="M12 3v18M6 21h12M4 7h16"/><path d="M4 7l-2.5 6a3 3 0 0 0 5 0L4 7zM20 7l-2.5 6a3 3 0 0 0 5 0L20 7z"/>',
    "shield":   '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3z"/><path d="M8.5 12l2.5 2.5 4.5-5"/>',
    "wallet":   '<rect x="3" y="6" width="18" height="14" rx="2"/><path d="M16 13h5M3 10h18"/><path d="M6 6l9-3 2 3"/>',
    "box":      '<path d="M3 7l9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7M12 11v10"/>',
    "search":   '<circle cx="10.5" cy="10.5" r="6.5"/><path d="M15.5 15.5L21 21"/>',
    "bolt":     '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/>',
    "building": '<path d="M3 21h18M5 21V8l7-5 7 5v13M9 21v-6h6v6"/>',
    "bank":     '<path d="M3 9l9-6 9 6M5 9v9M9.5 9v9M14.5 9v9M19 9v9M3 21h18"/>',
    "pulse":    '<path d="M3 12h4l3-7 4 14 3-7h4"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "diamond":  '<path d="M6 3h12l4 6-10 12L2 9l4-6z"/><path d="M2 9h20M8.5 3L12 21 15.5 3"/>',
    "watch":    '<circle cx="12" cy="12" r="6"/><path d="M9 6.5L10 2h4l1 4.5M9 17.5l1 4.5h4l1-4.5M12 9.5V12l1.8 1.2"/>',
    "eye":      '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "tag":      '<path d="M3 12V3h9l9 9-9 9-9-9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    "sparkle":  '<path d="M12 3l2.2 5.8L20 11l-5.8 2.2L12 19l-2.2-5.8L4 11l5.8-2.2L12 3z"/>',
    "bars":     '<path d="M3 21h18"/><rect x="5" y="11" width="3.2" height="8" rx="0.6"/><rect x="10.4" y="6" width="3.2" height="13" rx="0.6"/><rect x="15.8" y="14" width="3.2" height="5" rx="0.6"/>',
    "chart":    '<path d="M3 3v18h18"/><path d="M7 15l4-5 3 3 5-6"/>',
    "compass":  '<circle cx="12" cy="12" r="9"/><path d="M15.5 8.5l-2 5-5 2 2-5 5-2z"/>',
    "heart":    '<path d="M12 20s-8-4.6-8-10.5A4.5 4.5 0 0 1 12 6a4.5 4.5 0 0 1 8 3.5C20 15.4 12 20 12 20z"/><path d="M7 12h3l1.5-2.5 2 4 1.2-1.5H17"/>',
    "flag":     '<path d="M5 21V4M5 4h11l-2 4 2 4H5"/>',
    "database": '<ellipse cx="12" cy="5.5" rx="8" ry="3"/><path d="M4 5.5v13c0 1.7 3.6 3 8 3s8-1.3 8-3v-13M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
}


def svg_icon(name: str) -> str:
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONS.get(name, ICONS["sparkle"])}</svg>')


def icon_for(label: str) -> str:
    """Pick a KPI icon from the card's label."""
    l = label.lower()
    rules = [("m-score", "search"), ("beneish", "search"), ("breaking", "bolt"), ("interest", "shield"),
             ("debt", "scale"), ("borrowing", "scale"), ("inventory", "box"), ("cash", "wallet"), ("cfo", "wallet"),
             ("dividend", "gift"), ("eps", "coins"), ("investment", "coins"), ("gain", "coins"),
             ("ebitda margin", "pie"), ("net margin", "pie"), ("margin", "pie"), ("ebitda", "layers"),
             ("return on equity", "percent"), ("roe", "percent"), ("roce", "percent"),
             ("jewellery", "diamond"), ("watches", "watch"), ("eyecare", "eye"), ("others", "tag"),
             ("equity", "building"), ("volatility", "pulse"), ("fall", "trenddn"), ("52-week", "calendar"),
             ("profit", "trend"), ("revenue", "rupee"), ("return", "trend"), ("growth", "trend"), ("cagr", "trend")]
    for key, name in rules:
        if key in l:
            return name
    return "sparkle"


def banner_art(kind: str) -> str:
    """Small decorative drawing on the right of each tab banner."""
    g, m, lt = "#C9962B", "#7A1F2E", "#F1DFA6"
    if kind == "bars":
        hs = [18, 24, 22, 30, 36, 44, 54]
        bars = "".join(f'<rect x="{8 + i*24}" y="{60-h}" width="15" height="{h}" rx="3" fill="{g}" opacity="{0.45 + i*0.08:.2f}"/>' for i, h in enumerate(hs))
        pts = " ".join(f"{15 + i*24},{52 - h*0.75:.0f}" for i, h in enumerate(hs))
        dots = "".join(f'<circle cx="{15 + i*24}" cy="{52 - h*0.75:.0f}" r="2.6" fill="{m}"/>' for i, h in enumerate(hs))
        body = f'{bars}<polyline points="{pts}" fill="none" stroke="{m}" stroke-width="2.2"/>{dots}'
    elif kind == "ring":
        segs, start, body = [(0.91, g), (0.06, "#3987E5"), (0.01, "#199E70"), (0.02, "#9085E9")], -90.0, ""
        for frac, col in segs:
            a0, a1 = math.radians(start), math.radians(start + frac * 360 - 2)
            large = 1 if frac > 0.5 else 0
            x0, y0, x1, y1 = 120 + 26*math.cos(a0), 32 + 26*math.sin(a0), 120 + 26*math.cos(a1), 32 + 26*math.sin(a1)
            body += f'<path d="M{x0:.1f} {y0:.1f} A26 26 0 {large} 1 {x1:.1f} {y1:.1f}" fill="none" stroke="{col}" stroke-width="9"/>'
            start += frac * 360
        body += (f'<path d="M30 20 h18 l6 9 -15 18 -15 -18 z" fill="{lt}" stroke="{g}" stroke-width="1.6"/>'
                 f'<path d="M24 29 h30 M36 20 l3 27 3 -27" stroke="{g}" stroke-width="1"/>'
                 f'<circle cx="185" cy="18" r="3" fill="{g}"/><circle cx="185" cy="32" r="3" fill="#3987E5"/><circle cx="185" cy="46" r="3" fill="#199E70"/>')
    elif kind == "scale":
        body = (f'<rect x="40" y="8" width="44" height="52" rx="4" fill="{lt}" stroke="{g}" stroke-width="1.4"/>'
                f'<rect x="40" y="34" width="44" height="26" rx="4" fill="{g}" opacity="0.65"/>'
                f'<rect x="110" y="8" width="44" height="52" rx="4" fill="{lt}" stroke="{m}" stroke-width="1.4"/>'
                f'<rect x="110" y="22" width="44" height="18" fill="{m}" opacity="0.55"/><rect x="110" y="40" width="44" height="20" rx="4" fill="{m}" opacity="0.8"/>'
                f'<text x="97" y="40" text-anchor="middle" font-family="Georgia,serif" font-size="18" fill="{g}">=</text>')
    elif kind == "gauge":
        def arc(a0, a1, col):
            p0 = (100 + 44*math.cos(math.radians(a0)), 58 - 44*math.sin(math.radians(a0)))
            p1 = (100 + 44*math.cos(math.radians(a1)), 58 - 44*math.sin(math.radians(a1)))
            return f'<path d="M{p0[0]:.1f} {p0[1]:.1f} A44 44 0 0 1 {p1[0]:.1f} {p1[1]:.1f}" fill="none" stroke="{col}" stroke-width="9" stroke-linecap="round"/>'
        body = (arc(180, 122, "#CC3333") + arc(116, 64, "#E09A12") + arc(58, 0, "#1A8F3C")
                + f'<line x1="100" y1="58" x2="{100 + 34*math.cos(math.radians(40)):.1f}" y2="{58 - 34*math.sin(math.radians(40)):.1f}" stroke="{m}" stroke-width="3" stroke-linecap="round"/>'
                + f'<circle cx="100" cy="58" r="5" fill="{m}"/>')
    elif kind == "candles":
        cs = [(10, 30, 40, 22, 46, 1), (32, 26, 34, 20, 40, 0), (54, 22, 30, 16, 36, 1), (76, 18, 28, 12, 32, 1),
              (98, 22, 30, 16, 34, 0), (120, 14, 24, 8, 28, 1), (142, 10, 20, 4, 24, 1), (164, 8, 16, 2, 20, 1)]
        body = ""
        for x, top, bot, hi, lo, up in cs:
            col = "#1A8F3C" if up else "#CC3333"
            body += f'<line x1="{x+6}" y1="{hi+8}" x2="{x+6}" y2="{lo+14}" stroke="{col}" stroke-width="1.4"/><rect x="{x}" y="{top+8}" width="12" height="{bot-top+6}" rx="2" fill="{col}" opacity="0.85"/>'
    elif kind == "flags":
        body = "".join(f'<circle cx="{18 + i*26}" cy="32" r="9" fill="{c}" opacity="0.85"/>' for i, c in
                       enumerate(["#1A8F3C", "#1A8F3C", "#E09A12", "#1A8F3C", "#CC3333", "#E09A12"]))
        body += f'<circle cx="170" cy="28" r="15" fill="none" stroke="{m}" stroke-width="3"/><line x1="181" y1="39" x2="194" y2="52" stroke="{m}" stroke-width="4" stroke-linecap="round"/>'
    elif kind == "dials":
        body = ""
        for i, (val, col) in enumerate([(0.8, "#1A8F3C"), (0.55, g), (0.35, m)]):
            cx = 32 + i * 66
            body += f'<circle cx="{cx}" cy="34" r="24" fill="none" stroke="{lt}" stroke-width="7"/>'
            a = math.radians(-90 + val * 360)
            large = 1 if val > 0.5 else 0
            body += (f'<path d="M{cx} 10 A24 24 0 {large} 1 {cx + 24*math.cos(a):.1f} {34 + 24*math.sin(a):.1f}" fill="none" '
                     f'stroke="{col}" stroke-width="7" stroke-linecap="round"/>')
    elif kind == "grid":
        body = ""
        for r in range(4):
            y = 8 + r * 14
            body += f'<rect x="6" y="{y}" width="150" height="10" rx="3" fill="{lt if r else g}" opacity="{0.9 if r else 0.7}"/>'
            if r:
                body += f'<path d="M166 {y+5} l4 4 l8 -9" fill="none" stroke="#1A8F3C" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/>'
    else:
        body = ""
    return f'<svg viewBox="0 0 200 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">{body}</svg>'


def tab_banner(icon_name: str, title: str, text: str, art: str = ""):
    st.markdown(f'<div class="tab-banner"><div class="tb-icon">{svg_icon(icon_name)}</div>'
                f'<div><div class="tb-title">{title}</div><div class="tb-sub">{text}</div></div>'
                f'<div class="tb-art">{banner_art(art) if art else ""}</div></div>', unsafe_allow_html=True)


def mini_watch_svg() -> str:
    """Small static watch for the sidebar brand card."""
    ticks = "".join(f'<line x1="{30 + 18*math.sin(math.radians(i*30)):.1f}" y1="{30 - 18*math.cos(math.radians(i*30)):.1f}" '
                    f'x2="{30 + 21*math.sin(math.radians(i*30)):.1f}" y2="{30 - 21*math.cos(math.radians(i*30)):.1f}" '
                    f'stroke="#E9CF85" stroke-width="1.6" stroke-linecap="round"/>' for i in range(12))
    return f"""<svg viewBox="0 0 60 60" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
<defs><linearGradient id="mwb" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#F6E3A1"/><stop offset=".5" stop-color="#C8972F"/><stop offset="1" stop-color="#6E4F17"/></linearGradient></defs>
<circle cx="30" cy="30" r="28" fill="url(#mwb)"/><circle cx="30" cy="30" r="24" fill="#16110B"/>{ticks}
<line x1="30" y1="30" x2="21" y2="22" stroke="#FFF6E0" stroke-width="2.6" stroke-linecap="round"/>
<line x1="30" y1="30" x2="40" y2="17" stroke="#FFF6E0" stroke-width="1.8" stroke-linecap="round"/>
<circle cx="30" cy="30" r="2.2" fill="#D4AF37"/></svg>"""


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@500;600;700;800&family=Inter:wght@400;500;600;700;800&display=swap');

/* =====================================================================
   THEME - bright "jewellery boutique" look: warm white page, white cards,
   deep maroon and gold accents, dark text for easy reading.
   light-dark(LIGHT, DARK): the second value is only used if a viewer picks Dark in Settings.
   ===================================================================== */
.stApp {
    --t-bg:        light-dark(#FFFCF7, #100E0B);
    --t-side-1:    light-dark(#FFF6E6, #19150F);
    --t-side-2:    light-dark(#FFFDF9, #100E0B);
    --t-strong:    light-dark(#1A1209, #F6EBCD);   /* big numbers, titles */
    --t-ink:       light-dark(#231A10, #EDE6D8);   /* main text */
    --t-body:      light-dark(#3A3024, #CFC6B6);   /* paragraph text */
    --t-body2:     light-dark(#33291D, #D8CFBF);
    --t-ink2:      light-dark(#4F4335, #B9B0A0);   /* secondary text */
    --t-soft:      light-dark(#5A4E40, #A99D86);
    --t-soft2:     light-dark(#5F5346, #9E9584);
    --t-muted:     light-dark(#6A5E50, #857C6E);   /* notes, captions */
    --t-gold-h:    light-dark(#7A1F2E, #F1DFA6);   /* headings: maroon on light */
    --t-gold-l:    light-dark(#8A6418, #C9B37A);   /* gold labels */
    --t-gold-c:    light-dark(#6B4E12, #E6D9B5);   /* gold chip text */
    --t-gold-tab:  light-dark(#FFFFFF, #F3E3B0);   /* selected tab text */
    --t-tab-sel:   light-dark(#7A1F2E, rgba(212,175,55,0.16));
    --t-maroon:    light-dark(#7A1F2E, #E39AA6);
    --t-fact:      light-dark(#231A10, #F1E7CF);
    --t-accent:    light-dark(#B8862B, #D4AF37);
    --t-card:      light-dark(#FFFFFF, rgba(255,255,255,0.035));
    --t-card-2:    light-dark(#FFFFFF, rgba(255,255,255,0.035));
    --t-card-3:    light-dark(#FFFDF9, rgba(255,255,255,0.015));
    --t-tint:      light-dark(#FFF5E2, rgba(212,175,55,0.06));
    --t-icon-bg:   light-dark(#FBEFD6, rgba(212,175,55,0.14));
    --t-border:    light-dark(#EADFCB, rgba(237,230,216,0.09));
    --t-line:      light-dark(#F1E8DA, rgba(237,230,216,0.06));
    --t-gold-bd:   light-dark(rgba(184,134,43,0.40), rgba(212,175,55,0.22));
    --t-gold-bd2:  light-dark(rgba(184,134,43,0.50), rgba(212,175,55,0.30));
    --t-gold-bd3:  light-dark(rgba(184,134,43,0.30), rgba(212,175,55,0.14));
    --t-shadow:    light-dark(rgba(80,50,10,0.09), rgba(0,0,0,0));
    --t-shadow2:   light-dark(rgba(80,50,10,0.16), rgba(0,0,0,0.35));
    --t-ok:        light-dark(#13732B, #5BD15B);
    --t-chk:       light-dark(#8A5A00, #FFC64D);
    --t-warn:      light-dark(#B42323, #FF7A7A);
    --t-na:        light-dark(#5F5445, #B9B0A0);
    --t-up-bg:     light-dark(#E5F4E8, rgba(91,209,91,0.12));
    --t-down-bg:   light-dark(#FBE7E7, rgba(255,122,122,0.12));
    --t-veil:      light-dark(rgba(255,252,247,0), rgba(16,14,11,0.55));   /* softens the background watch in dark mode */
}

html, body, .stApp, .stMarkdown, p, li, label, input, textarea, button,
[data-testid="stWidgetLabel"], [data-testid="stMarkdownContainer"] {
    font-family: 'Inter', system-ui, sans-serif;
}
.stApp {
    background:
      linear-gradient(var(--t-veil), var(--t-veil)) fixed,
      url("__BACKDROP_WATCH__") right -70px top 150px / 380px auto no-repeat fixed,
      url("__LATTICE__") repeat,
      radial-gradient(1000px 480px at 0% -10%, rgba(212,175,55,0.13), transparent 60%),
      radial-gradient(900px 460px at 100% -12%, rgba(122,31,46,0.07), transparent 60%),
      var(--t-bg);
}
@media (max-width: 900px) { .stApp { background-size: auto, 260px auto, auto, auto, auto, auto; background-position: 0 0, right -110px top 80px, 0 0, 0 0, 0 0, 0 0; } }
.block-container { padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1440px; }
h1, h2, h3, h4 { font-family: 'Playfair Display', Georgia, serif !important; letter-spacing: .1px; }
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, var(--t-side-1) 0%, var(--t-side-2) 100%);
    border-right: 1px solid var(--t-gold-bd3);
}
[data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 { color: var(--t-gold-h); font-weight: 700; }
[data-testid="stSidebar"] h2 { font-size: 1.35rem; }
[data-testid="stSidebar"] h3 { font-size: 1.1rem; }

/* ---------- sidebar brand card ---------- */
.side-brand { display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 16px; margin: 0 0 14px 0;
              background: linear-gradient(120deg, #4A0F1A 0%, #7A1F2E 60%, #9C3A2A 100%);
              border: 1px solid rgba(212,175,55,0.55); box-shadow: 0 8px 22px rgba(74,15,26,0.22); }
.side-brand svg { width: 46px; height: 46px; flex: 0 0 auto; }
.side-brand .sb-name { font-family: 'Playfair Display', Georgia, serif; font-size: 1.2rem; font-weight: 700; color: #FFF6E0; letter-spacing: .14em; }
.side-brand .sb-sub { font-size: .72rem; color: #F3DFA2; letter-spacing: .04em; }

/* ---------- tabs: a white bar with pill buttons (Streamlit 1.68 tab markup) ---------- */
.stTabs [role="tablist"] { display: flex; gap: 4px; flex-wrap: wrap; overflow-x: visible; row-gap: 4px; padding: 6px; border-radius: 16px;
    background: var(--t-card); border: 1px solid var(--t-border); box-shadow: 0 4px 18px var(--t-shadow); }
.stTabs [data-testid="stTab"] { height: 40px; padding: 0 13px; border-radius: 11px; color: var(--t-ink2); font-weight: 600;
    font-size: 0.88rem; transition: background .15s, color .15s; display: flex; align-items: center; }
.stTabs [data-testid="stTab"] p { font-weight: 600; font-size: 0.88rem; color: inherit; }
.stTabs [data-testid="stTab"]:hover { background: var(--t-tint); color: var(--t-strong); }
.stTabs [data-testid="stTab"][aria-selected="true"] { background: var(--t-tab-sel); color: var(--t-gold-tab);
    box-shadow: 0 4px 12px var(--t-shadow2); }
.stTabs [data-testid="stTab"][aria-selected="true"] p { color: var(--t-gold-tab); }
.stTabs .react-aria-SelectionIndicator { display: none; }
.stTabs [data-testid="stTabPanel"] { padding-top: 14px; }

/* ---------- hero: maroon banner with gold line-art ---------- */
.hero { position: relative; overflow: hidden; display: flex; gap: 22px; align-items: center; padding: 20px 24px; border-radius: 20px;
        background: url("__HERO_ART__") right 0 top 0 / auto 100% no-repeat,
                    radial-gradient(520px 240px at 82% 0%, rgba(243,223,162,0.30), transparent 62%),
                    linear-gradient(118deg, #43101A 0%, #7A1F2E 52%, #9A3A2B 100%);
        border: 1px solid rgba(212,175,55,0.60); min-height: 156px; box-shadow: 0 14px 34px rgba(74,15,26,0.24); }
.hero > div { position: relative; z-index: 1; }
.hero svg.watch { width: 122px; height: 122px; flex: 0 0 auto; filter: drop-shadow(0 8px 16px rgba(0,0,0,0.45)); position: relative; z-index: 1; }
.eyebrow { font-size: 0.72rem; letter-spacing: 0.22em; color: var(--t-gold-l); text-transform: uppercase; font-weight: 700; }
.hero .eyebrow { color: #F3DFA2; }
.hero-title { font-family: 'Playfair Display', Georgia, serif; font-size: 2.6rem; line-height: 1.08;
              color: #FFFFFF; margin: 4px 0 4px 0; font-weight: 700; text-shadow: 0 2px 10px rgba(0,0,0,0.18); }
.hero-sub { color: rgba(255,246,228,0.90); font-size: 0.98rem; }
.chips { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 6px; }
.chip { font-size: 0.74rem; color: var(--t-gold-c); padding: 3px 10px; border-radius: 999px;
        border: 1px solid var(--t-gold-bd2); background: var(--t-tint); font-weight: 500; }
.hero .chip { color: #FFF1CC; border-color: rgba(243,223,162,0.55); background: rgba(255,255,255,0.10); }
@media (max-width: 640px) {
  .hero { flex-direction: column; align-items: flex-start; gap: 10px; padding: 16px 18px; background-size: auto 42%, auto, auto; }
  .hero svg.watch { width: 78px; height: 78px; }
  .hero-title { font-size: 2rem; }
}

/* ---------- live quote ---------- */
.quote { position: relative; overflow: hidden; padding: 16px 18px 16px 18px; border-radius: 20px; border: 1px solid var(--t-border);
         background: var(--t-card); min-height: 156px; box-shadow: 0 10px 28px var(--t-shadow); }
.quote::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 4px; background: linear-gradient(90deg, #7A1F2E, #D4AF37); }
.quote .q-top { display:flex; flex-direction: column; gap: 2px; }
.quote .q-label { font-size: 0.72rem; letter-spacing: .16em; text-transform: uppercase; color: var(--t-gold-h); font-weight: 700; }
.quote .q-live { font-size: 0.7rem; color: var(--t-ink2); }
.quote .q-dot { display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:5px; vertical-align: middle;
                animation: pulse 1.8s ease-in-out infinite; }
@keyframes pulse { 0%,100% { opacity: 1; } 50% { opacity: .25; } }
.quote .q-price { font-size: 2.2rem; font-weight: 800; color: var(--t-strong); margin-top: 4px; font-variant-numeric: tabular-nums; }
.quote .q-chg { font-size: 0.95rem; font-weight: 700; }
.quote .q-grid { display: grid; grid-template-columns: 1.35fr 0.85fr 1.2fr; gap: 6px 12px; margin-top: 10px; }
.quote .q-grid div { font-size: 0.72rem; color: var(--t-muted); }
.quote .q-grid b { display:block; font-size: 0.86rem; white-space: nowrap; color: var(--t-ink); font-weight: 600; font-variant-numeric: tabular-nums; }
.quote .note { color: var(--t-muted); }

/* ---------- tab banners (one illustrated header per tab) ---------- */
.tab-banner { position: relative; overflow: hidden; display: flex; align-items: center; gap: 16px; padding: 14px 18px; margin: 0 0 16px 0;
              border-radius: 18px; background: linear-gradient(100deg, var(--t-card) 0%, var(--t-card) 45%, var(--t-tint) 100%);
              border: 1px solid var(--t-gold-bd3); box-shadow: 0 6px 20px var(--t-shadow); }
.tab-banner .tb-icon { width: 54px; height: 54px; flex: 0 0 auto; border-radius: 16px; display: grid; place-items: center; color: #FFFFFF;
              background: linear-gradient(135deg, #7A1F2E 0%, #A8452F 55%, #D4AF37 100%); box-shadow: 0 6px 16px rgba(122,31,46,0.28); }
.tab-banner .tb-icon svg { width: 28px; height: 28px; }
.tab-banner .tb-title { font-family: 'Playfair Display', Georgia, serif; font-size: 1.55rem; font-weight: 700; color: var(--t-strong); line-height: 1.15; }
.tab-banner .tb-sub { color: var(--t-ink2); font-size: .92rem; margin-top: 2px; }
.tab-banner .tb-art { margin-left: auto; flex: 0 0 auto; height: 64px; }
.tab-banner .tb-art svg { height: 64px; width: auto; }
@media (max-width: 760px) { .tab-banner .tb-art { display: none; } .tab-banner .tb-title { font-size: 1.25rem; } }

/* ---------- KPI cards ---------- */
.kpi-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin: 6px 0 16px 0; }
.kpi { padding: 15px 15px 13px 15px; border-radius: 16px; background: var(--t-card);
       border: 1px solid var(--t-border); position: relative; overflow: hidden; box-shadow: 0 6px 18px var(--t-shadow);
       transition: transform .15s, box-shadow .15s; }
.kpi:hover { transform: translateY(-2px); box-shadow: 0 10px 24px var(--t-shadow2); }
.kpi::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px; background: linear-gradient(90deg, #7A1F2E, #D4AF37); }
.kpi .k-head { display: flex; align-items: flex-start; gap: 9px; min-height: 44px; }
.kpi .k-icon { width: 32px; height: 32px; flex: 0 0 auto; border-radius: 10px; display: grid; place-items: center;
               background: var(--t-icon-bg); color: var(--t-maroon); }
.kpi .k-icon svg { width: 18px; height: 18px; }
.kpi .k-label { font-size: 0.64rem; color: var(--t-ink2); text-transform: uppercase; letter-spacing: .045em; font-weight: 700; line-height: 1.35; padding-top: 1px; }
.kpi .k-value { font-size: 1.38rem; font-weight: 800; color: var(--t-strong); margin-top: 8px; font-variant-numeric: tabular-nums;
                white-space: nowrap; letter-spacing: -.01em; }
.kpi .k-unit { font-size: .72em; font-weight: 700; color: var(--t-ink2); margin-left: 3px; }
.kpi .k-delta { font-size: 0.78rem; font-weight: 700; margin-top: 6px; }
.kpi .k-chip { display: inline-block; padding: 1px 8px; border-radius: 999px; }
.kpi .k-chip.up { color: var(--t-ok); background: var(--t-up-bg); }
.kpi .k-chip.down { color: var(--t-warn); background: var(--t-down-bg); }
.kpi .k-delta span.k-vs, .kpi .k-note { color: var(--t-muted); font-weight: 500; font-size: 0.73rem; }
.kpi .k-note { margin-top: 5px; line-height: 1.4; }

/* ---------- generic cards ---------- */
.card { padding: 16px 18px; border-radius: 16px; background: var(--t-card);
        border: 1px solid var(--t-border); height: 100%; box-shadow: 0 6px 18px var(--t-shadow); margin-bottom: 8px; }
.card h4 { margin: 0 0 6px 0; color: var(--t-gold-h); font-size: 1.22rem; font-weight: 700; }
.card p, .card li { color: var(--t-body); font-size: 0.9rem; line-height: 1.6; }
.fact-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 10px; }
.fact { padding: 10px 12px; border-radius: 12px; background: var(--t-tint); border: 1px solid var(--t-gold-bd3); }
.fact .f-l { font-size: 0.68rem; color: var(--t-soft); text-transform: uppercase; letter-spacing: .08em; font-weight: 600; }
.fact .f-v { font-size: 0.98rem; color: var(--t-fact); font-weight: 700; margin-top: 2px; }

.verdict { padding: 16px 20px 16px 22px; border-radius: 16px; margin: 4px 0 14px 0; position: relative; overflow: hidden;
           background: linear-gradient(90deg, rgba(26,143,60,0.10), var(--t-card) 70%);
           border: 1px solid rgba(26,143,60,0.35); box-shadow: 0 6px 18px var(--t-shadow); }
.verdict::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 5px; background: #1A8F3C; }
.verdict.warn { background: linear-gradient(90deg, rgba(232,160,19,0.12), var(--t-card) 70%); border-color: rgba(232,160,19,0.40); }
.verdict.warn::before { background: #E09A12; }
.verdict.bad  { background: linear-gradient(90deg, rgba(204,51,51,0.12), var(--t-card) 70%); border-color: rgba(204,51,51,0.40); }
.verdict.bad::before { background: #CC3333; }
.verdict .v-title { font-family: 'Playfair Display', Georgia, serif; font-size: 1.32rem; color: var(--t-strong); font-weight: 700; }
.verdict .v-body { color: var(--t-body2); font-size: 0.93rem; line-height: 1.62; margin-top: 4px; }

.section-title { display: flex; align-items: center; gap: 10px; font-family: 'Playfair Display', Georgia, serif; font-size: 1.45rem;
                 color: var(--t-gold-h); margin: 22px 0 2px 0; font-weight: 700; }
.section-title::before { content: ""; width: 11px; height: 11px; flex: 0 0 auto; transform: rotate(45deg); border-radius: 2px;
                         background: linear-gradient(135deg, #F1D98C, #B8862B); box-shadow: 0 0 0 3px rgba(212,175,55,0.18); }
.section-title::after { content: ""; flex: 1 1 auto; height: 1px; margin-left: 6px; background: linear-gradient(90deg, var(--t-gold-bd2), transparent 70%); }
.section-sub { color: var(--t-soft2); font-size: 0.86rem; margin: 0 0 8px 21px; }
.note { color: var(--t-muted); font-size: 0.78rem; line-height: 1.5; }

.timeline { border-left: 2px solid var(--t-gold-bd); margin: 8px 0 0 8px; padding-left: 18px; }
.tl-item { position: relative; margin-bottom: 14px; }
.tl-item::before { content: ""; position: absolute; left: -25px; top: 5px; width: 10px; height: 10px; border-radius: 50%;
                   background: var(--t-maroon); box-shadow: 0 0 0 3px rgba(212,175,55,0.30); }
.tl-year { color: var(--t-gold-h); font-weight: 800; font-size: 0.82rem; letter-spacing: .06em; }
.tl-text { color: var(--t-body); font-size: 0.88rem; }

.score-row { display: grid; grid-template-columns: 28px 1.4fr 0.8fr 2.2fr; gap: 10px; align-items: center;
             padding: 10px 12px; border-bottom: 1px solid var(--t-line); }
.score-row:hover { background: var(--t-tint); }
.score-row .s-name { color: var(--t-ink); font-weight: 600; font-size: 0.9rem; }
.score-row .s-val { color: var(--t-strong); font-weight: 800; font-variant-numeric: tabular-nums; }
.score-row .s-why { color: var(--t-soft); font-size: 0.82rem; }

.brand-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(230px, 1fr)); gap: 12px; }
.brand { padding: 14px 16px; border-radius: 16px; background: var(--t-card); border: 1px solid var(--t-border); box-shadow: 0 6px 18px var(--t-shadow); }
.brand .b-head { display:flex; align-items:center; gap: 8px; font-weight: 700; color: var(--t-fact); }
.brand .b-dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
.brand .b-names { color: var(--t-body); font-size: 0.86rem; margin-top: 6px; line-height: 1.5; }

/* ---------- Streamlit parts: charts, tables, expanders and buttons sit on white cards ---------- */
/* each chart sits on a white card (the card is the chart's container, so Plotly keeps its full width) */
[data-testid="stElementContainer"]:has(> [data-testid="stFullScreenFrame"] > [data-testid="stPlotlyChart"]) { background: var(--t-card); border: 1px solid var(--t-border);
    border-radius: 16px; padding: 8px 10px 4px 10px; box-shadow: 0 6px 18px var(--t-shadow); }
[data-testid="stDataFrame"] { border-radius: 12px; box-shadow: 0 4px 14px var(--t-shadow); }
[data-testid="stExpander"] details { background: var(--t-card); border-radius: 14px; border-color: var(--t-border); box-shadow: 0 4px 14px var(--t-shadow); }
[data-testid="stExpander"] summary p { font-weight: 600; }
div[data-testid="stDownloadButton"] button, div[data-testid="stButton"] button {
    border: 1px solid var(--t-gold-bd2); background: var(--t-card); color: var(--t-gold-h); font-weight: 600;
    box-shadow: 0 2px 8px var(--t-shadow); }
div[data-testid="stDownloadButton"] button:hover, div[data-testid="stButton"] button:hover {
    border-color: var(--t-maroon); color: var(--t-maroon); background: var(--t-tint); }
[data-testid="stAlert"] { border-radius: 14px; }
footer { visibility: hidden; }
.theme-hint { font-size: 0.76rem; color: var(--t-ink2); padding: 7px 10px; border-radius: 10px;
              border: 1px dashed var(--t-gold-bd2); background: var(--t-tint); margin: 2px 0 10px 0; line-height: 1.45; }
.side-src { font-size: 0.78rem; color: var(--t-soft2); line-height: 1.55; }
.side-src b { color: var(--t-gold-h); }

/* ---------- status badges, red flags, summary, source register ---------- */
.badge { display:inline-block; padding: 2px 9px; border-radius: 999px; font-size: .72rem; font-weight: 700;
         letter-spacing: .02em; border: 1px solid; white-space: nowrap; }
.badge.ok   { color: var(--t-ok); border-color: rgba(26,143,60,.45);  background: var(--t-up-bg); }
.badge.chk  { color: var(--t-chk); border-color: rgba(232,160,19,.55); background: light-dark(#FFF3D6, rgba(250,178,25,.10)); }
.badge.warn { color: var(--t-warn); border-color: rgba(204,51,51,.50); background: var(--t-down-bg); }
.badge.na   { color: var(--t-na); border-color: var(--t-border); background: var(--t-card-3); }
.flag-card { padding: 14px 16px; border-radius: 16px; background: var(--t-card); position: relative; overflow: hidden;
             border: 1px solid var(--t-border); height: 100%; box-shadow: 0 6px 18px var(--t-shadow); }
.flag-card::before { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 3px; background: linear-gradient(90deg, #7A1F2E, #D4AF37); }
.flag-card .f-t { font-size: .7rem; color: var(--t-ink2); text-transform: uppercase; letter-spacing: .08em; font-weight: 700; }
.flag-card .f-v { font-size: 1.45rem; font-weight: 800; color: var(--t-strong); margin: 4px 0 6px 0; font-variant-numeric: tabular-nums; }
.flag-card .f-n { font-size: .8rem; color: var(--t-soft); line-height: 1.45; margin-top: 6px; }
.disclaimer { padding: 12px 16px; border-radius: 14px; border: 1px dashed rgba(232,160,19,.55);
              background: light-dark(#FFF8E6, rgba(250,178,25,.05)); color: var(--t-gold-c); font-size: .88rem; line-height: 1.55; margin: 4px 0 12px 0; }
.signal-row { display: grid; grid-template-columns: 1.1fr 0.9fr 2.6fr; gap: 12px; align-items: center;
              padding: 11px 14px; border-bottom: 1px solid var(--t-line); }
.signal-row:hover { background: var(--t-tint); }
.signal-row .s-name { color: var(--t-ink); font-weight: 600; font-size: .92rem; }
.signal-row .s-why { color: var(--t-soft); font-size: .84rem; line-height: 1.45; }
.final-view { padding: 18px 22px; border-radius: 18px; border: 1px solid var(--t-gold-bd); position: relative; overflow: hidden;
              background: linear-gradient(120deg, var(--t-tint), var(--t-card) 60%); box-shadow: 0 8px 22px var(--t-shadow); }
.final-view::before { content: ""; position: absolute; left: 0; top: 0; bottom: 0; width: 5px; background: linear-gradient(#7A1F2E, #D4AF37); }
.final-view h3 { margin: 0 0 6px 0; color: var(--t-strong); font-size: 1.5rem; }
.final-view p, .final-view li { color: var(--t-body2); font-size: .93rem; line-height: 1.62; }
.reg-wrap { overflow-x: auto; border: 1px solid var(--t-border); border-radius: 14px; background: var(--t-card); box-shadow: 0 6px 18px var(--t-shadow); }
table.reg { width: 100%; border-collapse: collapse; font-size: .82rem; }
table.reg th { text-align: left; color: var(--t-gold-h); font-weight: 700; padding: 10px 10px; background: var(--t-tint);
               border-bottom: 1px solid var(--t-gold-bd3); white-space: nowrap; }
table.reg td { color: var(--t-body2); padding: 8px 10px; border-bottom: 1px solid var(--t-line); vertical-align: top; line-height: 1.45; }
table.reg tr:hover td { background: var(--t-tint); }
table.reg td .reg-sub { color: var(--t-soft2); font-size: .76rem; margin-top: 2px; }
table.reg a { color: var(--t-gold-h); text-decoration: none; white-space: nowrap; font-weight: 600; }
</style>
"""
CSS = (CSS.replace("__BACKDROP_WATCH__", backdrop_watch_uri()).replace("__HERO_ART__", svg_uri(hero_art_svg()))
       .replace("__LATTICE__", svg_uri(lattice_svg())))
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(showcase.CSS, unsafe_allow_html=True)


# =====================================================================
# SECTION 3: LOAD DATA (from the CSV files in data/)
# =====================================================================
@st.cache_data
def load_financials():
    raw = pd.read_csv(DATA_DIR / "titan_financials.csv")
    years = [c for c in raw.columns if c.upper().startswith("FY")]
    fin = raw.set_index("key")[years].T.astype(float)   # rows = years, columns = line items
    fin.index.name = "year"
    labels = raw.set_index("key")[["label", "statement", "unit"]]
    return fin, labels, years


@st.cache_data
def load_segments():
    seg = pd.read_csv(DATA_DIR / "titan_segments.csv")
    return seg


@st.cache_data
def load_shareholding():
    sh = pd.read_csv(DATA_DIR / "titan_shareholding.csv").set_index("holder")
    return sh.astype(float)


FIN, LABELS, YEARS = load_financials()
SEG_RAW = load_segments()
SHARE = load_shareholding()


def seg_table(metric: str, fold_corporate: bool = True) -> pd.DataFrame:
    """Segment numbers as a table: rows = years, columns = segments."""
    t = SEG_RAW[SEG_RAW["metric"] == metric].set_index("segment")[YEARS].T.astype(float)
    if fold_corporate and "Corporate (unallocated)" in t.columns:
        t["Others"] = t["Others"] + t["Corporate (unallocated)"]
        t = t.drop(columns=["Corporate (unallocated)"])
    return t


# =====================================================================
# SECTION 4: CALCULATIONS  (ratios & derived numbers)
# =====================================================================
def compute_metrics(f: pd.DataFrame, exclude_bullion: bool) -> pd.DataFrame:
    m = f.copy()
    m["core_revenue"] = m["revenue"] - m["bullion_sales"]
    m["rev_base"] = m["core_revenue"] if exclude_bullion else m["revenue"]
    m["total_income"] = m["revenue"] + m["other_income"]

    m["gross_profit"] = m["revenue"] - m["cogs"]          # bullion is sold at ~cost, so GP is unaffected
    m["ebitda"] = m["revenue"] - m["cogs"] - m["employee_cost"] - m["other_expenses"]
    m["ebit"] = m["pbt"] + m["finance_cost"] + m["exceptional"]   # before interest, tax & one-offs

    m["gross_margin"] = m["gross_profit"] / m["rev_base"] * 100
    m["ebitda_margin"] = m["ebitda"] / m["rev_base"] * 100
    m["ebit_margin"] = m["ebit"] / m["rev_base"] * 100
    m["pat_margin"] = m["pat"] / m["rev_base"] * 100

    m["revenue_growth"] = m["rev_base"].pct_change() * 100
    m["ebitda_growth"] = m["ebitda"].pct_change() * 100
    m["pat_growth"] = m["pat"].pct_change() * 100
    m["eps_growth"] = m["eps"].pct_change() * 100

    avg_equity = ((m["total_equity"] + m["total_equity"].shift(1)) / 2).fillna(m["total_equity"])
    m["total_debt"] = m["borrowings"] + m["gold_on_loan"] + m["lease_liabilities"]
    m["capital_employed"] = m["total_equity"] + m["total_debt"]
    avg_ce = ((m["capital_employed"] + m["capital_employed"].shift(1)) / 2).fillna(m["capital_employed"])

    m["roe"] = m["pat"] / avg_equity * 100
    m["roce"] = m["ebit"] / avg_ce * 100
    m["roa"] = m["pat"] / m["total_assets"] * 100
    m["debt_equity"] = m["borrowings"] / m["total_equity"]
    m["debt_equity_all"] = m["total_debt"] / m["total_equity"]
    m["interest_coverage"] = m["ebit"] / m["finance_cost"]
    m["current_ratio"] = m["current_assets"] / m["current_liabilities"]
    m["inventory_days"] = m["inventories"] / m["cogs"] * 365
    m["receivable_days"] = m["trade_receivables"] / m["revenue"] * 365
    m["asset_turnover"] = m["revenue"] / m["total_assets"]
    m["fcf"] = m["cfo"] - m["capex"]
    m["cash_conversion"] = m["cfo"] / m["pat"] * 100
    m["payout_ratio"] = m["dps"] / m["eps"] * 100
    m["tax_rate"] = m["tax"] / m["pbt"] * 100
    m["bvps"] = m["total_equity"] / SHARES_OUTSTANDING_CR
    m["liquid_funds"] = m["cash"] + m["bank_balances"] + m["current_investments"]
    m["net_debt"] = m["borrowings"] - m["liquid_funds"]
    # added: extra ratios used by the new sections
    m["payable_days"] = m["trade_payables"] / m["cogs"] * 365
    m["cash_cycle"] = m["inventory_days"] + m["receivable_days"] - m["payable_days"]
    avg_assets = ((m["total_assets"] + m["total_assets"].shift(1)) / 2).fillna(m["total_assets"])
    m["dupont_margin"] = m["pat"] / m["revenue"] * 100             # profit per ₹100 of sales
    m["dupont_turnover"] = m["revenue"] / avg_assets                # sales per ₹1 of assets
    m["dupont_leverage"] = avg_assets / avg_equity                  # assets per ₹1 of equity
    m["debt_ebitda"] = m["total_debt"] / m["ebitda"]
    m["cfo_ex_gold"] = m["cfo"] - m["gold_loan_cfo"]               # CFO without gold-on-loan inflows
    return m


def cagr(first, last, years):
    try:
        if years <= 0 or first <= 0 or last <= 0:
            return np.nan
        return ((last / first) ** (1 / years) - 1) * 100
    except Exception:
        return np.nan


# =====================================================================
# SECTION 5: LIVE SHARE PRICE (Yahoo Finance via yfinance)
#   - downloads full daily history, refreshed every 15 minutes
#   - saves a copy in data/ so the dashboard still works offline
# =====================================================================
def _cache_file(symbol: str) -> Path:
    safe = "".join(ch for ch in symbol if ch.isalnum())
    return DATA_DIR / f"price_cache_{safe}.csv"


@st.cache_data(ttl=900, show_spinner=False)
def _download_history(symbol: str) -> pd.DataFrame:
    import yfinance as yf
    df = yf.Ticker(symbol).history(period="max", interval="1d", auto_adjust=False)
    if df is None or df.empty:
        raise ValueError("no data returned")
    df = df[["Open", "High", "Low", "Close", "Volume"]].copy()
    idx = pd.to_datetime(df.index)
    if getattr(idx, "tz", None) is not None:
        idx = idx.tz_localize(None)
    df.index = idx.normalize()
    df = df[~df.index.duplicated(keep="last")].dropna(subset=["Close"])
    return df


def load_price_history(symbol: str):
    """Returns (dataframe or None, status, message). status = live / saved / none"""
    cache = _cache_file(symbol)
    try:
        df = _download_history(symbol)
        try:
            df.to_csv(cache)
        except Exception:
            pass
        return df, "live", f"Live from Yahoo Finance · last trading day {df.index.max():%d %b %Y}"
    except Exception as err:
        if cache.exists():
            df = pd.read_csv(cache, index_col=0, parse_dates=True)
            saved = datetime.fromtimestamp(cache.stat().st_mtime)
            return df, "saved", (f"Could not reach Yahoo Finance, so showing prices saved on "
                                 f"{saved:%d %b %Y, %I:%M %p} (last trading day {df.index.max():%d %b %Y}).")
        return None, "none", str(err)


@st.cache_data(ttl=55, show_spinner=False)
def _download_quote(symbol: str) -> dict:
    import yfinance as yf
    fi = yf.Ticker(symbol).fast_info

    def grab(*names):
        for n in names:
            try:
                v = getattr(fi, n)
                if v is not None and not (isinstance(v, float) and math.isnan(v)):
                    return float(v)
            except Exception:
                continue
        return None

    last = grab("last_price")
    if last is None:
        raise ValueError("no live quote")
    return {
        "last": last,
        "prev": grab("previous_close", "regular_market_previous_close"),
        "day_high": grab("day_high"),
        "day_low": grab("day_low"),
        "year_high": grab("year_high"),
        "year_low": grab("year_low"),
        "time": datetime.now(IST),
        "live": True,
    }


def get_quote(symbol: str):
    try:
        return _download_quote(symbol)
    except Exception:
        df, status, _ = load_price_history(symbol)
        if df is None or len(df) < 2:
            return None
        last_year = df[df.index >= df.index.max() - pd.Timedelta(days=365)]
        return {
            "last": float(df["Close"].iloc[-1]), "prev": float(df["Close"].iloc[-2]),
            "day_high": float(df["High"].iloc[-1]), "day_low": float(df["Low"].iloc[-1]),
            "year_high": float(last_year["High"].max()), "year_low": float(last_year["Low"].min()),
            "time": df.index.max(), "live": False,
        }


# =====================================================================
# SECTION 6: SMALL HELPERS (number formats, chart style, cards)
# =====================================================================
def inr(x, decimals=0) -> str:
    """Indian number format: 384567.8 -> 3,84,568"""
    if x is None or (isinstance(x, (float, np.floating)) and (math.isnan(x) or math.isinf(x))):
        return "–"
    neg = x < 0
    s = f"{abs(x):.{decimals}f}"
    whole, frac = (s.split(".") + [""])[:2]
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    return ("-" if neg else "") + whole + (f".{frac}" if frac else "")


def crore(x, decimals=0) -> str:
    return f"₹{inr(x, decimals)} cr"


def pct(x, decimals=1) -> str:
    if x is None or (isinstance(x, (float, np.floating)) and math.isnan(x)):
        return "–"
    return f"{x:.{decimals}f}%"


PLOT_CONFIG = {
    "displaylogo": False,
    "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"],
    "toImageButtonOptions": {"format": "png", "scale": 2, "filename": "titan_chart"},
}


def style_fig(fig, title=None, height=380, ysuffix="", yprefix="", yfmt=None,
              legend=True, hovermode="x unified"):
    fig.update_layout(
        title=dict(text=title, x=0, xanchor="left", y=0.98, yanchor="top",
                   font=dict(family="Playfair Display, Georgia, serif", size=19, color=INK)) if title else None,
        height=height,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, system-ui, sans-serif", size=12.5, color=INK2),
        margin=dict(l=6, r=14, t=62 if title else 18, b=6),
        legend=dict(orientation="h", yanchor="top", y=-0.09, xanchor="left", x=0, traceorder="normal",
                    bgcolor="rgba(0,0,0,0)", font=dict(color=INK2, size=12)),
        hoverlabel=dict(bordercolor=ACCENT, font=dict(size=12.5)),
        hovermode=hovermode, showlegend=legend,
        bargap=0.34, bargroupgap=0.1, barcornerradius=4,
        uniformtext=dict(minsize=10, mode="hide"),
    )
    fig.update_xaxes(showgrid=False, linecolor="rgba(140,128,110,0.35)", tickfont=dict(color=INK2), ticks="")
    fig.update_yaxes(gridcolor="rgba(140,128,110,0.16)", zeroline=True, zerolinecolor="rgba(140,128,110,0.40)",
                     zerolinewidth=1, tickfont=dict(color=MUTED), ticksuffix=ysuffix, tickprefix=yprefix,
                     tickformat=yfmt)
    return fig


def show_chart(fig, key=None):
    try:
        st.plotly_chart(fig, width="stretch", theme="streamlit", config=PLOT_CONFIG, key=key)
    except TypeError:   # older Streamlit versions
        st.plotly_chart(fig, use_container_width=True, theme="streamlit", config=PLOT_CONFIG, key=key)


def show_table(df, **kwargs):
    kwargs.setdefault("height", 36 * (len(df) + 1) + 4)
    try:
        st.dataframe(df, width="stretch", **kwargs)
    except TypeError:
        st.dataframe(df, use_container_width=True, **kwargs)


def stretch_button(label, key=None):
    try:
        return st.button(label, key=key, width="stretch")
    except TypeError:   # older Streamlit versions
        return st.button(label, key=key, use_container_width=True)


def kpi(label, value, delta=None, good_when_up=True, note=None) -> str:
    d = ""
    if delta is not None and not (isinstance(delta, float) and math.isnan(delta)):
        up = delta >= 0
        good = up if good_when_up else not up
        arrow = "▲" if up else "▼"
        d = (f'<div class="k-delta"><span class="k-chip {"up" if good else "down"}">{arrow} {abs(delta):.1f}%</span> '
             f'<span class="k-vs">vs last year</span></div>')
    n = f'<div class="k-note">{note}</div>' if note else ""
    v = str(value)
    if v.endswith(" cr"):
        v = f'{v[:-3]}<span class="k-unit">cr</span>'
    return (f'<div class="kpi"><div class="k-head"><span class="k-icon">{svg_icon(icon_for(label))}</span>'
            f'<div class="k-label">{label}</div></div><div class="k-value">{v}</div>{d}{n}</div>')


def kpi_row(cards):
    st.markdown('<div class="kpi-grid">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def section(title, sub=None):
    st.markdown(f'<div class="section-title">{title}</div>' + (f'<div class="section-sub">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def watch_svg() -> str:
    """An original analog watch dial that shows the current Indian time and ticks live."""
    now = datetime.now(IST)
    s = now.second
    mnt = now.minute + s / 60
    hr = (now.hour % 12) + mnt / 60
    ticks = []
    for i in range(60):
        a = math.radians(i * 6)
        r1 = 41 if i % 5 == 0 else 44
        x1, y1 = 60 + r1 * math.sin(a), 60 - r1 * math.cos(a)
        x2, y2 = 60 + 46 * math.sin(a), 60 - 46 * math.cos(a)
        w = 2.2 if i % 5 == 0 else 0.7
        c = "#E9CF85" if i % 5 == 0 else "#7D6A45"
        ticks.append(f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>')
    return f"""
<svg class="watch" viewBox="0 0 120 120" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Analog watch showing Indian time">
  <style>
    .spin {{ transform-box: view-box; transform-origin: 60px 60px; }}
    .sec {{ animation: rot 60s steps(60) infinite; }}
    .min {{ animation: rot 3600s linear infinite; }}
    .hr  {{ animation: rot 43200s linear infinite; }}
    @keyframes rot {{ from {{ transform: rotate(0deg); }} to {{ transform: rotate(360deg); }} }}
  </style>
  <defs>
    <linearGradient id="bz" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#F6E3A1"/><stop offset="45%" stop-color="#C8972F"/><stop offset="100%" stop-color="#6E4F17"/>
    </linearGradient>
    <radialGradient id="dl" cx="50%" cy="38%" r="70%">
      <stop offset="0%" stop-color="#2C251B"/><stop offset="100%" stop-color="#0B0907"/>
    </radialGradient>
  </defs>
  <rect x="49" y="0" width="22" height="12" rx="3" fill="#6E4F17"/>
  <rect x="49" y="108" width="22" height="12" rx="3" fill="#6E4F17"/>
  <rect x="113" y="56" width="6" height="8" rx="2" fill="#C8972F"/>
  <circle cx="60" cy="60" r="55" fill="url(#bz)"/>
  <circle cx="60" cy="60" r="49" fill="url(#dl)" stroke="#3A2F1E" stroke-width="1"/>
  {''.join(ticks)}
  <text x="60" y="42" text-anchor="middle" font-family="Cormorant Garamond, Georgia, serif" font-size="8" fill="#E9CF85" letter-spacing="1.5">TITAN</text>
  <text x="60" y="84" text-anchor="middle" font-family="Inter, sans-serif" font-size="4.2" fill="#8C7A55" letter-spacing="1">IST · LIVE</text>
  <g transform="rotate({hr*30:.2f} 60 60)"><g class="spin hr"><line x1="60" y1="64" x2="60" y2="35" stroke="#EDE6D8" stroke-width="3.2" stroke-linecap="round"/></g></g>
  <g transform="rotate({mnt*6:.2f} 60 60)"><g class="spin min"><line x1="60" y1="66" x2="60" y2="22" stroke="#EDE6D8" stroke-width="2.2" stroke-linecap="round"/></g></g>
  <g transform="rotate({s*6:.2f} 60 60)"><g class="spin sec"><line x1="60" y1="70" x2="60" y2="17" stroke="#D4AF37" stroke-width="0.9" stroke-linecap="round"/><circle cx="60" cy="60" r="2.6" fill="#D4AF37"/></g></g>
  <circle cx="60" cy="60" r="1.1" fill="#100E0B"/>
</svg>"""


# =====================================================================
# SECTION 7: THE DASHBOARD
# =====================================================================

# ---------------- Sidebar (filters) ----------------
with st.sidebar:
    st.markdown(f'<div class="side-brand">{mini_watch_svg()}<div><div class="sb-name">TITAN</div>'
                f'<div class="sb-sub">Financial Insights<br>{YEARS[0]} – {YEARS[-1]} · ₹ crore</div></div></div>', unsafe_allow_html=True)
    st.markdown("## ⌚ Dashboard controls")
    yr_from, yr_to = st.select_slider(
        "Financial years to analyse",
        options=YEARS, value=(YEARS[0], YEARS[-1]),
        help="All charts, growth rates and the health check use this range.",
    )
    exclude_bullion = st.toggle(
        "Revenue excluding bullion sales", value=False,
        help=("Titan sometimes sells gold bars (bullion) at almost zero margin - e.g. ₹10,568 cr in FY26. "
              "Turn this on to see revenue and margins of the core business only."),
    )
    st.markdown("---")
    st.markdown("### Live market data")
    st.caption("Share price refreshes automatically every minute while the dashboard is open.")
    try:
        refresh = st.button("🔄 Refresh prices now", width="stretch")
    except TypeError:   # older Streamlit versions
        refresh = st.button("🔄 Refresh prices now", use_container_width=True)
    if refresh:
        _download_history.clear()
        _download_quote.clear()
        st.rerun()
    st.markdown("---")
    st.markdown(
        f"""<div class="side-src">
        <b>Data sources</b><br>
        • Financials: Titan Annual Reports FY2017-18 to FY2025-26 (consolidated statements & segment notes)<br>
        • Share price: Yahoo Finance (NSE: TITAN) via <code>yfinance</code><br>
        • Shareholding: quarterly filings on BSE<br><br>
        <b>Prepared by</b><br>{PREPARED_BY}<br>{PROGRAMME}<br><br>
        For academic use only. Not investment advice.
        </div>""",
        unsafe_allow_html=True,
    )

i0, i1 = YEARS.index(yr_from), YEARS.index(yr_to)
if i0 == i1:   # need at least two years for growth numbers
    i0 = max(0, i1 - 1)
SEL = YEARS[i0:i1 + 1]
M_ALL = compute_metrics(FIN, exclude_bullion)
M = M_ALL.loc[SEL]
LAST, FIRST = SEL[-1], SEL[0]
PREV = YEARS[YEARS.index(LAST) - 1] if YEARS.index(LAST) > 0 else None
N_YRS = len(SEL) - 1
REV_LABEL = "Revenue (excl. bullion)" if exclude_bullion else "Revenue from operations"


def yoy(col):
    if PREV is None:
        return None
    a, b = M_ALL.loc[PREV, col], M_ALL.loc[LAST, col]
    return (b / a - 1) * 100 if a else None


# ---------------- Header ----------------
h1, h2 = st.columns([2.15, 1], gap="medium")
with h1:
    st.markdown(
        f"""<div class="hero">{watch_svg()}
        <div>
          <div class="eyebrow">Tata Group company · NSE: TITAN · BSE: 500114</div>
          <div class="hero-title">Titan Company Limited</div>
          <div class="hero-sub">Financial Insights Dashboard &nbsp;·&nbsp; Jewellery · Watches · EyeCare · Lifestyle</div>
          <div class="chips">
            <span class="chip">{FY_LONG.get(FIRST, FIRST)} → {FY_LONG.get(LAST, LAST)}</span>
            <span class="chip">Consolidated · ₹ crore</span>
            <span class="chip">Source: Annual Reports</span>
            <span class="chip">Built with Python · Streamlit · Plotly</span>
          </div>
        </div></div>""",
        unsafe_allow_html=True,
    )


def live_quote_card():
    q = get_quote(NSE_SYMBOL)
    if q is None:
        st.markdown(
            """<div class="quote"><div class="q-label">Titan share price</div>
            <div class="q-price" style="font-size:1.2rem;margin-top:12px">Live price unavailable</div>
            <div class="note">Connect to the internet and press “Refresh prices now”.</div></div>""",
            unsafe_allow_html=True)
        return
    chg = q["last"] - q["prev"] if q["prev"] else 0.0
    chg_pct = chg / q["prev"] * 100 if q["prev"] else 0.0
    color = GOOD if chg >= 0 else BAD
    arrow = "▲" if chg >= 0 else "▼"
    mcap = q["last"] * SHARES_OUTSTANDING_CR
    pe = q["last"] / FIN.loc[YEARS[-1], "eps"]
    stamp = q["time"].strftime("%d %b %Y, %I:%M %p IST") if q["live"] else f"last close · {q['time']:%d %b %Y}"
    dot = GOOD if q["live"] else WARN
    st.markdown(
        f"""<div class="quote">
          <div class="q-top"><span class="q-label">Titan · NSE</span>
          <span class="q-live"><span class="q-dot" style="background:{dot}"></span>{'LIVE' if q['live'] else 'OFFLINE'} · {stamp}</span></div>
          <div class="q-price">₹{inr(q['last'], 2)}</div>
          <div class="q-chg" style="color:{color}">{arrow} ₹{abs(chg):,.2f} ({chg_pct:+.2f}%) <span style="color:var(--t-muted);font-weight:400">today</span></div>
          <div class="q-grid">
            <div>Market cap<b>₹{inr(mcap)} cr</b></div>
            <div>P/E ({YEARS[-1]} EPS)<b>{pe:.1f}x</b></div>
            <div>52-week range<b>{inr(q['year_low'])} – {inr(q['year_high'])}</b></div>
          </div>
        </div>""",
        unsafe_allow_html=True,
    )


if hasattr(st, "fragment"):
    live_quote_card = st.fragment(run_every=60)(live_quote_card)

with h2:
    live_quote_card()

st.write("")

# =====================================================================
# ADDED FOR THE TEAM PROJECT: Summary, Red Flags, bad case, source register
#   (defined here, used inside the tabs below)
# =====================================================================

RATIOS = {
    # name: (column, unit, higher_is_better, what it means)
    "Return on equity (ROE)": ("roe", "%", True, "Net profit ÷ average shareholders' equity. How much profit each ₹100 of owners' money earns."),
    "Return on capital employed (ROCE)": ("roce", "%", True, "EBIT ÷ average (equity + borrowings + gold on loan + leases). Return on all money used in the business."),
    "Return on assets (ROA)": ("roa", "%", True, "Net profit ÷ total assets."),
    "Gross margin": ("gross_margin", "%", True, "(Revenue − cost of goods) ÷ revenue."),
    "EBITDA margin": ("ebitda_margin", "%", True, "Operating profit before depreciation, interest & tax ÷ revenue."),
    "Net profit margin": ("pat_margin", "%", True, "Net profit ÷ revenue."),
    "Debt-to-equity (borrowings only)": ("debt_equity", "x", False, "Bank borrowings ÷ equity."),
    "Debt-to-equity (incl. gold loan & leases)": ("debt_equity_all", "x", False, "(Borrowings + gold on loan + lease liabilities) ÷ equity."),
    "Interest coverage": ("interest_coverage", "x", True, "EBIT ÷ interest cost. How many times profit covers interest."),
    "Current ratio": ("current_ratio", "x", True, "Current assets ÷ current liabilities. Short-term paying ability."),
    "Inventory days": ("inventory_days", " days", False, "Inventory ÷ cost of goods sold × 365."),
    "Receivable days": ("receivable_days", " days", False, "Trade receivables ÷ revenue × 365."),
    "Asset turnover": ("asset_turnover", "x", True, "Revenue ÷ total assets."),
    "Cash conversion (CFO ÷ PAT)": ("cash_conversion", "%", True, "Operating cash flow as a % of net profit."),
    "Dividend payout": ("payout_ratio", "%", None, "Dividend per share ÷ EPS."),
    "Effective tax rate": ("tax_rate", "%", None, "Tax ÷ profit before tax."),
    "EPS (₹)": ("eps", "₹", True, "Net profit per share."),
    "Book value per share (₹)": ("bvps", "₹", True, "Equity ÷ number of shares."),
}


def fmt_ratio(v, unit):
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return "–"
    if unit == "%":
        return f"{v:.1f}%"
    if unit == "x":
        return f"{v:.2f}x"
    if unit == "₹":
        return f"₹{v:.2f}"
    return f"{v:.0f}{unit}"


def badge(status):
    """Coloured pill for OK / Needs checking / Warning sign."""
    cls = {"OK": "ok", "Low": "ok", "Pass": "ok", "Strong": "ok", "Safe": "ok",
           "Needs checking": "chk", "Watch": "chk",
           "Warning sign": "warn", "Stress": "warn", "Weak": "warn"}.get(status, "na")
    return f'<span class="badge {cls}">{status}</span>'

# ---------- red-flag and stress-test numbers (used by the cockpit, red-flag and forecast pages) ----------
BEN = rf.beneish(FIN)                       # Beneish M-Score, every year from FY18
FLAGS = rf.red_flags(FIN)                   # accruals, CFO/PAT, receivables vs revenue growth


def stress_base():
    """Starting point for the bad-case stress test = the latest actual year."""
    L, P = FIN.iloc[-1], FIN.iloc[-2]
    core = L["revenue"] - L["bullion_sales"]
    ebitda = L["revenue"] - L["cogs"] - L["employee_cost"] - L["other_expenses"]
    debt = L["borrowings"] + L["gold_on_loan"] + L["lease_liabilities"]
    prev_debt = P["borrowings"] + P["gold_on_loan"] + P["lease_liabilities"]
    return {
        "revenue": core, "ebitda_margin": ebitda / core * 100, "other_income": L["other_income"],
        "dep": L["depreciation"], "debt": debt, "rate": L["finance_cost"] / ((debt + prev_debt) / 2) * 100,
        "equity": L["total_equity"], "cogs_pct": (L["cogs"] - L["bullion_sales"]) / core * 100,
        "inv_days": L["inventories"] / L["cogs"] * 365,
    }


STRESS_BASE = stress_base()


def grade3(value, good, okay, higher_better=True):
    """'Strong' / 'Watch' / 'Weak' for the cockpit signals."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "Watch"
    if higher_better:
        return "Strong" if value >= good else ("Watch" if value >= okay else "Weak")
    return "Strong" if value <= good else ("Watch" if value <= okay else "Weak")

def window_cagr(col, years_back):
    """CAGR of a column over the last `years_back` years ending in LAST (uses all available data)."""
    i_last = YEARS.index(LAST)
    i_first = i_last - years_back
    if i_first < 0:
        return np.nan
    return cagr(M_ALL.iloc[i_first][col], M_ALL.iloc[i_last][col], years_back)

def pl_extras():
    """Added: growth over 3/5/9-year windows and the 10-year summary table."""
    section("Growth over different windows", f"Average yearly growth (CAGR) ending {LAST}")
    items = [("Revenue", "rev_base"), ("EBITDA", "ebitda"), ("Net profit", "pat"), ("EPS", "eps"),
             ("Dividend per share", "dps"), ("Shareholders' equity", "total_equity"), ("Inventory", "inventories")]
    windows = [w for w in (3, 5, 9) if YEARS.index(LAST) - w >= 0]
    tbl = pd.DataFrame({f"{w} years": [window_cagr(c, w) for _, c in items] for w in windows},
                       index=[n for n, _ in items])
    show_table(tbl, column_config={c: st.column_config.NumberColumn(format="%.1f%%") for c in tbl.columns})
    st.markdown('<div class="note">The 5-year window starts in FY21, the COVID year, so it looks faster. '
                'Inventory growing faster than revenue means more cash is tied up in stock.</div>',
                unsafe_allow_html=True)

    section("Ten-year summary", "₹ crore · straight from the annual reports (consolidated)")
    lines = [("Revenue from operations", "revenue"), ("  of which bullion sales", "bullion_sales"),
             ("Other income", "other_income"), ("Cost of goods sold", "cogs"), ("Employee cost", "employee_cost"),
             ("Other expenses", "other_expenses"), ("EBITDA", "ebitda"), ("Depreciation", "depreciation"),
             ("Finance cost", "finance_cost"), ("Exceptional items", "exceptional"), ("Profit before tax", "pbt"),
             ("Tax", "tax"), ("Net profit", "pat"), ("EPS (₹)", "eps"), ("Dividend per share (₹)", "dps"),
             ("Revenue growth (%)", "revenue_growth"), ("Net profit growth (%)", "pat_growth"),
             ("EBITDA margin (%)", "ebitda_margin"), ("Net margin (%)", "pat_margin")]
    tbl = pd.DataFrame({y: [M_ALL.loc[y, c] for _, c in lines] for y in SEL}, index=[n for n, _ in lines])
    nice = tbl.copy().astype(object)
    for n, c in lines:
        dec = 2 if c in ("eps", "dps") else (1 if c.endswith(("growth", "margin")) else 0)
        nice.loc[n] = [("–" if pd.isna(v) else (f"{v:.{dec}f}" if dec else inr(v))) for v in tbl.loc[n]]
    show_table(nice)
    st.download_button("⬇️ Download this table (CSV)", tbl.round(2).to_csv().encode(), "titan_10yr_summary.csv",
                       "text/csv", key="perf_dl")

def health_extras():
    """Added: DuPont breakdown of ROE, plus debt & liquidity charts."""
    section("DuPont analysis: where does ROE come from?",
            "ROE = net margin × asset turnover × leverage (equity multiplier). Averages of opening & closing balances.")
    c1, c2 = st.columns([1.5, 1], gap="large")
    with c1:
        fig = make_subplots(rows=1, cols=3, subplot_titles=["Net margin (%)", "Asset turnover (x)", "Equity multiplier (x)"],
                            horizontal_spacing=0.07)
        for i, (col, color, fmtx) in enumerate([("dupont_margin", GOLD, ".1f"), ("dupont_turnover", BLUE, ".2f"),
                                                ("dupont_leverage", AQUA, ".2f")], start=1):
            fig.add_trace(go.Bar(x=SEL, y=M[col], marker_color=color, showlegend=False,
                                 hovertemplate=f"%{{x}}: %{{y:{fmtx}}}<extra></extra>"), row=1, col=i)
        style_fig(fig, None, height=320, legend=False, hovermode="closest")
        fig.update_annotations(font=dict(color=INK2, size=12))
        fig.update_xaxes(tickfont=dict(size=9), nticks=5)
        fig.update_layout(margin=dict(t=40))
        show_chart(fig, "h_dupont")
    with c2:
        d = M[["dupont_margin", "dupont_turnover", "dupont_leverage", "roe"]].copy()
        d.columns = ["Margin %", "Turnover", "Leverage", "ROE %"]
        show_table(d, column_config={"Margin %": st.column_config.NumberColumn(format="%.1f"),
                                     "Turnover": st.column_config.NumberColumn(format="%.2f"),
                                     "Leverage": st.column_config.NumberColumn(format="%.2f"),
                                     "ROE %": st.column_config.NumberColumn(format="%.1f")})
        st.markdown('<div class="note">Margin % × Turnover × Leverage = ROE %</div>', unsafe_allow_html=True)
    lev_chg = M.loc[LAST, "dupont_leverage"] - M.loc[FIRST, "dupont_leverage"]
    st.markdown(f'<div class="note">Reading it: net margin moved {pct(M.loc[FIRST, "dupont_margin"])} → '
                f'{pct(M.loc[LAST, "dupont_margin"])}, turnover {M.loc[FIRST, "dupont_turnover"]:.2f}x → '
                f'{M.loc[LAST, "dupont_turnover"]:.2f}x, and leverage {"rose" if lev_chg > 0 else "fell"} '
                f'{M.loc[FIRST, "dupont_leverage"]:.2f}x → {M.loc[LAST, "dupont_leverage"]:.2f}x. Higher leverage lifts ROE '
                f'but adds risk — see the bad case in the Forecast tab.</div>', unsafe_allow_html=True)

    section("Debt and liquidity", "Can Titan pay its interest and short-term bills?")
    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_trace(go.Bar(x=SEL, y=M["debt_equity"], name="Debt ÷ equity (borrowings)", marker_color=BLUE,
                             hovertemplate="Borrowings ÷ equity: %{y:.2f}x<extra></extra>"), secondary_y=False)
        fig.add_trace(go.Bar(x=SEL, y=M["debt_equity_all"], name="incl. gold on loan & leases", marker_color=VIOLET,
                             hovertemplate="All debt ÷ equity: %{y:.2f}x<extra></extra>"), secondary_y=False)
        fig.add_trace(go.Scatter(x=SEL, y=M["interest_coverage"], name="Interest coverage (right)", mode="lines+markers",
                                 line=dict(color=GOLD, width=2.4), marker=dict(size=7),
                                 hovertemplate="Interest coverage: %{y:.1f}x<extra></extra>"), secondary_y=True)
        style_fig(fig, "Leverage vs interest coverage", height=380)
        fig.update_layout(barmode="group")
        fig.update_yaxes(ticksuffix="x", secondary_y=False)
        fig.update_yaxes(ticksuffix="x", showgrid=False, secondary_y=True)
        show_chart(fig, "h_leverage")
    with c2:
        fig = go.Figure()
        for col, name, color in [("inventory_days", "Inventory days", GOLD), ("receivable_days", "Receivable days", BLUE),
                                 ("payable_days", "Payable days", AQUA), ("cash_cycle", "Cash cycle", VIOLET)]:
            fig.add_trace(go.Scatter(x=SEL, y=M[col], name=name, mode="lines+markers", line=dict(color=color, width=2.2),
                                     marker=dict(size=7, line=dict(color=SURFACE, width=2)),
                                     hovertemplate=f"{name}: %{{y:.0f}} days<extra></extra>"))
        style_fig(fig, "Working-capital days", height=380)
        show_chart(fig, "h_wc")
    st.markdown(f'<div class="note">Current ratio in {LAST}: {fmt_ratio(M.loc[LAST, "current_ratio"], "x")}. '
                'Cash cycle = inventory days + receivable days − payable days. Most of Titan’s cycle is stock; '
                'customers pay at once, so receivable days are tiny.</div>', unsafe_allow_html=True)

def bs_extras():
    section("Balance sheet at a glance", "Pick a year: what Titan owns (left) and how it is funded (right)")
    by = st.selectbox("Year", SEL[::-1], key="bs_year", format_func=lambda y: FY_LONG.get(y, y))
    r = M_ALL.loc[by]
    other_ca = r["current_assets"] - r["inventories"] - r["liquid_funds"] - r["trade_receivables"]
    other_nca = r["total_assets"] - r["current_assets"] - r["ppe"]
    other_liab = r["total_assets"] - r["total_equity"] - r["borrowings"] - r["gold_on_loan"] - r["lease_liabilities"] - r["trade_payables"]
    assets = [("Inventory", r["inventories"], GOLD), ("Cash & investments", r["liquid_funds"], BLUE),
              ("Receivables", r["trade_receivables"], "#C9505A"), ("Other current assets", other_ca, "#7A6A4F"),
              ("PPE", r["ppe"], AQUA), ("Other non-current assets", other_nca, VIOLET)]
    funding = [("Equity", r["total_equity"], GOLD), ("Gold on loan", r["gold_on_loan"], AQUA),
               ("Borrowings", r["borrowings"], BLUE), ("Lease liabilities", r["lease_liabilities"], VIOLET),
               ("Trade payables", r["trade_payables"], "#C9505A"), ("Other liabilities", other_liab, "#7A6A4F")]
    fig = go.Figure()
    for name, v, color in assets:
        fig.add_trace(go.Bar(x=["What it owns"], y=[v], name=name, marker_color=color, legendgroup="a",
                             text=[f"{name} · {v / r['total_assets'] * 100:.0f}%"] if v / r["total_assets"] >= 0.03 else [""],
                             textposition="inside", insidetextanchor="middle", textfont=dict(color="#FFFFFF", size=11),
                             hovertemplate=f"{name}: ₹%{{y:,.0f}} cr ({v / r['total_assets'] * 100:.0f}%)<extra></extra>"))
    for name, v, color in funding:
        fig.add_trace(go.Bar(x=["How it is funded"], y=[v], name=name, marker_color=color, legendgroup="b", showlegend=False,
                             text=[f"{name} · {v / r['total_assets'] * 100:.0f}%"] if v / r["total_assets"] >= 0.03 else [""],
                             textposition="inside", insidetextanchor="middle", textfont=dict(color="#FFFFFF", size=11),
                             hovertemplate=f"{name}: ₹%{{y:,.0f}} cr ({v / r['total_assets'] * 100:.0f}%)<extra></extra>"))
    style_fig(fig, f"{FY_LONG.get(by, by)} · total assets {crore(r['total_assets'])}", height=500, legend=False,
              hovermode="closest")
    fig.update_layout(barmode="stack", bargap=0.45, uniformtext=dict(minsize=9, mode="show"))
    show_chart(fig, "bs_glance")

    section("Operating cash flow with and without gold loans",
            "Titan shows the change in “gold on loan” inside operating cash flow. Taking it out shows the cash the business itself made.")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=SEL, y=M["cfo"], name="Operating cash flow (as reported)", marker_color=BLUE,
                         hovertemplate="Reported CFO: ₹%{y:,.0f} cr<extra></extra>"))
    fig.add_trace(go.Bar(x=SEL, y=M["cfo_ex_gold"], name="CFO without gold-on-loan inflows", marker_color=VIOLET,
                         hovertemplate="CFO excl. gold loan: ₹%{y:,.0f} cr<extra></extra>"))
    fig.add_trace(go.Scatter(x=SEL, y=M["pat"], name="Net profit", mode="lines+markers", line=dict(color=GOLD, width=2.4),
                             marker=dict(size=7), hovertemplate="Net profit: ₹%{y:,.0f} cr<extra></extra>"))
    style_fig(fig, None, height=380)
    fig.update_layout(barmode="group")
    show_chart(fig, "bs_cfo_gold")
    st.markdown(f'<div class="note">Over {FIRST}–{LAST}: reported CFO {crore(M["cfo"].sum())}, of which gold-on-loan inflows '
                f'{crore(M["gold_loan_cfo"].sum())}; net profit {crore(M["pat"].sum())}. This is checked in the Red Flags tab.</div>',
                unsafe_allow_html=True)

    section("Condensed statements", "₹ crore · consolidated")
    raw = pd.read_csv(DATA_DIR / "titan_financials.csv")
    for stmt in ["Balance Sheet", "Cash Flow"]:
        with st.expander(stmt, expanded=False):
            part = raw[raw["statement"] == stmt].set_index("label")
            nice = pd.DataFrame({y: [inr(v) for v in part[y]] for y in SEL}, index=part.index)
            show_table(nice)

STATUS_NUM = {"OK": 0, "Low": 0, "Needs checking": 1, "Warning sign": 2, "n/a": np.nan}


def flags_tab():
    st.markdown(
        '<div class="disclaimer">⚖️ <b>How to read this page.</b> These are screening tests used in fraud analytics and '
        'forensic accounting. A flag is a <b>warning sign that needs checking</b> — it is not proof that anything is wrong, '
        'and many flags have normal business explanations (fast growth, rising gold prices, new accounting rules). '
        'Each flag is explained below.</div>', unsafe_allow_html=True)

    with st.expander("⚙️ Adjust the thresholds (the page updates instantly)", expanded=False):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            cut = st.radio("M-Score warning cut-off", [rf.CUTOFF_WARNING, rf.CUTOFF_GREY], key="rf_cut",
                           format_func=lambda v: f"{v} ({'Beneish 1999' if v == rf.CUTOFF_WARNING else 'stricter'})")
        with c2:
            acc_lim = st.slider("Accruals ratio warning above (%)", 5.0, 20.0, 10.0, 0.5, key="rf_acc")
        with c3:
            cfo_lim = st.slider("CFO ÷ PAT needs checking below", 0.5, 1.0, 0.8, 0.05, key="rf_cfo")
        with c4:
            gap_lim = st.slider("Receivables growing faster than revenue by more than (pts)", 5.0, 30.0, 10.0, 1.0, key="rf_gap")
    grey = rf.CUTOFF_GREY if cut == rf.CUTOFF_WARNING else cut
    fl = rf.red_flags(FIN, acc_lim, cfo_lim, gap_lim).loc[SEL]
    ben = BEN.loc[[y for y in SEL if y in BEN.index]]
    zones = ben["M"].map(lambda v: rf.m_zone(v, cut, grey))
    yb = list(ben.index)

    # ---- summary cards (latest year) ----
    def card(title, value, status, note):
        return (f'<div class="flag-card"><div class="f-t">{title}</div><div class="f-v">{value}</div>'
                f'{badge(status)}<div class="f-n">{note}</div></div>')
    n_m = int((zones == "Warning sign").sum())
    n_acc = int((fl["accruals_status"] == "Warning sign").sum())
    n_cfo = int((fl["cfo_status"] != "OK").sum() - (fl["cfo_status"] == "n/a").sum())
    n_gap = int((fl["gap_status"] != "OK").sum() - (fl["gap_status"] == "n/a").sum())
    cols = st.columns(4, gap="medium")
    cards = [
        card(f"Beneish M-Score · {LAST}", f"{ben['M'].iloc[-1]:.2f}" if len(ben) else "–", zones.iloc[-1] if len(ben) else "n/a",
             f"Above {cut} = warning sign. Flagged in {n_m} of {len(ben)} years."),
        card(f"Accruals ratio · {LAST}", pct(fl.loc[LAST, "accruals_ratio"]), fl.loc[LAST, "accruals_status"],
             f"(Profit − CFO) ÷ avg. assets. Above {acc_lim:.0f}% in {n_acc} of {len(SEL)} years."),
        card(f"CFO ÷ PAT · {LAST}", f"{fl.loc[LAST, 'cfo_pat']:.2f}x", fl.loc[LAST, "cfo_status"],
             f"Below {cfo_lim:.2f} in {n_cfo} of {len(SEL)} years. Whole period: {cum_cfo / cum_pat:.2f}x."),
        card(f"Receivables vs revenue growth · {LAST}",
             f"{fl.loc[LAST, 'rec_growth']:+.0f}% vs {fl.loc[LAST, 'rev_growth']:+.0f}%" if not math.isnan(fl.loc[LAST, "rec_growth"]) else "–",
             fl.loc[LAST, "gap_status"],
             f"Gap above {gap_lim:.0f} pts in {n_gap} years — but receivables are only {fl.loc[LAST, 'receivable_days']:.0f} days of sales."),
    ]
    for c, h in zip(cols, cards):
        with c:
            st.markdown(h, unsafe_allow_html=True)

    # ---- flag map ----
    section("Flag map", "Every test, every year · green = OK, amber = needs checking, red = warning sign")
    rows = {
        "Beneish M-Score": [zones.get(y, "n/a") for y in SEL],
        "Accruals ratio": list(fl["accruals_status"]),
        "CFO ÷ PAT": list(fl["cfo_status"]),
        "Receivables vs revenue growth": list(fl["gap_status"]),
    }
    texts = {
        "Beneish M-Score": [f"{ben.loc[y, 'M']:.2f}" if y in ben.index else "–" for y in SEL],
        "Accruals ratio": [pct(v) for v in fl["accruals_ratio"]],
        "CFO ÷ PAT": [f"{v:.2f}x" for v in fl["cfo_pat"]],
        "Receivables vs revenue growth": [("–" if math.isnan(v) else f"{v:+.0f} pts") for v in fl["growth_gap"]],
    }
    z = [[STATUS_NUM.get(s, np.nan) for s in rows[k]] for k in rows]
    fig = go.Figure(go.Heatmap(
        z=z, x=SEL, y=list(rows.keys()), zmin=0, zmax=2, showscale=False, xgap=3, ygap=3,
        colorscale=[[0, "rgba(12,163,12,0.55)"], [0.5, "rgba(250,178,25,0.6)"], [1, "rgba(208,59,59,0.7)"]],
        text=[texts[k] for k in rows], texttemplate="%{text}", textfont=dict(color="#FFFFFF", size=12),
        customdata=[rows[k] for k in rows], hovertemplate="%{y} · %{x}: %{text}<br>%{customdata}<extra></extra>"))
    style_fig(fig, None, height=250, legend=False, hovermode="closest")
    fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)", zeroline=False, tickfont=dict(color=INK2, size=12))
    fig.update_xaxes(side="top")
    show_chart(fig, "rf_map")

    t1, t2, t3, t4 = st.tabs(["🧮 Beneish M-Score", "💧 Accruals & cash", "🧾 Receivables", "📝 What we found"])
    with t1:
        c1, c2 = st.columns([1.35, 1], gap="large")
        with c1:
            fig = go.Figure()
            top = max(float(ben["M"].max()) + 0.4, cut + 0.6)
            bottom = min(float(ben["M"].min()) - 0.4, grey - 0.8)
            fig.add_hrect(y0=cut, y1=top, fillcolor="rgba(208,59,59,0.12)", line_width=0)
            if grey < cut:
                fig.add_hrect(y0=grey, y1=cut, fillcolor="rgba(250,178,25,0.10)", line_width=0)
            fig.add_hrect(y0=bottom, y1=grey, fillcolor="rgba(12,163,12,0.08)", line_width=0)
            colors = [BAD if zn == "Warning sign" else WARN if zn == "Needs checking" else GOOD for zn in zones]
            fig.add_trace(go.Scatter(x=yb, y=ben["M"], mode="lines+markers+text", text=[f"{v:.2f}" for v in ben["M"]],
                                     textposition="top center", textfont=dict(color=INK2, size=11),
                                     line=dict(color="rgba(140,128,110,0.72)", width=1.6),
                                     marker=dict(size=12, color=colors, line=dict(color=SURFACE, width=2)),
                                     customdata=list(zones), hovertemplate="%{x}: M = %{y:.2f}<br>%{customdata}<extra></extra>",
                                     showlegend=False))
            fig.add_hline(y=cut, line=dict(color=BAD, width=1.2, dash="dash"),
                          annotation_text=f"warning cut-off {cut}", annotation_position="top left",
                          annotation_font=dict(color="#D9534F", size=11))
            style_fig(fig, "Beneish M-Score by year", height=400, legend=False, hovermode="closest")
            fig.update_yaxes(range=[bottom, top])
            show_chart(fig, "rf_m")
        with c2:
            wy = st.selectbox("Explain the score for", yb[::-1], key="rf_year", format_func=lambda y: FY_LONG.get(y, y))
            dr = rf.drivers(BEN, wy)
            fig = go.Figure(go.Bar(
                x=dr.values, y=list(dr.index), orientation="h",
                marker_color=[BAD if v > 0 else GOOD for v in dr.values], text=[f"{v:+.2f}" for v in dr.values],
                textposition="outside", cliponaxis=False, textfont=dict(color=INK2, size=11),
                customdata=[rf.INDEX_HELP[k][0] for k in dr.index],
                hovertemplate="%{y} · %{customdata}: %{x:+.2f}<extra></extra>"))
            style_fig(fig, f"What moved {wy}'s score", height=400, legend=False, hovermode="closest")
            fig.update_yaxes(autorange="reversed", tickfont=dict(size=12, color=INK2))
            pad = max(0.15, (dr.max() - dr.min()) * 0.22)
            fig.update_xaxes(zeroline=True, zerolinecolor="rgba(140,128,110,0.64)",
                             range=[min(0, dr.min()) - pad, max(0, dr.max()) + pad])
            show_chart(fig, "rf_drivers")
            st.markdown(f'<div class="note">Bars show how far each index moves the score away from a company where '
                        f'nothing changed (M = {rf.NEUTRAL_M:.2f}). Red pushes towards the warning zone. {wy}: '
                        f'M = {BEN.loc[wy, "M"]:.2f}.</div>', unsafe_allow_html=True)
        section("The eight indices", "1.00 = no change from last year. TATA is a ratio, not an index.")
        show_table(ben.rename(columns={"M": "M-Score"}),
                   column_config={c: st.column_config.NumberColumn(format="%.2f") for c in list(ben.columns[:-1]) + ["M-Score"]})
        with st.expander("What each index means"):
            for k, (name, meaning) in rf.INDEX_HELP.items():
                st.markdown(f"**{k} — {name}** (weight {rf.WEIGHTS[k]:+.3f}): {meaning}")
            st.markdown("M = −4.84 + 0.920·DSRI + 0.528·GMI + 0.404·AQI + 0.892·SGI + 0.115·DEPI − 0.172·SGAI + "
                        "4.679·TATA − 0.327·LVGI  (Beneish, 1999). SG&A here = employee cost + other expenses; "
                        "long-term debt = non-current liabilities.")
    with t2:
        c1, c2 = st.columns(2, gap="large")
        with c1:
            colors = [BAD if s == "Warning sign" else WARN if s == "Needs checking" else GOOD for s in fl["accruals_status"]]
            fig = go.Figure(go.Bar(x=SEL, y=fl["accruals_ratio"], marker_color=colors,
                                   text=[pct(v) for v in fl["accruals_ratio"]], textposition="outside", cliponaxis=False,
                                   textfont=dict(color=INK2, size=11), hovertemplate="%{x}: %{y:.1f}%<extra></extra>"))
            fig.add_hline(y=acc_lim, line=dict(color=BAD, width=1.2, dash="dash"), annotation_text=f"warning {acc_lim:.0f}%",
                          annotation_position="top left", annotation_font=dict(color="#D9534F", size=11))
            fig.add_hline(y=acc_lim / 2, line=dict(color=WARN, width=1, dash="dot"))
            style_fig(fig, "Accruals ratio (% of average assets)", height=380, legend=False,
                      ysuffix="%", hovermode="closest")
            show_chart(fig, "rf_accruals")
        with c2:
            cum = pd.DataFrame({"Net profit": M["pat"].cumsum(), "Operating cash flow": M["cfo"].cumsum(),
                                "CFO without gold-on-loan": M["cfo_ex_gold"].cumsum()})
            fig = go.Figure()
            for col, color in zip(cum.columns, [GOLD, BLUE, VIOLET]):
                fig.add_trace(go.Scatter(x=SEL, y=cum[col], name=col, mode="lines+markers", line=dict(color=color, width=2.4),
                                         marker=dict(size=7), hovertemplate=f"{col}: ₹%{{y:,.0f}} cr<extra></extra>"))
            style_fig(fig, f"Running total since {FIRST} (₹ crore)", height=380)
            show_chart(fig, "rf_cum")
        fig = go.Figure()
        fig.add_trace(go.Bar(x=SEL, y=fl["cfo_pat"], name="CFO ÷ PAT (reported)", marker_color=BLUE,
                             hovertemplate="%{x}: %{y:.2f}x<extra>CFO ÷ PAT</extra>"))
        fig.add_trace(go.Bar(x=SEL, y=fl["cfo_pat_ex_gold"], name="CFO ÷ PAT without gold-on-loan", marker_color=VIOLET,
                             hovertemplate="%{x}: %{y:.2f}x<extra>excl. gold loan</extra>"))
        fig.add_hline(y=1, line=dict(color="rgba(140,128,110,0.72)", width=1))
        fig.add_hline(y=cfo_lim, line=dict(color=WARN, width=1.2, dash="dash"), annotation_text=f"needs checking below {cfo_lim:.2f}",
                      annotation_position="bottom left", annotation_font=dict(color=WARN, size=11))
        style_fig(fig, "CFO to PAT, year by year", height=360, ysuffix="x")
        fig.update_layout(barmode="group")
        show_chart(fig, "rf_cfopat")
        st.markdown(
            f'<div class="note">Over {FIRST}–{LAST} Titan earned {crore(M["pat"].sum())} of net profit; operating cash flow was '
            f'{crore(M["cfo"].sum())}, and {crore(M["gold_loan_cfo"].sum())} of that came from borrowing more gold from banks '
            f'(Titan reports this inside operating cash flow). Inventory grew by {crore(M.loc[LAST, "inventories"] - M.loc[FIRST, "inventories"])} '
            f'over the same years. So the gap between profit and cash is mostly unsold jewellery funded with gold loans — '
            f'a <b>warning sign that needs checking</b> (stock levels and valuation), not by itself a sign of fake profits.</div>',
            unsafe_allow_html=True)
    with t3:
        c1, c2 = st.columns([1.35, 1], gap="large")
        with c1:
            g = fl.dropna(subset=["rec_growth"])
            fig = go.Figure()
            fig.add_trace(go.Bar(x=list(g.index), y=g["rev_growth"], name="Revenue growth", marker_color=GOLD,
                                 hovertemplate="Revenue: %{y:+.1f}%<extra></extra>"))
            fig.add_trace(go.Bar(x=list(g.index), y=g["rec_growth"], name="Receivables growth",
                                 marker_color=[BAD if s == "Warning sign" else WARN if s == "Needs checking" else BLUE
                                               for s in g["gap_status"]],
                                 hovertemplate="Receivables: %{y:+.1f}%<extra></extra>"))
            style_fig(fig, "Receivables growth vs revenue growth (%)", height=380, ysuffix="%")
            fig.update_layout(barmode="group")
            show_chart(fig, "rf_rec")
        with c2:
            fig = go.Figure(go.Scatter(x=SEL, y=fl["receivable_days"], mode="lines+markers+text",
                                       text=[f"{v:.1f}" for v in fl["receivable_days"]], textposition="top center",
                                       textfont=dict(color=INK2, size=11), line=dict(color=BLUE, width=2.4),
                                       marker=dict(size=8), hovertemplate="%{x}: %{y:.1f} days<extra></extra>"))
            style_fig(fig, "Receivable days (materiality check)", height=380, legend=False, hovermode="closest")
            fig.update_yaxes(range=[0, max(15, float(fl["receivable_days"].max()) * 1.4)])
            show_chart(fig, "rf_recdays")
        st.markdown('<div class="note">Bars in amber/red = receivables grew faster than revenue by more than the limit. '
                    'But Titan’s customers pay at the counter: receivables are only a few days of sales (mostly franchisees '
                    'and corporate orders), so even a 50% jump is small in rupees. This test matters much more for companies '
                    'that sell on credit.</div>', unsafe_allow_html=True)
        section("Extra check for a jeweller: inventory growth vs revenue growth")
        g = fl.dropna(subset=["inv_growth"])
        fig = go.Figure()
        fig.add_trace(go.Bar(x=list(g.index), y=g["rev_growth"], name="Revenue growth", marker_color=GOLD,
                             hovertemplate="Revenue: %{y:+.1f}%<extra></extra>"))
        fig.add_trace(go.Bar(x=list(g.index), y=g["inv_growth"], name="Inventory growth", marker_color=VIOLET,
                             hovertemplate="Inventory: %{y:+.1f}%<extra></extra>"))
        style_fig(fig, None, height=320, ysuffix="%")
        fig.update_layout(barmode="group")
        show_chart(fig, "rf_inv")
    with t4:
        warn_years = [y for y in yb if zones[y] == "Warning sign"]
        drivers_txt = []
        for y in warn_years:
            top2 = rf.drivers(BEN, y).head(2)
            drivers_txt.append(f"{y} ({', '.join(top2.index)})")
        acc_years = [y for y in SEL if fl.loc[y, "accruals_status"] == "Warning sign"]
        edge = [f"{y} ({ben.loc[y, 'M']:.3f})" for y in yb if abs(ben.loc[y, "M"] - cut) < 0.05]
        edge_txt = (f" Borderline years sit within 0.05 of the cut-off: {', '.join(edge)} — "
                    f"a tiny change in one number would move them across the line." if edge else "")
        st.markdown(
            f"""<div class="final-view"><h3>What the red-flag tests tell us</h3>
            <p><b>1. Beneish M-Score:</b> above the {cut} cut-off in {len(warn_years)} of {len(yb)} years
            ({', '.join(drivers_txt) or 'none'}; the biggest drivers are in brackets). The usual drivers are <b>TATA</b>
            (profit not backed by operating cash) and <b>SGI</b> (fast sales growth). Two jumps have known one-off causes:
            <b>FY20 AQI</b> rises because the new lease rule (Ind AS 116) added right-of-use assets, and
            <b>FY24 LVGI</b> rises because the CaratLane buy-out was funded with debt. The margin (GMI) and depreciation
            (DEPI) indices stay close to 1 in most years; the receivables index (DSRI) moves around, but receivables are tiny.
            <b>Needs checking, not a conclusion.</b>{edge_txt}</p>
            <p><b>2. Accruals ratio:</b> warning sign in {len(acc_years)} years ({', '.join(acc_years) or 'none'}).
            These are the years when jewellery stock was built up fastest.</p>
            <p><b>3. CFO to PAT:</b> {cum_cfo / cum_pat:.2f}x over {FIRST}–{LAST}. Without gold-on-loan inflows it is
            about {M['cfo_ex_gold'].sum() / cum_pat:.2f}x — the business has reinvested almost all its profit in inventory.</p>
            <p><b>4. Receivables vs revenue:</b> receivables sometimes grow faster than sales, but they are only about
            {fl['receivable_days'].mean():.0f} days of sales on average, so this is low risk for a cash retailer.</p>
            <p><b>What we would check next:</b> the auditor's report (FY26: unmodified opinion; key audit matters were revenue,
            physical existence of inventory, and the Damas acquisition), how inventory is valued and verified, the
            terms and cost of gold on loan, related-party transactions with Tata group companies, and contingent liabilities.</p>
            <p class="note">The Beneish model was built on US companies in 1982–1992. A fast-growing, stock-heavy jeweller will
            often score higher without anything being wrong, so we read it together with the other tests.</p></div>""",
            unsafe_allow_html=True)

BC_KEYS = {"shock": "bc_shock", "recovery": "bc_recovery", "margin_cut": "bc_margin_cut",
           "margin_back": "bc_margin_back", "rate_up": "bc_rate_up", "inv_days_up": "bc_inv_days"}


def _reset_bad_case():
    for k, key in BC_KEYS.items():
        st.session_state[key] = float(fc.BAD_CASE[k])


if "bc_shock" not in st.session_state:
    _reset_bad_case()


def bad_case_studio():
    st.markdown(
        f"""<div class="sc-hero"><h2>⚠️ Bad case — stress test</h2>
        <p>What happens to profit, interest cover and debt if a bad year hits Titan in {fc.future_years(YEARS[-1], 1)[0]}?
        This is how a bank's credit team looks at a borrower. {fc.BAD_CASE_NOTES}</p></div>""",
        unsafe_allow_html=True)
    b = STRESS_BASE
    c = st.columns(6)
    with c[0]:
        st.slider("Revenue change in the bad year (%)", -60.0, 0.0, step=1.0, key="bc_shock")
    with c[1]:
        st.slider("EBITDA margin squeeze (pts)", 0.0, 6.0, step=0.25, key="bc_margin_cut",
                  help=f"{YEARS[-1]} margin on core revenue: {b['ebitda_margin']:.1f}%")
    with c[2]:
        st.slider("Interest rate rise (pts)", 0.0, 5.0, step=0.25, key="bc_rate_up",
                  help=f"{YEARS[-1]} average cost of debt (incl. gold on loan & leases): {b['rate']:.1f}%")
    with c[3]:
        st.slider("Extra inventory days", 0.0, 90.0, step=5.0, key="bc_inv_days",
                  help=f"{YEARS[-1]}: {b['inv_days']:.0f} days. Extra stock is funded with extra debt.")
    with c[4]:
        st.slider("Growth after the bad year (%)", 0.0, 20.0, step=1.0, key="bc_recovery")
    with c[5]:
        st.slider("Margin recovers by (pts / yr)", 0.0, 1.5, step=0.25, key="bc_margin_back")
    c1, c2 = st.columns([1, 4])
    with c1:
        try:
            st.button("↺ Reset bad case", key="bc_reset_btn", on_click=_reset_bad_case, width="stretch")
        except TypeError:   # older Streamlit versions
            st.button("↺ Reset bad case", key="bc_reset_btn", on_click=_reset_bad_case, use_container_width=True)
    with c2:
        n = st.slider("Years to show", 1, 5, 5, key="bc_years")

    ss = st.session_state
    base_p = fc.SCENARIOS["Base"]
    basec = fc.base_case(b, n, base_p["growth"], base_p["fade"], base_p["ebitda"], tax=base_p["tax"],
                         payout=base_p["payout"], shares_cr=SHARES_OUTSTANDING_CR, last_fy=YEARS[-1])
    bad = fc.bad_case(b, n, ss.bc_shock, ss.bc_recovery, ss.bc_margin_cut, ss.bc_margin_back, ss.bc_rate_up,
                      ss.bc_inv_days, tax=base_p["tax"], payout=base_p["payout"], shares_cr=SHARES_OUTSTANDING_CR,
                      last_fy=YEARS[-1])
    brk = fc.breaking_point(b, ss.bc_margin_cut, ss.bc_rate_up, ss.bc_inv_days, tax=base_p["tax"])
    y1 = bad.index[0]
    icr1, de1 = float(bad.loc[y1, "icr"]), float(bad.loc[y1, "debt_ebitda"])
    icr_status = "Safe" if icr1 >= fc.ICR_SAFE else "Watch" if icr1 >= fc.ICR_WATCH else "Stress"
    de_status = "Safe" if de1 <= fc.DEBT_EBITDA_SAFE else "Watch" if de1 <= fc.DEBT_EBITDA_WATCH else "Stress"
    pat_chg = (bad.loc[y1, "pat"] / basec.loc[y1, "pat"] - 1) * 100
    kpi_row([
        kpi(f"Net profit · {y1}E bad case", crore(bad.loc[y1, "pat"]),
            note=f"{pat_chg:+.0f}% vs base case ({crore(basec.loc[y1, 'pat'])}); {YEARS[-1]} actual {crore(FIN.iloc[-1]['pat'])}"),
        kpi(f"Interest coverage · {y1}E", f"{icr1:.1f}x", note=f"{icr_status} · base case {basec.loc[y1, 'icr']:.1f}x · "
                                                             f"{YEARS[-1]} actual {M_ALL.iloc[-1]['interest_coverage']:.1f}x"),
        kpi(f"Debt ÷ EBITDA · {y1}E", f"{de1:.1f}x", note=f"{de_status} · base case {basec.loc[y1, 'debt_ebitda']:.1f}x"),
        kpi(f"Debt ÷ equity · {y1}E", f"{bad.loc[y1, 'debt_equity']:.2f}x", note="Borrowings + gold on loan + leases"),
        kpi("Breaking point · revenue fall", f"−{abs(brk):.0f}%" if brk else "> 90%",
            note="Fall in first-year revenue that pushes interest cover down to 1.5x (with your other shocks)"),
    ])

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=YEARS[-4:], y=FIN["pat"].iloc[-4:], name="Actual", marker_color=GOLD,
                             hovertemplate="%{x}: ₹%{y:,.0f} cr<extra>Actual</extra>"))
        fig.add_trace(go.Bar(x=list(basec.index), y=basec["pat"], name="Base case", marker_color="rgba(212,175,55,0.45)",
                             marker_pattern=dict(shape="/", fgcolor=HATCH, solidity=0.3),
                             hovertemplate="%{x}E: ₹%{y:,.0f} cr<extra>Base case</extra>"))
        fig.add_trace(go.Bar(x=list(bad.index), y=bad["pat"], name="Bad case", marker_color=BAD,
                             hovertemplate="%{x}E: ₹%{y:,.0f} cr<extra>Bad case</extra>"))
        style_fig(fig, "Net profit: base case vs bad case (₹ crore)", height=380, hovermode="closest")
        fig.update_layout(barmode="group")
        fig.update_xaxes(categoryorder="array", categoryarray=YEARS[-4:] + list(bad.index))
        show_chart(fig, "bc_pat")
    with c2:
        fig = go.Figure()
        hist_icr = M_ALL["interest_coverage"].iloc[-4:]
        top = max(float(basec["icr"].replace(np.inf, np.nan).max()), float(hist_icr.max()), 8) * 1.1
        fig.add_hrect(y0=fc.ICR_SAFE, y1=top, fillcolor="rgba(12,163,12,0.08)", line_width=0)
        fig.add_hrect(y0=fc.ICR_WATCH, y1=fc.ICR_SAFE, fillcolor="rgba(250,178,25,0.10)", line_width=0)
        fig.add_hrect(y0=min(0, float(bad["icr"].min()) - 0.5), y1=fc.ICR_WATCH, fillcolor="rgba(208,59,59,0.12)", line_width=0)
        hist_icr = M_ALL["interest_coverage"].iloc[-4:]
        fig.add_trace(go.Scatter(x=list(hist_icr.index), y=hist_icr, name="Actual", mode="lines+markers",
                                 line=dict(color=GOLD, width=2.4), marker=dict(size=8),
                                 hovertemplate="%{x}: %{y:.1f}x<extra>Actual</extra>"))
        fig.add_trace(go.Scatter(x=[YEARS[-1]] + list(basec.index), y=[hist_icr.iloc[-1]] + list(basec["icr"]), name="Base case",
                                 mode="lines+markers", line=dict(color=ACCENT, width=2, dash="dash"),
                                 hovertemplate="%{x}: %{y:.1f}x<extra>Base case</extra>"))
        fig.add_trace(go.Scatter(x=[YEARS[-1]] + list(bad.index), y=[hist_icr.iloc[-1]] + list(bad["icr"]), name="Bad case",
                                 mode="lines+markers", line=dict(color=BAD, width=2.6), marker=dict(size=8),
                                 hovertemplate="%{x}: %{y:.1f}x<extra>Bad case</extra>"))
        style_fig(fig, "Interest coverage (EBIT ÷ interest)", height=380, ysuffix="x")
        fig.update_yaxes(range=[min(0, float(bad["icr"].min()) - 0.5), top])
        fig.update_xaxes(categoryorder="array", categoryarray=list(hist_icr.index) + list(bad.index))
        show_chart(fig, "bc_icr")
    st.markdown('<div class="note">Green zone ≥ 3x = comfortable · amber 1.5–3x = watch · red below 1.5x = stress '
                '(typical bank rules of thumb).</div>', unsafe_allow_html=True)

    c1, c2 = st.columns([1.4, 1], gap="large")
    with c1:
        tbl = pd.DataFrame({
            "Revenue growth": [f"{v:+.0f}%" for v in bad["growth"]],
            "Revenue (₹ cr)": [inr(v) for v in bad["revenue"]],
            "EBITDA margin": [f"{v:.1f}%" for v in bad["ebitda_margin"]],
            "EBITDA (₹ cr)": [inr(v) for v in bad["ebitda"]],
            "Debt (₹ cr)": [inr(v) for v in bad["debt"]],
            "Interest (₹ cr)": [inr(v) for v in bad["interest"]],
            "Net profit (₹ cr)": [inr(v) for v in bad["pat"]],
            "EPS (₹)": [f"{v:.1f}" for v in bad["eps"]],
            "Interest cover": [f"{v:.1f}x" for v in bad["icr"]],
            "Debt ÷ EBITDA": [f"{v:.1f}x" for v in bad["debt_ebitda"]],
        }, index=[f"{y}E" for y in bad.index]).T
        section("Bad-case table", "E = estimate")
        show_table(tbl)
    with c2:
        fy21 = M_ALL.loc["FY21"] if "FY21" in M_ALL.index else None
        verdict = ("Titan can carry this shock: profit falls but interest stays well covered." if icr_status == "Safe" else
                   "Titan stays able to pay interest, but lenders would watch closely." if icr_status == "Watch" else
                   "This shock would put real strain on Titan's ability to pay interest.")
        hist = ""
        if fy21 is not None:
            hist = (f"<p><b>Reality check — COVID year FY21:</b> revenue {fy21['revenue_growth']:+.0f}%, net profit "
                    f"{fy21['pat_growth']:+.0f}%, interest cover {fy21['interest_coverage']:.1f}x. Your bad case cuts "
                    f"profit by {abs(pat_chg):.0f}% versus the base case in {y1}.</p>")
        st.markdown(
            f"""<div class="card"><h4>Lender's view: {badge(icr_status)}</h4>
            <p>{verdict}</p>{hist}
            <p class="note">Model: the bad year's revenue and margin set EBITDA; other income and depreciation stay at
            {YEARS[-1]} levels; debt = {YEARS[-1]} borrowings + gold on loan + leases ({crore(b['debt'])}) plus the cash
            locked in extra stock; interest = debt × ({b['rate']:.1f}% + your rate rise). Gold on loan is backed by gold
            the company holds, which makes it safer than ordinary debt.</p></div>""",
            unsafe_allow_html=True)

def summary_tab():

    # ---- Verdict: is Titan profitable? ----
    if not loss_years:
        v_cls, v_icon = "", "✅"
        v_title = f"Is Titan profitable? Yes — net profit in every one of the {len(SEL)} years ({FIRST}–{LAST})."
    else:
        v_cls, v_icon = "warn", "⚠️"
        v_title = f"Titan made a loss in {', '.join(loss_years)}."
    v_body = (
        f"Net profit moved from <b>{crore(M.loc[FIRST, 'pat'])}</b> in {FIRST} to <b>{crore(M.loc[LAST, 'pat'])}</b> in {LAST} "
        f"(growth of <b>{pct(pat_cagr)}</b> a year), while {REV_LABEL.lower()} grew <b>{pct(rev_cagr)}</b> a year. "
        f"Return on equity in {LAST} was <b>{pct(M.loc[LAST, 'roe'])}</b> — strong for a retailer. "
        f"Main point that needs checking: over this period Titan turned only "
        f"<b>{pct(cum_cfo / cum_pat * 100, 0)}</b> of its profit into operating cash, because jewellery stock keeps growing."
    )
    st.markdown(f'<div class="verdict {v_cls}"><div class="v-title">{v_icon} {v_title}</div>'
                f'<div class="v-body">{v_body}</div></div>', unsafe_allow_html=True)

    kpi_row([
        kpi(f"{'Core revenue' if exclude_bullion else 'Revenue'} · {LAST}", crore(M.loc[LAST, "rev_base"]), yoy("rev_base")),
        kpi(f"Net profit · {LAST}", crore(M.loc[LAST, "pat"]), yoy("pat")),
        kpi(f"EBITDA margin · {LAST}", pct(M.loc[LAST, "ebitda_margin"]), note=f"EBITDA {crore(M.loc[LAST, 'ebitda'])}"),
        kpi(f"ROE · {LAST}", pct(M.loc[LAST, "roe"]), note="Profit ÷ average equity"),
        kpi(f"ROCE · {LAST}", pct(M.loc[LAST, "roce"]), note="EBIT ÷ average capital employed"),
        kpi(f"EPS · {LAST}", f"₹{M.loc[LAST, 'eps']:.2f}", yoy("eps")),
    ])
    base_next = fc.base_case(STRESS_BASE, 1, fc.SCENARIOS["Base"]["growth"], 0, fc.SCENARIOS["Base"]["ebitda"],
                             shares_cr=SHARES_OUTSTANDING_CR, last_fy=YEARS[-1])
    m_last = BEN.loc[LAST, "M"] if LAST in BEN.index else float("nan")
    kpi_row([
        kpi(f"Debt ÷ equity · {LAST}", fmt_ratio(M.loc[LAST, "debt_equity_all"], "x"),
            note="Borrowings + gold on loan + leases"),
        kpi(f"Interest coverage · {LAST}", fmt_ratio(M.loc[LAST, "interest_coverage"], "x"), note="EBIT ÷ interest"),
        kpi(f"CFO ÷ PAT · {FIRST}–{LAST}", pct(cum_cfo / cum_pat * 100, 0), note="Profit that became operating cash"),
        kpi(f"Beneish M-Score · {LAST}", f"{m_last:.2f}" if not math.isnan(m_last) else "–",
            note=f"{rf.m_zone(m_last)} (cut-off {rf.CUTOFF_WARNING})"),
        kpi(f"Inventory days · {LAST}", f"{M.loc[LAST, 'inventory_days']:.0f}", note="Stock ÷ cost of goods × 365"),
        kpi(f"Net profit · {base_next.index[0]}E (base)", crore(base_next['pat'].iloc[0]), note="See the Forecast tab"),
    ])

    c1, c2 = st.columns([1.45, 1], gap="large")
    with c1:
        minis = [("rev_base", "Revenue (₹ cr)", GOLD), ("pat", "Net profit (₹ cr)", GOLD), ("ebitda_margin", "EBITDA margin (%)", BLUE),
                 ("roe", "ROE (%)", BLUE), ("cfo", "Operating cash flow (₹ cr)", AQUA), ("inventory_days", "Inventory days", AQUA)]
        fig = make_subplots(rows=2, cols=3, subplot_titles=[t for _, t, _ in minis], vertical_spacing=0.2, horizontal_spacing=0.07)
        for i, (col, t, color) in enumerate(minis):
            r, c = i // 3 + 1, i % 3 + 1
            if col == "cfo":
                fig.add_trace(go.Bar(x=SEL, y=M[col], marker_color=[color if v >= 0 else BAD for v in M[col]],
                                     hovertemplate="%{x}: ₹%{y:,.0f} cr<extra></extra>", showlegend=False), row=r, col=c)
            else:
                fig.add_trace(go.Scatter(x=SEL, y=M[col], mode="lines+markers", line=dict(color=color, width=2),
                                         marker=dict(size=5), showlegend=False,
                                         hovertemplate="%{x}: %{y:,.1f}<extra></extra>"), row=r, col=c)
        style_fig(fig, "Ten years at a glance", height=440, legend=False, hovermode="closest")
        fig.update_annotations(font=dict(color=INK2, size=12))
        fig.update_xaxes(tickfont=dict(size=9), tickangle=0, nticks=5)
        fig.update_layout(margin=dict(t=80))
        show_chart(fig, "cockpit_minis")
    with c2:
        warn_years = [y for y in BEN.index if y in SEL and rf.m_zone(BEN.loc[y, "M"]) == "Warning sign"]
        bad = fc.bad_case(STRESS_BASE, 1, **fc.BAD_CASE, shares_cr=SHARES_OUTSTANDING_CR, last_fy=YEARS[-1])
        bad_icr = float(bad["icr"].iloc[0])
        brk = fc.breaking_point(STRESS_BASE, fc.BAD_CASE["margin_cut"], fc.BAD_CASE["rate_up"], fc.BAD_CASE["inv_days_up"])
        conv = cum_cfo / cum_pat * 100
        signals = [
            ("Growth", grade3(rev_cagr, 15, 8), f"Revenue {pct(rev_cagr)} and profit {pct(pat_cagr)} a year since {FIRST}."),
            ("Profitability", grade3(M.loc[LAST, "roe"], 20, 12), f"ROE {pct(M.loc[LAST, 'roe'])}, ROCE {pct(M.loc[LAST, 'roce'])} in {LAST}."),
            ("Debt & interest", grade3(M.loc[LAST, "debt_equity_all"], 1, 2, higher_better=False),
             f"Debt incl. gold on loan is {fmt_ratio(M.loc[LAST, 'debt_equity_all'], 'x')} equity, but interest is covered "
             f"{fmt_ratio(M.loc[LAST, 'interest_coverage'], 'x')}."),
            ("Cash conversion", grade3(conv, 80, 40), f"{pct(conv, 0)} of profit became operating cash; the rest is in jewellery stock."),
            ("Red flags", "Watch" if warn_years else "Strong",
             f"M-Score above {rf.CUTOFF_WARNING} in {len(warn_years)} of {len([y for y in BEN.index if y in SEL])} years "
             f"({', '.join(warn_years) or 'none'}) — driven by accruals and fast growth. Needs checking, see the Red Flags tab."),
            ("Bad case", grade3(bad_icr, fc.ICR_SAFE, fc.ICR_WATCH),
             f"A {abs(fc.BAD_CASE['shock']):.0f}% revenue fall still leaves interest covered {bad_icr:.1f}×"
             + (f"; cover drops below 1.5× only if revenue falls about {abs(brk):.0f}%." if brk else ".")),
        ]
        rows_html = "".join(
            f'<div class="signal-row"><div class="s-name">{n}</div><div>{badge(g)}</div><div class="s-why">{why}</div></div>'
            for n, g, why in signals)
        section("Signals at a glance")
        st.markdown(f'<div class="card" style="padding:2px 4px">{rows_html}</div>', unsafe_allow_html=True)

    # ---- final view ----
    section("Our final view")
    st.markdown(
        f"""<div class="final-view"><h3>Financially strong and growing fast — cash conversion needs watching</h3>
        <p><b>Strengths.</b> Titan made a profit in every year from {FIRST} to {LAST}. {REV_LABEL} grew {pct(rev_cagr)} a year
        and net profit {pct(pat_cagr)} a year. ROE of {pct(M.loc[LAST, 'roe'])} is high for a retailer, the brands (Tanishq,
        Titan, CaratLane) give it pricing power, and customers pay upfront, so receivables are only
        {M.loc[LAST, 'receivable_days']:.0f} days of sales.</p>
        <p><b>What needs checking.</b> Profit is running ahead of cash. Jewellery stock grew from {crore(M.loc[FIRST, 'inventories'])}
        to {crore(M.loc[LAST, 'inventories'])}, so operating cash flow covered only {pct(conv, 0)} of profit, and most of that cash came
        from borrowing more gold from banks (gold on loan is shown inside operating cash flow). This is also why the Beneish
        M-Score shows warning signs in some years. Gold-linked debt has risen to {fmt_ratio(M.loc[LAST, 'debt_equity_all'], 'x')} equity.</p>
        <p><b>Bad case.</b> In our stress test (revenue −{abs(fc.BAD_CASE['shock']):.0f}%, margin −{fc.BAD_CASE['margin_cut']:.0f} points,
        interest +{fc.BAD_CASE['rate_up']:.0f} points, 30 more days of stock) Titan {"stays profitable" if bad['pat'].iloc[0] > 0 else "makes a loss"}
        (net profit about {crore(bad['pat'].iloc[0])}) and interest cover falls to about {bad_icr:.1f}× —
        {"tighter, but interest is still covered" if bad_icr >= fc.ICR_WATCH else "a real strain for lenders"}.</p>
        <p><b>What we would watch next:</b> inventory days, the level of gold on loan, margins after the Damas acquisition,
        and lab-grown-diamond pricing.</p></div>""",
        unsafe_allow_html=True)

def sources_extras():
    _cc = pd.read_csv(DATA_DIR / "crosscheck.csv")
    _filled = int(pd.to_numeric(_cc["screener"], errors="coerce").notna().sum())
    cc_years = " and ".join(sorted(_cc["year"].unique()))
    cc_line = (f"{cc_years} compared line by line with Screener.in (table below)." if _filled == len(_cc) else
               f"{cc_years} are being compared line by line with Screener.in ({_filled} of {len(_cc)} values done, table below).")

    section("Source register", "One row per source · click a link to open the document")
    reg = pd.read_csv(DATA_DIR / "source_register.csv").fillna("")
    body = "".join(
        f"<tr><td><b>{r.id}</b></td><td>{r.item}</td><td>{r.years}</td>"
        f"<td>{r.source}<div class='reg-sub'>{r.section}</div></td><td>{r.page}</td>"
        f"<td>{r.how_used}</td><td><a href='{r.link}' target='_blank'>open ↗</a></td></tr>"
        for r in reg.itertuples())
    st.markdown(
        "<div class='reg-wrap'><table class='reg'><thead><tr><th>ID</th><th>Data items</th><th>Years</th>"
        "<th>Source · statement / note</th><th>Page</th><th>Notes</th><th>Link</th></tr></thead>"
        f"<tbody>{body}</tbody></table></div>", unsafe_allow_html=True)

    section("Cross-check with Screener.in", "Annual report value vs Screener (consolidated) · type Screener's numbers into data/crosscheck.csv")
    cc = pd.read_csv(DATA_DIR / "crosscheck.csv")
    cc["screener"] = pd.to_numeric(cc["screener"], errors="coerce")
    cc["difference"] = cc["screener"] - cc["annual_report"]
    cc["diff_pct"] = cc["difference"] / cc["annual_report"].abs() * 100

    def cc_status(r):
        if pd.isna(r["screener"]):
            return "⏳ pending"
        return "✅ match" if abs(r["difference"]) <= max(2, abs(r["annual_report"]) * 0.005) else "🔍 explain"
    cc["status"] = cc.apply(cc_status, axis=1)
    done = int((cc["status"] != "⏳ pending").sum())

    def num(v, d=2, suffix=""):
        return "—" if pd.isna(v) else f"{v:,.{d}f}{suffix}"
    view = pd.DataFrame({
        "Year": cc["year"], "Item": cc["item"],
        "Annual report": [num(v, 2 if k == "eps" else 0) for v, k in zip(cc["annual_report"], cc["key"])],
        "Screener.in": [num(v, 2 if k == "eps" else 0) for v, k in zip(cc["screener"], cc["key"])],
        "Difference": [num(v) for v in cc["difference"]], "Diff %": [num(v, 2, "%") for v in cc["diff_pct"]],
        "Status": cc["status"]})
    show_table(view, hide_index=True)
    st.markdown(f'<div class="note">{done} of {len(cc)} values cross-checked. Small differences are normal: Screener '
                'sometimes groups lines differently (e.g. other income, or equity with/without minority interest).</div>',
                unsafe_allow_html=True)

    with st.expander("📐 Definitions and formulas used on this dashboard"):
        st.markdown(
            "- **Revenue** = revenue from operations (includes bullion sales; FY17–18 net of excise duty)\n"
            "- **Cost of goods sold** = materials consumed + purchases of stock-in-trade ± change in inventories\n"
            "- **EBITDA** = revenue − cost of goods − employee cost − other expenses\n"
            "- **EBIT** = profit before tax + finance cost + exceptional items\n"
            "- **ROE** = net profit ÷ average total equity · **ROCE** = EBIT ÷ average (equity + borrowings + gold on loan + leases)\n"
            "- **Debt** (for leverage & stress test) = borrowings + gold on loan + lease liabilities\n"
            "- **Inventory days** = inventory ÷ cost of goods × 365 · **Receivable days** = receivables ÷ revenue × 365\n"
            "- **Free cash flow** = operating cash flow − capex\n"
            "- **Accruals ratio** = (net profit − CFO) ÷ average total assets\n"
            "- **Beneish M-Score** = −4.84 + 0.920·DSRI + 0.528·GMI + 0.404·AQI + 0.892·SGI + 0.115·DEPI − 0.172·SGAI + 4.679·TATA − 0.327·LVGI\n"
            "- **CAGR** = (last ÷ first)^(1 ÷ years) − 1")


    xlsx = DATA_DIR / "Titan_Financials_FY17_FY26.xlsx"
    if xlsx.exists():
        st.download_button("⬇️ Download the full data file (Excel, with Sources sheet)", xlsx.read_bytes(), xlsx.name,
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="xlsx_dl")

    section("How we used AI")
    st.markdown(
        f"""<div class="card"><p>We used an AI assistant (Claude) to help write the Python code for this dashboard and to
        speed up locating line items in the annual-report PDFs. Every number is tied to the annual-report page listed in
        the source register, the statements are re-added automatically (data checks above), and the cross-check against
        Screener.in covers {cc_years}. The analysis, interpretation and final view were reviewed by the team.</p></div>""",
        unsafe_allow_html=True)


tab_over, tab_sum, tab_bot, tab_why, tab_stock, tab_pl, tab_seg, tab_bs, tab_ratio, tab_flags, tab_fc, tab_data = st.tabs([
    "🏛️ Overview", "🧭 Summary", "💬 Ask TitanBot", "✨ Why Titan", "📈 Share Price", "💰 P&L", "💎 Segments",
    "🏦 Balance Sheet", "🩺 Health Check", "🚩 Red Flags", "🔮 Forecast", "📚 Data",
])

# ---------- shared numbers for the selected range ----------
rev_cagr = cagr(M.loc[FIRST, "rev_base"], M.loc[LAST, "rev_base"], N_YRS)
pat_cagr = cagr(M.loc[FIRST, "pat"], M.loc[LAST, "pat"], N_YRS)
eps_cagr = cagr(M.loc[FIRST, "eps"], M.loc[LAST, "eps"], N_YRS)
loss_years = [y for y in SEL if M.loc[y, "pat"] <= 0]
cum_cfo, cum_pat = M["cfo"].sum(), M["pat"].sum()


# =====================================================================
# TAB 1: OVERVIEW
# =====================================================================
with tab_over:
    tab_banner("building", "Company at a glance", "Who Titan is, how big it has grown, and whether it makes money.", "bars")
    # ---- Verdict: is Titan profitable? ----
    if not loss_years:
        v_cls, v_icon = "", "✅"
        v_title = f"Is Titan profitable? Yes — net profit in every one of the {len(SEL)} years ({FIRST}–{LAST})."
    else:
        v_cls, v_icon = "warn", "⚠️"
        v_title = f"Titan made a loss in {', '.join(loss_years)}."
    best = M["pat"].idxmax()
    worst = M["pat"].idxmin()
    v_body = (
        f"Net profit moved from <b>{crore(M.loc[FIRST, 'pat'])}</b> in {FIRST} to <b>{crore(M.loc[LAST, 'pat'])}</b> in {LAST} "
        f"(growth of <b>{pct(pat_cagr)}</b> a year), while {REV_LABEL.lower()} grew <b>{pct(rev_cagr)}</b> a year. "
        f"Return on equity in {LAST} was <b>{pct(M.loc[LAST, 'roe'])}</b> — strong for a retailer. "
        f"Best year: {best}; weakest: {worst}. "
        f"Watch-out: Titan holds a lot of gold inventory, so operating cash flow is volatile — over this period it "
        f"turned only <b>{pct(cum_cfo / cum_pat * 100, 0)}</b> of profits into operating cash."
    )
    st.markdown(f'<div class="verdict {v_cls}"><div class="v-title">{v_icon} {v_title}</div>'
                f'<div class="v-body">{v_body}</div></div>', unsafe_allow_html=True)

    kpi_row([
        kpi(f"{REV_LABEL.split(' (')[0]} · {LAST}", crore(M.loc[LAST, "rev_base"]), yoy("rev_base")),
        kpi(f"Net profit · {LAST}", crore(M.loc[LAST, "pat"]), yoy("pat")),
        kpi(f"EBITDA margin · {LAST}", pct(M.loc[LAST, "ebitda_margin"]), note=f"EBITDA {crore(M.loc[LAST, 'ebitda'])}"),
        kpi(f"Return on equity · {LAST}", pct(M.loc[LAST, "roe"]), note="Profit ÷ average shareholders' equity"),
        kpi(f"EPS · {LAST}", f"₹{M.loc[LAST, 'eps']:.2f}", yoy("eps")),
        kpi(f"Dividend / share · {LAST}", f"₹{M.loc[LAST, 'dps']:g}", yoy("dps"),
            note=f"Payout {pct(M.loc[LAST, 'payout_ratio'], 0)} of EPS"),
    ])

    c1, c2 = st.columns([1.25, 1], gap="large")
    with c1:
        st.markdown(
            f"""<div class="card"><h4>About the company</h4>
            <p>Titan is India's largest branded jewellery and watch company. It started in 1984 as a joint venture
            between the <b>Tata Group</b> and the <b>Tamil Nadu Industrial Development Corporation (TIDCO)</b>,
            began operations in 1987 as Titan Watches, and entered jewellery in 1994 with <b>Tanishq</b>.
            Today jewellery brings in roughly nine of every ten rupees of revenue, while watches, eyewear (Titan Eye+),
            sarees (Taneira), fragrances (SKINN), bags (IRTH) and an engineering arm (TEAL) make up the rest.</p>
            <div class="fact-grid">
              <div class="fact"><div class="f-l">Founded</div><div class="f-v">1984 · Hosur, TN</div></div>
              <div class="fact"><div class="f-l">Headquarters</div><div class="f-v">Bengaluru</div></div>
              <div class="fact"><div class="f-l">Promoters</div><div class="f-v">Tata Group + TIDCO · {SHARE.iloc[0, -1]:.1f}%</div></div>
              <div class="fact"><div class="f-l">Retail network</div><div class="f-v">3,603 stores (Mar 2026)</div></div>
              <div class="fact"><div class="f-l">Managing Director</div><div class="f-v">Ajoy Chawla</div></div>
              <div class="fact"><div class="f-l">Listed on</div><div class="f-v">NSE · BSE · Nifty 50</div></div>
            </div></div>""",
            unsafe_allow_html=True,
        )
    with c2:
        segs = seg_table("revenue").loc[LAST]
        fig = go.Figure(go.Pie(
            labels=segs.index, values=segs.values, hole=0.62, sort=False, direction="clockwise",
            marker=dict(colors=[SEGMENT_COLORS[s] for s in segs.index], line=dict(color=SURFACE, width=2)),
            textinfo="percent", textposition="inside", insidetextorientation="horizontal", textfont=dict(color="#FFFFFF", size=12),
            hovertemplate="<b>%{label}</b><br>₹%{value:,.0f} cr<br>%{percent}<extra></extra>",
        ))
        fig.add_annotation(text=f"<b>{crore(segs.sum())}</b><br><span style='font-size:11px'>total income {LAST}</span>",
                           showarrow=False, font=dict(size=15, color=INK))
        style_fig(fig, f"Where the money comes from · {LAST}", height=330, hovermode="closest")
        fig.update_layout(legend=dict(orientation="v", x=1.02, y=0.5, xanchor="left", yanchor="middle"))
        show_chart(fig, "ov_donut")

    c1, c2 = st.columns([1.25, 1], gap="large")
    with c1:
        base = M.iloc[0]
        fig = go.Figure()
        for col, name, color in [("rev_base", "Revenue", GOLD), ("pat", "Net profit", BLUE), ("total_equity", "Equity", AQUA)]:
            idx = M[col] / base[col] * 100
            fig.add_trace(go.Scatter(
                x=SEL, y=idx, name=name, mode="lines+markers", line=dict(color=color, width=2.4),
                marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                customdata=M[col], hovertemplate=f"{name}: %{{y:.0f}} (actual %{{customdata:,.2f}})<extra></extra>",
            ))
            fig.add_annotation(x=SEL[-1], y=idx.iloc[-1], text=f"{name} {idx.iloc[-1]/100:.1f}x", showarrow=False,
                               xanchor="left", xshift=8, font=dict(color=INK2, size=11))
        fig.add_hline(y=100, line=dict(color="rgba(140,128,110,0.40)", width=1))
        style_fig(fig, f"Growth since {FIRST} (indexed, {FIRST} = 100)", height=360)
        fig.update_layout(margin=dict(r=90), legend=dict(y=-0.13))
        fig.update_xaxes(tickangle=0, tickfont=dict(size=10.5))   # flat year labels, so they never run into the legend
        show_chart(fig, "ov_index")
    with c2:
        latest_col = SHARE.columns[-1]
        sh = SHARE[latest_col]
        fig = go.Figure(go.Pie(
            labels=sh.index, values=sh.values, hole=0.6, sort=False,
            marker=dict(colors=[GOLD, BLUE, AQUA, VIOLET], line=dict(color=SURFACE, width=2)),
            textinfo="percent", textposition="inside", insidetextorientation="horizontal", textfont=dict(color="#FFFFFF", size=12),
            hovertemplate="<b>%{label}</b><br>%{value:.2f}%<extra></extra>",
        ))
        style_fig(fig, f"Who owns Titan · {latest_col}", height=360, hovermode="closest")
        fig.update_layout(legend=dict(orientation="v", x=1.02, y=0.5, xanchor="left", yanchor="middle"))
        show_chart(fig, "ov_share")

    section("Key milestones", "From the annual reports")
    st.markdown(
        f"""<div class="timeline">
        <div class="tl-item"><div class="tl-year">1984 – 1994</div><div class="tl-text">Incorporated as a Tata–TIDCO joint venture; Titan watches launched in 1987; entered jewellery with Tanishq in 1994, later eyewear.</div></div>
        <div class="tl-item"><div class="tl-year">FY2016-17 · Demonetisation</div><div class="tl-text">Cash-heavy jewellery demand was hit in Nov–Dec 2016; a Voluntary Retirement Scheme cost ₹103 cr (exceptional item).</div></div>
        <div class="tl-item"><div class="tl-year">FY2017-18 · GST arrives</div><div class="tl-text">GST replaced excise duty from July 2017; net profit jumped {M_ALL.loc['FY18','pat_growth']:.0f}% to {crore(FIN.loc['FY18','pat'])}.</div></div>
        <div class="tl-item"><div class="tl-year">FY2018-19 · IL&FS write-down</div><div class="tl-text">A ₹145 cr impairment on inter-corporate deposits; revenue still reached {crore(FIN.loc['FY19','revenue'])}.</div></div>
        <div class="tl-item"><div class="tl-year">FY2020-21 · COVID year</div><div class="tl-text">Stores shut for weeks; revenue held at {crore(FIN.loc['FY21','revenue'])} but net profit fell {abs(M_ALL.loc['FY21','pat_growth']):.0f}% to {crore(FIN.loc['FY21','pat'])}.</div></div>
        <div class="tl-item"><div class="tl-year">FY2021-22 · Rebound</div><div class="tl-text">Net profit more than doubled to {crore(FIN.loc['FY22','pat'])} as weddings and festivals came back.</div></div>
        <div class="tl-item"><div class="tl-year">FY2023-24 · CaratLane buy-out</div><div class="tl-text">Raised its CaratLane stake to ~99.99% (₹4,621 cr paid to the founders) — this is why reported equity dips in FY24.</div></div>
        <div class="tl-item"><div class="tl-year">FY2024-25 · ₹50,000 cr club</div><div class="tl-text">Crossed ₹50,000 crore of annual revenue for the first time.</div></div>
        <div class="tl-item"><div class="tl-year">FY2025-26 · Record year</div><div class="tl-text">Bought 67% of Damas Jewellery (GCC); revenue {crore(FIN.loc['FY26','revenue'])} and net profit up {M_ALL.loc['FY26','pat_growth']:.0f}% to {crore(FIN.loc['FY26','pat'])}.</div></div>
        </div>""",
        unsafe_allow_html=True,
    )


# =====================================================================
# TAB: SUMMARY (added) - cockpit view, code in summary_tab() above
# =====================================================================
with tab_sum:
    tab_banner("compass", "Summary cockpit", "The whole ten-year story on one screen, with a signal for each page.", "dials")
    summary_tab()


# =====================================================================
# TAB: ASK TITANBOT (chatbot)
#   The "brain" is in chatbot.py - it reads the same numbers as the charts.
# =====================================================================
def bot_price_info():
    """Live price summary for TitanBot (None when offline)."""
    df, status, _ = load_price_history(NSE_SYMBOL)
    if df is None or len(df) < 2:
        return None
    close = df["Close"]
    end = df.index.max()
    q = get_quote(NSE_SYMBOL)
    last = q["last"] if q else float(close.iloc[-1])
    prev = q["prev"] if (q and q["prev"]) else float(close.iloc[-2])

    def ret(years):
        s = close[close.index >= end - pd.DateOffset(years=years)]
        return (float(close.iloc[-1]) / float(s.iloc[0]) - 1) * 100 if len(s) > 1 else None

    yr = df[df.index >= end - pd.Timedelta(days=365)]
    when = (q["time"].strftime("live · %d %b %Y, %I:%M %p IST") if (q and q["live"])
            else f"last close · {end:%d %b %Y}")
    return {"last": last, "chg": (last / prev - 1) * 100 if prev else 0.0, "when": when,
            "mcap": last * SHARES_OUTSTANDING_CR, "pe": last / FIN.loc[YEARS[-1], "eps"],
            "low52": float(yr["Low"].min()), "high52": float(yr["High"].max()),
            "ret1y": ret(1), "ret5y": ret(5)}


CORE_REVENUE = FIN["revenue"] - FIN["bullion_sales"]      # revenue without bullion (gold-bar) sales
FC_BASE = {"revenue": float(CORE_REVENUE.iloc[-1])}       # forecasts start from the latest actual year


def preset_forecasts(n_years):
    """Bear / Base / Bull forecasts (used by TitanBot and the Forecast tab)."""
    return {name: fc.preset_forecast(name, FC_BASE, n_years, shares_cr=SHARES_OUTSTANDING_CR, last_fy=YEARS[-1])
            for name in fc.SCENARIOS}


BOT = TitanBot(
    fin=FIN, metrics=compute_metrics(FIN, exclude_bullion=False),
    seg_rev=seg_table("revenue", fold_corporate=False), seg_ebit=seg_table("ebit", fold_corporate=False),
    shareholding=SHARE, years=YEARS, price_fn=bot_price_info, forecast_fn=preset_forecasts,
)


def bot_chart(spec):
    """Turns the small chart description from TitanBot into a Plotly chart."""
    if spec["kind"] == "compare":
        fig = go.Figure()
        fig.add_trace(go.Bar(x=spec["labels"], y=spec["va"], name=spec["a"], marker_color=BLUE,
                             hovertemplate=f"{spec['a']}: ₹%{{y:,.0f}} cr<extra></extra>"))
        fig.add_trace(go.Bar(x=spec["labels"], y=spec["vb"], name=spec["b"], marker_color=GOLD,
                             hovertemplate=f"{spec['b']}: ₹%{{y:,.0f}} cr<extra></extra>"))
        style_fig(fig, spec["title"], height=300)
        fig.update_layout(barmode="group")
        return fig
    base = SEGMENT_COLORS.get(spec.get("segment"), GOLD)
    hl = spec.get("highlight")
    d, pre, suf = spec.get("decimals", 0), spec.get("prefix", ""), spec.get("suffix", "")
    labels = [f"{pre}{v:,.{d}f}{suf}" for v in spec["y"]]
    if spec["kind"] == "line":
        sizes = [13 if (hl and x == hl) else 8 for x in spec["x"]]
        fig = go.Figure(go.Scatter(
            x=spec["x"], y=spec["y"], mode="lines+markers+text", text=labels, textposition="top center",
            textfont=dict(color=INK2, size=11), line=dict(color=base, width=2.2),
            marker=dict(size=sizes, color=base, line=dict(color=SURFACE, width=2)),
            hovertemplate="%{x}: %{text}<extra></extra>"))
        lo, hi = min(spec["y"]), max(spec["y"])
        pad = (hi - lo) * 0.3 or abs(hi) * 0.2 or 1
        fig.update_yaxes(range=[min(0, lo - pad), hi + pad])
    else:
        colors = [base if (hl is None or x == hl) else "rgba(140,128,110,0.26)" for x in spec["x"]]
        fstart = spec.get("forecast_from")
        is_fc = [bool(fstart) and spec["x"].index(x) >= spec["x"].index(fstart) for x in spec["x"]]
        fig = go.Figure(go.Bar(x=spec["x"], y=spec["y"], marker_color=colors, text=labels, textposition="outside",
                               marker_pattern=dict(shape=["/" if f else "" for f in is_fc], fgcolor=HATCH,
                                                   solidity=0.25),
                               textfont=dict(color=INK2, size=11), cliponaxis=False,
                               hovertemplate="%{x}: %{text}<extra></extra>"))
        if fstart:
            fig.add_vline(x=spec["x"].index(fstart) - 0.5, line=dict(color="rgba(212,175,55,0.5)", width=1, dash="dot"))
            fig.add_annotation(x=spec["x"].index(fstart) - 0.5, y=1.02, yref="paper", text="forecast →",
                               showarrow=False, xanchor="left", font=dict(color=MUTED, size=11))
        fig.update_yaxes(range=[min(0, min(spec["y"]) * 1.2), max(spec["y"]) * 1.2])
    style_fig(fig, spec["title"], height=290, legend=False, ysuffix=suf, yprefix=pre, hovermode="closest")
    return fig


with tab_bot:
    st.markdown(
        """<div class="sc-hero"><h2>💬 Ask TitanBot</h2>
        <p>Type any question about Titan's finances in <b>English or Hinglish</b> — for example
        <i>“How was FY24?”</i>, <i>“FY26 kaisa raha?”</i>, <i>“compare FY22 vs FY26”</i> or <i>“debt kitna hai?”</i>.
        TitanBot answers instantly from the annual-report numbers (FY2016-17 to FY2025-26), with a chart.
        It runs fully inside this Python app — no paid AI service needed.</p></div>""",
        unsafe_allow_html=True)

    if "chat" not in st.session_state:
        st.session_state.chat = [{"role": "assistant", **BOT.answer("hi")}]

    st.markdown('<div class="note" style="margin-bottom:6px">Quick questions — click one:</div>', unsafe_allow_html=True)
    clicked = None
    sug_cols = st.columns(4)
    for i, sug in enumerate(SUGGESTIONS):
        with sug_cols[i % 4]:
            if stretch_button(sug, key=f"sugg_{i}"):
                clicked = sug

    chat_box = st.container()
    typed = st.chat_input("Ask TitanBot… e.g. “FY24 kaisa raha?” or “profit in 2023”", key="bot_input")
    question = typed or clicked
    if question:
        st.session_state.chat.append({"role": "user", "text": question})
        st.session_state.chat.append({"role": "assistant", **BOT.answer(question)})

    with chat_box:
        for i, msg in enumerate(st.session_state.chat):
            with st.chat_message(msg["role"], avatar="⌚" if msg["role"] == "assistant" else "🧑‍💼"):
                st.markdown(msg["text"])
                if msg.get("table"):
                    show_table(pd.DataFrame(msg["table"]), hide_index=True)
                if msg.get("chart"):
                    show_chart(bot_chart(msg["chart"]), key=f"botchart_{i}")

    c1, c2 = st.columns([1, 5])
    with c1:
        if stretch_button("🧹 Clear chat", key="clear_chat"):
            st.session_state.chat = [{"role": "assistant", **BOT.answer("hi")}]
            st.rerun()
    with c2:
        st.markdown('<div class="note" style="padding-top:8px">TitanBot is rule-based: it understands questions about '
                    'revenue, profit, margins, EPS, dividend, ROE/ROCE, debt, cash flow, inventory, segments, share price, '
                    'shareholding, history and USPs. Years can be written as FY24, 2023-24 or 2024.</div>',
                    unsafe_allow_html=True)


# =====================================================================
# TAB: WHY TITAN (USP showcase) - drawings & facts live in showcase.py
# =====================================================================
with tab_why:
    st.markdown(
        """<div class="sc-hero"><h2>✨ What makes Titan, Titan</h2>
        <p>Titan's edge is <b>engineering + trust + reach</b>: watches thin enough to set world records, jewellery
        customers can verify, and India's widest lifestyle retail network. Hover over (or tap) the cards to flip them.</p></div>""",
        unsafe_allow_html=True)
    st.markdown(showcase.stats_html(), unsafe_allow_html=True)

    section("Signature products", "Original illustrations · hover or tap a card to see the facts behind it")
    st.markdown(showcase.cards_html(), unsafe_allow_html=True)

    c1, c2 = st.columns([1.25, 1], gap="large")
    with c1:
        section("How slim is slim?", "Titan Edge next to everyday objects — drawn to scale")
        st.markdown(showcase.slim_html(), unsafe_allow_html=True)
    with c2:
        section("Quick facts", "Changes every few seconds")
        st.markdown(showcase.did_you_know_html(), unsafe_allow_html=True)

    section("Innovation timeline", "Hover over a dot for the story")
    tl = showcase.TIMELINE
    xs = list(range(len(tl)))
    levels = [1.0, -1.0, 1.7, -1.7]
    ys = [levels[i % 4] for i in xs]
    fig = go.Figure()
    for x, y in zip(xs, ys):
        fig.add_shape(type="line", x0=x, x1=x, y0=0, y1=y * 0.82, line=dict(color="rgba(212,175,55,0.35)", width=1))
    fig.add_hline(y=0, line=dict(color="rgba(212,175,55,0.55)", width=2))
    fig.add_trace(go.Scatter(
        x=xs, y=[0] * len(xs), mode="markers", marker=dict(size=13, color=ACCENT, line=dict(color=SURFACE, width=3)),
        customdata=[[e[0], e[1], e[2]] for e in tl],
        hovertemplate="<b>%{customdata[0]} · %{customdata[1]}</b><br>%{customdata[2]}<extra></extra>", showlegend=False))
    fig.add_trace(go.Scatter(
        x=xs, y=ys, mode="text", text=[f"<b>{e[0]}</b><br>{e[1]}" for e in tl],
        textposition=["top center" if y > 0 else "bottom center" for y in ys],
        textfont=dict(color=INK, size=12), customdata=[[e[0], e[1], e[2]] for e in tl],
        hovertemplate="<b>%{customdata[0]} · %{customdata[1]}</b><br>%{customdata[2]}<extra></extra>", showlegend=False))
    style_fig(fig, None, height=330, legend=False, hovermode="closest")
    fig.update_xaxes(visible=False, range=[-0.6, len(xs) - 0.4])
    fig.update_yaxes(visible=False, range=[-2.9, 2.9])
    show_chart(fig, "why_timeline")
    st.markdown('<div class="note">Facts come from Titan\'s annual reports and company releases; product drawings are '
                'original illustrations, not photographs.</div>', unsafe_allow_html=True)


# =====================================================================
# TAB 2: SHARE PRICE (LIVE)
# =====================================================================
with tab_stock:
    tab_banner("chart", "Share price", "Live NSE price, returns, valuation and what an investment would be worth today.", "candles")
    with st.spinner("Fetching Titan share prices from Yahoo Finance…"):
        px_df, px_status, px_msg = load_price_history(NSE_SYMBOL)

    if px_df is None:
        st.warning(
            "Couldn't load share prices. Check that the internet is on and that `yfinance` is installed "
            "(`pip install yfinance`), then press **Refresh prices now** in the sidebar. "
            f"(Technical detail: {px_msg})"
        )
    else:
        if px_status == "live":
            st.caption(f"🟢 {px_msg}")
        else:
            st.info(f"🟠 {px_msg}")

        c1, c2, c3 = st.columns([2.2, 1.3, 1.6])
        with c1:
            period = st.radio("Period", ["1M", "6M", "YTD", "1Y", "3Y", "5Y", "10Y", "Max"], index=5,
                              horizontal=True, key="px_period")
        with c2:
            ctype = st.radio("Chart", ["Candles", "Line"], index=1, horizontal=True, key="px_type")
        with c3:
            ma_choice = st.multiselect("Moving averages", ["50-day", "200-day"], default=["200-day"], key="px_ma")

        close = px_df["Close"]
        ma50, ma200 = close.rolling(50).mean(), close.rolling(200).mean()
        end = px_df.index.max()
        starts = {
            "1M": end - pd.DateOffset(months=1), "6M": end - pd.DateOffset(months=6),
            "YTD": pd.Timestamp(end.year, 1, 1), "1Y": end - pd.DateOffset(years=1),
            "3Y": end - pd.DateOffset(years=3), "5Y": end - pd.DateOffset(years=5),
            "10Y": end - pd.DateOffset(years=10), "Max": px_df.index.min(),
        }
        start = max(starts[period], px_df.index.min())
        view = px_df[px_df.index >= start]
        vclose = view["Close"]

        # ---- quick stats for the chosen period ----
        days = (vclose.index[-1] - vclose.index[0]).days
        period_ret = (vclose.iloc[-1] / vclose.iloc[0] - 1) * 100
        period_cagr = cagr(vclose.iloc[0], vclose.iloc[-1], days / 365.25) if days > 365 else np.nan
        vol = vclose.pct_change().std() * np.sqrt(252) * 100
        drawdown = (vclose / vclose.cummax() - 1).min() * 100
        last252 = px_df[px_df.index >= end - pd.Timedelta(days=365)]
        hi52, lo52 = last252["High"].max(), last252["Low"].min()
        kpi_row([
            kpi(f"Return · {period}", pct(period_ret), note=f"₹{inr(vclose.iloc[0], 0)} → ₹{inr(vclose.iloc[-1], 0)}"),
            kpi("Yearly growth (CAGR)", pct(period_cagr) if not math.isnan(period_cagr) else "–",
                note="Only shown for periods longer than 1 year"),
            kpi("Volatility (annual)", pct(vol), note="How much the price swings"),
            kpi("Biggest fall in period", pct(drawdown), note="Peak-to-bottom drop"),
            kpi("52-week high / low", f"₹{inr(hi52)}", note=f"Low ₹{inr(lo52)} · now {pct((close.iloc[-1]/hi52-1)*100)} from high"),
        ])

        # ---- price chart + volume ----
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.76, 0.24], vertical_spacing=0.03)
        if ctype == "Candles":
            fig.add_trace(go.Candlestick(
                x=view.index, open=view["Open"], high=view["High"], low=view["Low"], close=view["Close"],
                name="Titan", increasing=dict(line=dict(color=AQUA, width=1), fillcolor=AQUA),
                decreasing=dict(line=dict(color=BAD, width=1), fillcolor=BAD)), row=1, col=1)
        else:
            fig.add_trace(go.Scatter(
                x=view.index, y=vclose, name="Titan close", mode="lines",
                line=dict(color=ACCENT, width=2), fill="tozeroy", fillcolor="rgba(212,175,55,0.07)",
                hovertemplate="₹%{y:,.2f}<extra>Close</extra>"), row=1, col=1)
        if "50-day" in ma_choice:
            fig.add_trace(go.Scatter(x=view.index, y=ma50.loc[view.index], name="50-day average",
                                     line=dict(color=BLUE, width=1.6), hovertemplate="₹%{y:,.0f}<extra>50-day avg</extra>"),
                          row=1, col=1)
        if "200-day" in ma_choice:
            fig.add_trace(go.Scatter(x=view.index, y=ma200.loc[view.index], name="200-day average",
                                     line=dict(color=VIOLET, width=1.6), hovertemplate="₹%{y:,.0f}<extra>200-day avg</extra>"),
                          row=1, col=1)
        fig.add_trace(go.Bar(x=view.index, y=view["Volume"], name="Volume", marker_color="rgba(184,134,43,0.45)",
                             hovertemplate="%{y:,.0f} shares<extra>Volume</extra>", showlegend=False), row=2, col=1)
        style_fig(fig, f"Titan share price · {period}", height=560)
        lo, hi = view["Low"].min(), view["High"].max()
        fig.update_yaxes(range=[lo * 0.95, hi * 1.03], tickprefix="₹", row=1, col=1)
        fig.update_yaxes(tickformat="~s", zeroline=False, row=2, col=1)
        fig.update_xaxes(rangeslider_visible=False, rangebreaks=[dict(bounds=["sat", "mon"])])
        fig.update_layout(bargap=0, barcornerradius=0)
        show_chart(fig, "px_main")

        # ---- Titan vs Nifty ----
        bench_df, bench_status, _ = load_price_history(BENCHMARK_SYMBOL)
        if bench_df is not None:
            section(f"Titan vs {BENCHMARK_NAME}", "Both start at 100 on the first day of the chosen period, so you can compare returns directly")
            joined = pd.concat([vclose.rename("Titan"), bench_df["Close"].rename(BENCHMARK_NAME)],
                               axis=1, sort=True).dropna()
            if len(joined) > 2:
                idx = joined / joined.iloc[0] * 100
                fig = go.Figure()
                for col, color in [("Titan", GOLD), (BENCHMARK_NAME, BLUE)]:
                    fig.add_trace(go.Scatter(x=idx.index, y=idx[col], name=col, line=dict(color=color, width=2.2),
                                             hovertemplate=f"{col}: %{{y:.1f}}<extra></extra>"))
                    fig.add_annotation(x=idx.index[-1], y=idx[col].iloc[-1], text=f"{col} {idx[col].iloc[-1]-100:+.0f}%",
                                       showarrow=False, xanchor="left", xshift=6, font=dict(color=INK2, size=11))
                fig.add_hline(y=100, line=dict(color="rgba(140,128,110,0.40)", width=1))
                style_fig(fig, None, height=340)
                fig.update_layout(margin=dict(r=110))
                fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"])])
                show_chart(fig, "px_bench")

        # ---- valuation at each financial-year end ----
        section("Valuation at each year-end", "Share price on the last trading day of March vs that year's earnings (P/E) and dividend")
        rows = []
        for y in YEARS:
            before = close[close.index <= fy_end_date(y)]
            if before.empty:
                continue
            price = float(before.iloc[-1])
            eps_y, dps_y = FIN.loc[y, "eps"], FIN.loc[y, "dps"]
            rows.append({"Year": y, "Price (₹)": price, "EPS (₹)": eps_y, "P/E (x)": price / eps_y,
                         "Market cap (₹ cr)": price * SHARES_OUTSTANDING_CR,
                         "Dividend yield (%)": dps_y / price * 100,
                         "Price / Book (x)": price / (FIN.loc[y, "total_equity"] / SHARES_OUTSTANDING_CR)})
        val = pd.DataFrame(rows)
        if not val.empty:
            c1, c2 = st.columns([1.1, 1], gap="large")
            with c1:
                fig = go.Figure(go.Bar(x=val["Year"], y=val["P/E (x)"], marker_color=GOLD,
                                       text=[f"{v:.0f}x" for v in val["P/E (x)"]], textposition="outside",
                                       textfont=dict(color=INK2), cliponaxis=False,
                                       hovertemplate="%{x}: P/E %{y:.1f}x<extra></extra>"))
                style_fig(fig, "Price-to-earnings at year-end", height=340, ysuffix="x", legend=False, hovermode="closest")
                show_chart(fig, "px_pe")
            with c2:
                show_table(val, hide_index=True, column_config={
                    "Price (₹)": st.column_config.NumberColumn(format="%.0f"),
                    "EPS (₹)": st.column_config.NumberColumn(format="%.2f"),
                    "P/E (x)": st.column_config.NumberColumn(format="%.1f"),
                    "Market cap (₹ cr)": st.column_config.NumberColumn(format="%.0f"),
                    "Dividend yield (%)": st.column_config.NumberColumn(format="%.2f"),
                    "Price / Book (x)": st.column_config.NumberColumn(format="%.1f"),
                })

        # ---- monthly returns heat-map ----
        section("Monthly returns", "Blue = month went up, red = month went down")
        try:
            monthly = close.resample("ME").last()
        except ValueError:
            monthly = close.resample("M").last()
        mret = monthly.pct_change() * 100
        mret = mret[mret.index >= pd.Timestamp(end.year - 7, 1, 1)]
        heat = pd.DataFrame({"year": mret.index.year, "month": mret.index.strftime("%b"), "ret": mret.values})
        months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
        piv = heat.pivot(index="year", columns="month", values="ret").reindex(columns=months)
        zmax = float(np.nanpercentile(np.abs(piv.values), 95)) if piv.notna().any().any() else 10
        fig = go.Figure(go.Heatmap(
            z=piv.values, x=months, y=[str(y) for y in piv.index], zmid=0, zmin=-zmax, zmax=zmax,
            colorscale=[[0, "#D03B3B"], [0.5, "#4A463F"], [1, "#3987E5"]],
            text=[[("" if (isinstance(v, float) and math.isnan(v)) else f"{v:+.1f}%") for v in row] for row in piv.values],
            texttemplate="%{text}", textfont=dict(size=11, color="#FFFFFF"), xgap=2, ygap=2,
            hovertemplate="%{x} %{y}: %{z:+.1f}%<extra></extra>", colorbar=dict(ticksuffix="%", thickness=10),
        ))
        style_fig(fig, None, height=320, hovermode="closest")
        fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)", zeroline=False)
        show_chart(fig, "px_heat")

        # ---- what if I had invested? ----
        section("What if I had invested?", "Price growth only (dividends not included)")
        c1, c2, c3 = st.columns([1, 1, 2.2])
        with c1:
            amount = st.number_input("Amount invested (₹)", min_value=1000, value=100000, step=5000)
        with c2:
            default_start = (end - pd.DateOffset(years=5)).date()
            inv_date = st.date_input("Invested on", value=default_start,
                                     min_value=px_df.index.min().date(), max_value=end.date())
        bought = close[close.index >= pd.Timestamp(inv_date)]
        if len(bought) > 1:
            buy_px, now_px = float(bought.iloc[0]), float(close.iloc[-1])
            value_now = amount * now_px / buy_px
            yrs = (close.index[-1] - bought.index[0]).days / 365.25
            cards = [
                kpi("Titan investment today", f"₹{inr(value_now)}", note=f"Bought at ₹{inr(buy_px, 0)} on {bought.index[0]:%d %b %Y}"),
                kpi("Total gain", pct((value_now / amount - 1) * 100, 0),
                    note=f"CAGR {pct(cagr(buy_px, now_px, yrs))}" if yrs > 1 else None),
            ]
            if bench_df is not None:
                bb = bench_df["Close"][bench_df.index >= pd.Timestamp(inv_date)]
                if len(bb) > 1:
                    nifty_val = amount * float(bench_df["Close"].iloc[-1]) / float(bb.iloc[0])
                    cards.append(kpi(f"Same money in {BENCHMARK_NAME}", f"₹{inr(nifty_val)}",
                                     note=f"Gain {pct((nifty_val / amount - 1) * 100, 0)}"))
            with c3:
                kpi_row(cards)


# =====================================================================
# TAB 3: PROFIT & LOSS
# =====================================================================
with tab_pl:
    tab_banner("rupee", "Profit & loss", "Ten years of revenue, margins and profit, straight from the annual reports.", "bars")
    kpi_row([
        kpi(f"{REV_LABEL} · {LAST}", crore(M.loc[LAST, "rev_base"]), yoy("rev_base"),
            note=f"{pct(rev_cagr)} a year since {FIRST}"),
        kpi(f"EBITDA · {LAST}", crore(M.loc[LAST, "ebitda"]), yoy("ebitda"), note=f"Margin {pct(M.loc[LAST, 'ebitda_margin'])}"),
        kpi(f"Profit before tax · {LAST}", crore(M.loc[LAST, "pbt"]), yoy("pbt")),
        kpi(f"Net profit · {LAST}", crore(M.loc[LAST, "pat"]), yoy("pat"), note=f"{pct(pat_cagr)} a year since {FIRST}"),
        kpi(f"EPS · {LAST}", f"₹{M.loc[LAST, 'eps']:.2f}", yoy("eps")),
    ])

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=SEL, y=M["core_revenue"], name="Core business", marker_color=GOLD,
                             marker_line=dict(color=SURFACE, width=1.5),
                             hovertemplate="Core business: ₹%{y:,.0f} cr<extra></extra>"))
        if not exclude_bullion:
            fig.add_trace(go.Bar(x=SEL, y=M["bullion_sales"], name="Bullion (gold bar) sales", marker_color=BLUE,
                                 marker_line=dict(color=SURFACE, width=1.5),
                                 hovertemplate="Bullion: ₹%{y:,.0f} cr<extra></extra>"))
        fig.add_trace(go.Scatter(x=SEL, y=M["rev_base"], mode="text", text=[inr(v) for v in M["rev_base"]],
                                 textposition="top center", textfont=dict(color=INK2, size=11), showlegend=False,
                                 hoverinfo="skip"))
        style_fig(fig, f"{REV_LABEL} (₹ crore)", height=380, legend=not exclude_bullion)
        fig.update_layout(barmode="stack")
        fig.update_yaxes(range=[0, M["rev_base"].max() * 1.15])
        show_chart(fig, "pl_rev")
    with c2:
        fig = go.Figure(go.Bar(x=SEL, y=M["pat"], marker_color=GOLD, text=[inr(v) for v in M["pat"]],
                               textposition="outside", textfont=dict(color=INK2, size=11), cliponaxis=False,
                               hovertemplate="%{x}: ₹%{y:,.0f} cr<extra>Net profit</extra>"))
        style_fig(fig, "Net profit after tax (₹ crore)", height=380, legend=False)
        fig.update_yaxes(range=[0, M["pat"].max() * 1.18])
        show_chart(fig, "pl_pat")

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure()
        for col, name, color in [("gross_margin", "Gross margin", GOLD), ("ebitda_margin", "EBITDA margin", BLUE),
                                 ("pat_margin", "Net profit margin", AQUA)]:
            fig.add_trace(go.Scatter(x=SEL, y=M[col], name=name, mode="lines+markers",
                                     line=dict(color=color, width=2.2), marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                                     hovertemplate=f"{name}: %{{y:.1f}}%<extra></extra>"))
        style_fig(fig, "Margins (% of revenue)", height=360, ysuffix="%")
        show_chart(fig, "pl_margin")
    with c2:
        gr = M[["revenue_growth", "pat_growth"]].dropna()
        fig = go.Figure()
        for col, name, color in [("revenue_growth", "Revenue growth", GOLD), ("pat_growth", "Net profit growth", BLUE)]:
            fig.add_trace(go.Bar(x=list(gr.index), y=gr[col], name=name, marker_color=color,
                                 hovertemplate=f"{name}: %{{y:+.1f}}%<extra></extra>"))
        style_fig(fig, "Year-on-year growth", height=360, ysuffix="%")
        show_chart(fig, "pl_growth")

    section("How revenue turns into profit", "Pick a year — each bar shows what is added or taken away on the way to net profit")
    wy = st.selectbox("Year", SEL[::-1], key="wf_year", format_func=lambda y: FY_LONG.get(y, y))
    r = FIN.loc[wy]
    ebitda_y = r["revenue"] - r["cogs"] - r["employee_cost"] - r["other_expenses"]
    steps = [
        ("Revenue", r["revenue"], "absolute"), ("Cost of goods", -r["cogs"], "relative"),
        ("Employee cost", -r["employee_cost"], "relative"), ("Other expenses", -r["other_expenses"], "relative"),
        ("EBITDA", ebitda_y, "total"), ("Other income", r["other_income"], "relative"),
        ("Depreciation", -r["depreciation"], "relative"), ("Interest", -r["finance_cost"], "relative"),
        ("One-offs & JV", r["share_of_jv"] - r["exceptional"], "relative"), ("Tax", -r["tax"], "relative"),
        ("Net profit", r["pat"], "total"),
    ]
    fig = go.Figure(go.Waterfall(
        x=[s[0] for s in steps], y=[0 if s[2] == "total" else s[1] for s in steps], measure=[s[2] for s in steps],
        text=[inr(s[1]) for s in steps], textposition="outside", textfont=dict(color=INK2, size=11),
        increasing=dict(marker=dict(color=AQUA)), decreasing=dict(marker=dict(color="#C9505A")),
        totals=dict(marker=dict(color=GOLD)), connector=dict(line=dict(color="rgba(140,128,110,0.40)", width=1)),
        hovertemplate="%{x}: ₹%{text} cr<extra></extra>", cliponaxis=False,
    ))
    style_fig(fig, f"{FY_LONG.get(wy, wy)}: from ₹{inr(r['revenue'])} cr revenue to ₹{inr(r['pat'])} cr profit",
              height=420, legend=False, hovermode="closest")
    show_chart(fig, "pl_waterfall")
    st.markdown('<div class="note">Gold bars are totals; red bars reduce profit; green bars add to it. '
                'Cost of goods = raw materials + purchases ± change in inventory.</div>', unsafe_allow_html=True)

    section("Common-size P&L", "Every line as a % of revenue — shows where each rupee of sales goes")
    cs = pd.DataFrame({
        "Cost of goods sold": M["cogs"] / M["revenue"] * 100,
        "Employee cost": M["employee_cost"] / M["revenue"] * 100,
        "Other expenses (incl. ads)": M["other_expenses"] / M["revenue"] * 100,
        "EBITDA": M["ebitda"] / M["revenue"] * 100,
        "Depreciation": M["depreciation"] / M["revenue"] * 100,
        "Interest": M["finance_cost"] / M["revenue"] * 100,
        "Tax": M["tax"] / M["revenue"] * 100,
        "Net profit": M["pat"] / M["revenue"] * 100,
    }).T
    show_table(cs, column_config={c: st.column_config.NumberColumn(format="%.1f%%") for c in cs.columns})

    pl_extras()   # added


# =====================================================================
# TAB 4: SEGMENTS
# =====================================================================
with tab_seg:
    tab_banner("diamond", "Segments", "Jewellery, watches, eyecare and the rest: how much each business sells and earns.", "ring")
    rev_seg = seg_table("revenue").loc[SEL]
    ebit_seg = seg_table("ebit", fold_corporate=False).loc[SEL]
    seg_names = list(SEGMENT_COLORS.keys())

    cards = []
    for s in seg_names:
        g = cagr(rev_seg.loc[FIRST, s], rev_seg.loc[LAST, s], N_YRS)
        share = rev_seg.loc[LAST, s] / rev_seg.loc[LAST].sum() * 100
        cards.append(kpi(f"{s} · {LAST}", crore(rev_seg.loc[LAST, s]),
                         note=f"{pct(share)} of total · grew {pct(g)} a year"))
    kpi_row(cards)

    c1, c2 = st.columns([1.35, 1], gap="large")
    with c1:
        fig = go.Figure()
        for s in seg_names:
            fig.add_trace(go.Bar(x=SEL, y=rev_seg[s], name=s, marker_color=SEGMENT_COLORS[s],
                                 marker_line=dict(color=SURFACE, width=1.5),
                                 hovertemplate=f"{s}: ₹%{{y:,.0f}} cr<extra></extra>"))
        style_fig(fig, "Revenue by segment (₹ crore, incl. other income)", height=420)
        fig.update_layout(barmode="stack")
        show_chart(fig, "seg_stack")
    with c2:
        mix_year = st.selectbox("Revenue mix for year", SEL[::-1], key="mix_year", format_func=lambda y: FY_LONG.get(y, y))
        mix = seg_table("revenue").loc[mix_year]
        fig = go.Figure(go.Pie(
            labels=mix.index, values=mix.values, hole=0.6, sort=False,
            marker=dict(colors=[SEGMENT_COLORS[s] for s in mix.index], line=dict(color=SURFACE, width=2)),
            textinfo="percent", textposition="inside", insidetextorientation="horizontal", textfont=dict(color="#FFFFFF", size=12),
            hovertemplate="<b>%{label}</b><br>₹%{value:,.0f} cr<br>%{percent}<extra></extra>"))
        style_fig(fig, None, height=345, hovermode="closest")
        fig.update_layout(legend=dict(orientation="h", y=-0.08, x=0.5, xanchor="center", yanchor="top"))
        show_chart(fig, "seg_pie")

    fig = make_subplots(rows=1, cols=4, subplot_titles=seg_names, horizontal_spacing=0.05)
    for i, s in enumerate(seg_names, start=1):
        fig.add_trace(go.Bar(x=SEL, y=ebit_seg[s], name=s, marker_color=SEGMENT_COLORS[s], showlegend=False,
                             hovertemplate=f"{s} %{{x}}: ₹%{{y:,.0f}} cr<extra></extra>"), row=1, col=i)
    style_fig(fig, "Segment profit (EBIT, ₹ crore) — each segment on its own scale", height=330,
              legend=False, hovermode="closest")
    fig.update_annotations(font=dict(color=INK2, size=13))
    fig.update_layout(margin=dict(t=80))
    show_chart(fig, "seg_ebit")

    c1, c2 = st.columns([1.4, 1], gap="large")
    with c1:
        fig = go.Figure()
        for s in ["Jewellery", "Watches & Wearables", "EyeCare"]:
            margin = ebit_seg[s] / seg_table("revenue", fold_corporate=False).loc[SEL, s] * 100
            fig.add_trace(go.Scatter(x=SEL, y=margin, name=s, mode="lines+markers",
                                     line=dict(color=SEGMENT_COLORS[s], width=2.2),
                                     marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                                     hovertemplate=f"{s}: %{{y:.1f}}%<extra></extra>"))
        style_fig(fig, "Segment EBIT margin (%)", height=380, ysuffix="%")
        show_chart(fig, "seg_margin")
    with c2:
        prof = ebit_seg[seg_names].loc[LAST].clip(lower=0)
        fig = go.Figure(go.Pie(
            labels=prof.index, values=prof.values, hole=0.6, sort=False,
            marker=dict(colors=[SEGMENT_COLORS[s] for s in prof.index], line=dict(color=SURFACE, width=2)),
            textinfo="percent", textposition="inside", insidetextorientation="horizontal",
            textfont=dict(color="#FFFFFF", size=12),
            hovertemplate="<b>%{label}</b><br>EBIT ₹%{value:,.0f} cr<br>%{percent}<extra></extra>"))
        style_fig(fig, f"Who earns the profit · {LAST}", height=380, hovermode="closest")
        fig.update_layout(legend=dict(orientation="h", y=-0.05, x=0.5, xanchor="center", yanchor="top"))
        show_chart(fig, "seg_profit_pie")
    st.markdown('<div class="note">Segment revenue includes other income, so the totals equal “total income”. '
                '“Others” = Taneira, SKINN, IRTH, TEAL (engineering & automation) and corporate income. '
                'Segment profit is before interest, tax and one-off items.</div>', unsafe_allow_html=True)

    section("The brand portfolio")
    st.markdown(
        f"""<div class="brand-grid">
        <div class="brand"><div class="b-head"><span class="b-dot" style="background:{GOLD}"></span>Jewellery</div>
          <div class="b-names">Tanishq · Mia · Zoya · CaratLane · beYon (lab-grown diamonds) · Damas (GCC, 67% owned since Jan 2026)</div></div>
        <div class="brand"><div class="b-head"><span class="b-dot" style="background:{BLUE}"></span>Watches & Wearables</div>
          <div class="b-names">Titan · Fastrack · Sonata · Raga · Edge · Xylys · Nebula · smart watches; sold via Titan World, Helios & Helios Luxe</div></div>
        <div class="brand"><div class="b-head"><span class="b-dot" style="background:{AQUA}"></span>EyeCare</div>
          <div class="b-names">Titan Eye+ stores · Fastrack & Titan eyewear · sunglasses · lenses</div></div>
        <div class="brand"><div class="b-head"><span class="b-dot" style="background:{VIOLET}"></span>Others / Emerging</div>
          <div class="b-names">Taneira (sarees) · SKINN (fragrances) · IRTH (women's bags) · TEAL (aerospace, defence & automation)</div></div>
        </div>""",
        unsafe_allow_html=True,
    )

    section("Segment table", f"₹ crore · growth is the yearly average (CAGR) from {FIRST} to {LAST}")
    tbl = seg_table("revenue", fold_corporate=False).loc[SEL].T
    tbl[f"CAGR {FIRST}–{LAST}"] = [cagr(tbl.loc[s, FIRST], tbl.loc[s, LAST], N_YRS) for s in tbl.index]
    show_table(tbl, column_config={**{y: st.column_config.NumberColumn(format="%.0f") for y in SEL},
                                   f"CAGR {FIRST}–{LAST}": st.column_config.NumberColumn(format="%.1f%%")})


# =====================================================================
# TAB 5: BALANCE SHEET & CASH FLOW
# =====================================================================
with tab_bs:
    tab_banner("bank", "Balance sheet & cash flow", "What Titan owns, how it is funded, and where the cash went.", "scale")
    kpi_row([
        kpi(f"Shareholders' equity · {LAST}", crore(M.loc[LAST, "total_equity"]), yoy("total_equity"),
            note=f"Book value ₹{M.loc[LAST, 'bvps']:.0f} per share"),
        kpi(f"Inventory · {LAST}", crore(M.loc[LAST, "inventories"]), yoy("inventories"), good_when_up=False,
            note=f"{M.loc[LAST, 'inventory_days']:.0f} days of cost of sales"),
        kpi(f"Borrowings · {LAST}", crore(M.loc[LAST, "borrowings"]), yoy("borrowings"), good_when_up=False,
            note=f"+ gold on loan {crore(M.loc[LAST, 'gold_on_loan'])}"),
        kpi(f"Operating cash flow · {LAST}", crore(M.loc[LAST, "cfo"]), note=f"Free cash flow {crore(M.loc[LAST, 'fcf'])}"),
        kpi(f"Cash & liquid investments · {LAST}", crore(M.loc[LAST, "liquid_funds"])),
    ])

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure()
        for col, name, color in [("total_equity", "Shareholders' equity", GOLD), ("borrowings", "Borrowings", BLUE),
                                 ("gold_on_loan", "Gold on loan", AQUA), ("lease_liabilities", "Lease liabilities", VIOLET)]:
            fig.add_trace(go.Bar(x=SEL, y=M[col], name=name, marker_color=color, marker_line=dict(color=SURFACE, width=1.5),
                                 hovertemplate=f"{name}: ₹%{{y:,.0f}} cr<extra></extra>"))
        style_fig(fig, "How Titan funds itself (₹ crore)", height=400)
        fig.update_layout(barmode="stack")
        show_chart(fig, "bs_funding")
    with c2:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=SEL, y=M["inventories"], name="Inventory", marker_color=GOLD,
                             hovertemplate="Inventory: ₹%{y:,.0f} cr<extra></extra>"))
        fig.add_trace(go.Bar(x=SEL, y=M["liquid_funds"], name="Cash & liquid investments", marker_color=BLUE,
                             hovertemplate="Cash & investments: ₹%{y:,.0f} cr<extra></extra>"))
        fig.add_trace(go.Bar(x=SEL, y=M["ppe"], name="Property, plant & equipment", marker_color=AQUA,
                             hovertemplate="PPE: ₹%{y:,.0f} cr<extra></extra>"))
        style_fig(fig, "Key assets (₹ crore)", height=400)
        fig.update_layout(barmode="group")
        show_chart(fig, "bs_assets")
    st.markdown('<div class="note"><b>Gold on loan</b>: Titan borrows physical gold from banks instead of buying it, '
                'which protects it from gold-price swings. It works like debt, so it is shown separately. '
                'The dip in equity in FY24 is because ₹4,621 cr paid to buy out CaratLane minority shareholders was '
                'adjusted against reserves.</div>', unsafe_allow_html=True)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure()
        for col, name, color in [("cfo", "Operating", GOLD), ("cfi", "Investing", BLUE), ("cff", "Financing", AQUA)]:
            fig.add_trace(go.Bar(x=SEL, y=M[col], name=name, marker_color=color,
                                 hovertemplate=f"{name}: ₹%{{y:,.0f}} cr<extra></extra>"))
        style_fig(fig, "Cash flows (₹ crore)", height=380)
        fig.update_layout(barmode="group")
        show_chart(fig, "cf_main")
    with c2:
        fig = go.Figure()
        fig.add_trace(go.Bar(x=SEL, y=M["pat"], name="Net profit", marker_color=GOLD,
                             hovertemplate="Net profit: ₹%{y:,.0f} cr<extra></extra>"))
        fig.add_trace(go.Bar(x=SEL, y=M["cfo"], name="Operating cash flow", marker_color=BLUE,
                             hovertemplate="Operating cash flow: ₹%{y:,.0f} cr<extra></extra>"))
        fig.add_trace(go.Bar(x=SEL, y=M["fcf"], name="Free cash flow", marker_color=AQUA,
                             hovertemplate="Free cash flow: ₹%{y:,.0f} cr<extra></extra>"))
        style_fig(fig, "Profit vs actual cash generated (₹ crore)", height=380)
        fig.update_layout(barmode="group")
        show_chart(fig, "cf_quality")
    st.markdown(f'<div class="note">Free cash flow = operating cash flow − capex. Across {FIRST}–{LAST}, '
                f'Titan earned {crore(cum_pat)} of profit but generated {crore(cum_cfo)} of operating cash — '
                f'most of the gap went into building up jewellery inventory as the business (and the gold price) grew.</div>',
                unsafe_allow_html=True)

    c1, c2 = st.columns(2, gap="large")
    with c1:
        fig = go.Figure(go.Bar(x=SEL, y=M["dps"], marker_color=GOLD, text=[f"₹{v:g}" for v in M["dps"]],
                               textposition="outside", textfont=dict(color=INK2), cliponaxis=False,
                               hovertemplate="%{x}: ₹%{y} per share<extra>Dividend</extra>"))
        style_fig(fig, "Dividend per share (₹)", height=340, legend=False, yprefix="₹")
        fig.update_yaxes(range=[0, M["dps"].max() * 1.22])
        show_chart(fig, "div_dps")
    with c2:
        fig = go.Figure(go.Scatter(x=SEL, y=M["inventory_days"], mode="lines+markers+text",
                                   text=[f"{v:.0f}" for v in M["inventory_days"]], textposition="top center",
                                   textfont=dict(color=INK2, size=11),
                                   line=dict(color=GOLD, width=2.2), marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                                   hovertemplate="%{x}: %{y:.0f} days<extra>Inventory days</extra>"))
        style_fig(fig, "Inventory days (how long stock sits before it is sold)", height=340, legend=False)
        fig.update_yaxes(range=[0, M["inventory_days"].max() * 1.2])
        show_chart(fig, "bs_invdays")

    bs_extras()   # added


# =====================================================================
# TAB 6: RATIOS & HEALTH CHECK
# =====================================================================
with tab_ratio:
    tab_banner("heart", "Health check", "Key ratios with simple pass / watch / fail tests.", "gauge")
    # ---------- health check scorecard ----------
    section("Financial health check", f"Simple pass / watch / fail tests on {FIRST}–{LAST} (rules of thumb, not investment advice)")

    def grade(value, good, okay, higher_better=True):
        if value is None or (isinstance(value, float) and math.isnan(value)):
            return "watch"
        if higher_better:
            return "pass" if value >= good else ("watch" if value >= okay else "fail")
        return "pass" if value <= good else ("watch" if value <= okay else "fail")

    inv_change = (M.loc[LAST, "inventory_days"] / M.loc[FIRST, "inventory_days"] - 1) * 100
    checks = [
        ("Profitable every year", "Yes" if not loss_years else f"Loss in {len(loss_years)} yr",
         "pass" if not loss_years else "fail", "Net profit was positive in every year of the range."),
        ("Revenue growth (CAGR)", pct(rev_cagr), grade(rev_cagr, 15, 8), "Pass ≥ 15% a year · watch 8–15%."),
        ("Profit growth (CAGR)", pct(pat_cagr), grade(pat_cagr, 15, 8), "Pass ≥ 15% a year · watch 8–15%."),
        (f"Return on equity ({LAST})", pct(M.loc[LAST, "roe"]), grade(M.loc[LAST, "roe"], 20, 12), "Pass ≥ 20% · watch 12–20%."),
        (f"ROCE ({LAST})", pct(M.loc[LAST, "roce"]), grade(M.loc[LAST, "roce"], 15, 10), "Pass ≥ 15% · watch 10–15%."),
        (f"Interest coverage ({LAST})", fmt_ratio(M.loc[LAST, "interest_coverage"], "x"),
         grade(M.loc[LAST, "interest_coverage"], 5, 2), "Pass ≥ 5x · watch 2–5x."),
        (f"Debt-to-equity ({LAST})", fmt_ratio(M.loc[LAST, "debt_equity"], "x"),
         grade(M.loc[LAST, "debt_equity"], 1, 2, higher_better=False), "Bank borrowings only. Pass ≤ 1x · watch 1–2x."),
        ("Cash conversion (total CFO ÷ total PAT)", pct(cum_cfo / cum_pat * 100, 0),
         grade(cum_cfo / cum_pat * 100, 80, 40), "Pass ≥ 80% · watch 40–80%. Gold inventory build-up eats cash."),
        ("Inventory days trend", f"{inv_change:+.0f}%", grade(inv_change, 10, 30, higher_better=False),
         f"Change from {FIRST} to {LAST}. Rising days = stock sits longer."),
        ("Dividend every year", "Yes" if (M["dps"] > 0).all() else "No",
         "pass" if (M["dps"] > 0).all() else "watch", "Paid a dividend in every year of the range."),
    ]
    icon = {"pass": ("✅", GOOD, "Pass"), "watch": ("⚠️", WARN, "Watch"), "fail": ("❌", BAD, "Fail")}
    score = sum(1 for c in checks if c[2] == "pass")
    rows_html = "".join(
        f'<div class="score-row"><div>{icon[g][0]}</div><div class="s-name">{n}</div>'
        f'<div class="s-val">{v} <span style="color:{icon[g][1]};font-size:0.75rem;font-weight:700">{icon[g][2]}</span></div>'
        f'<div class="s-why">{why}</div></div>'
        for n, v, g, why in checks
    )
    c1, c2 = st.columns([2.3, 1], gap="large")
    with c1:
        st.markdown(f'<div class="card" style="padding:4px 4px">{rows_html}</div>', unsafe_allow_html=True)
    with c2:
        fig = go.Figure(go.Indicator(
            mode="gauge+number", value=score, number=dict(suffix=f" / {len(checks)}", font=dict(color=INK, size=36)),
            gauge=dict(axis=dict(range=[0, len(checks)], tickcolor=MUTED, tickfont=dict(color=MUTED)),
                       bar=dict(color=ACCENT, thickness=0.28), bgcolor="rgba(140,128,110,0.08)", borderwidth=0,
                       steps=[dict(range=[0, len(checks) * 0.5], color="rgba(208,59,59,0.18)"),
                              dict(range=[len(checks) * 0.5, len(checks) * 0.75], color="rgba(250,178,25,0.16)"),
                              dict(range=[len(checks) * 0.75, len(checks)], color="rgba(12,163,12,0.18)")]),
        ))
        style_fig(fig, "Health score", height=280, legend=False, hovermode=False)
        fig.update_layout(margin=dict(l=30, r=30, t=60, b=10))
        show_chart(fig, "health_gauge")
        verdict = ("Financially strong" if score >= 8 else "Healthy with some watch-points" if score >= 6
                   else "Mixed picture" if score >= 4 else "Weak")
        st.markdown(f'<div class="card"><h4>{verdict}</h4><p>Titan passes {score} of {len(checks)} tests. '
                    f'Profitability and returns are excellent; the main watch-points are cash tied up in gold '
                    f'inventory and rising gold-linked borrowings.</p></div>', unsafe_allow_html=True)

    # ---------- ratio explorer ----------
    section("Ratio explorer", "Pick any ratio to see how it moved")
    rname = st.selectbox("Ratio", list(RATIOS.keys()), index=0, key="ratio_pick")
    col, unit, hib, meaning = RATIOS[rname]
    c1, c2 = st.columns([2.2, 1], gap="large")
    with c1:
        fig = go.Figure(go.Scatter(
            x=SEL, y=M[col], mode="lines+markers+text", text=[fmt_ratio(v, unit) for v in M[col]],
            textposition="top center", textfont=dict(color=INK2, size=11),
            line=dict(color=GOLD, width=2.4), marker=dict(size=9, line=dict(color=SURFACE, width=2)),
            hovertemplate="%{x}: %{text}<extra></extra>"))
        style_fig(fig, rname, height=360, legend=False)
        lo_v, hi_v = float(np.nanmin(M[col])), float(np.nanmax(M[col]))
        pad = (hi_v - lo_v) * 0.25 or abs(hi_v) * 0.2 or 1
        fig.update_yaxes(range=[min(0, lo_v - pad), hi_v + pad])
        show_chart(fig, "ratio_line")
    with c2:
        trend = M[col].iloc[-1] - M[col].iloc[0]
        direction = "improved" if (hib and trend > 0) or (hib is False and trend < 0) else (
            "weakened" if hib is not None else "changed")
        st.markdown(f'<div class="card"><h4>What it means</h4><p>{meaning}</p>'
                    f'<p><b>{FIRST}:</b> {fmt_ratio(M[col].iloc[0], unit)} &nbsp;→&nbsp; <b>{LAST}:</b> {fmt_ratio(M[col].iloc[-1], unit)}'
                    f'<br>The ratio has <b>{direction}</b> over the period.</p></div>', unsafe_allow_html=True)

    # ---------- compare two years ----------
    section("Compare any two years")
    c1, c2, _ = st.columns([1, 1, 2])
    with c1:
        ya = st.selectbox("From", YEARS, index=0, key="cmp_a", format_func=lambda y: FY_LONG.get(y, y))
    with c2:
        yb = st.selectbox("To", YEARS, index=len(YEARS) - 1, key="cmp_b", format_func=lambda y: FY_LONG.get(y, y))
    cmp_items = [("Revenue", "rev_base"), ("EBITDA", "ebitda"), ("Net profit", "pat"), ("EPS (₹)", "eps"),
                 ("Total equity", "total_equity"), ("Inventory", "inventories"), ("Borrowings", "borrowings"),
                 ("Operating cash flow", "cfo")]
    cmp_cards = []
    for name, c in cmp_items:
        a, b = M_ALL.loc[ya, c], M_ALL.loc[yb, c]
        chg = (b / a - 1) * 100 if a > 0 else None
        val = f"₹{b:.2f}" if c == "eps" else crore(b)
        good_up = c not in ("inventories", "borrowings")
        d = ""
        if chg is not None:
            color = GOOD if (chg >= 0) == good_up else BAD
            d = f'<div class="k-delta" style="color:{color}">{"▲" if chg >= 0 else "▼"} {abs(chg):.0f}% <span>vs {ya}</span></div>'
        prev_txt = f"₹{a:.2f}" if c == "eps" else crore(a)
        cmp_cards.append(f'<div class="kpi"><div class="k-label">{name} · {yb}</div><div class="k-value">{val}</div>{d}'
                         f'<div class="k-note">{ya}: {prev_txt}</div></div>')
    kpi_row(cmp_cards)

    # ---------- full ratio table ----------
    section("All ratios", "Values for every year in the selected range")
    ratio_tbl = pd.DataFrame({name: [fmt_ratio(M.loc[y, c], u) for y in SEL] for name, (c, u, _, _) in RATIOS.items()},
                             index=SEL).T
    show_table(ratio_tbl)
    st.markdown('<div class="note">ROE and ROCE use the average of opening and closing balances '
                f'(for {YEARS[0]} the closing balance is used). EBIT = profit before tax + interest + exceptional items.</div>',
                unsafe_allow_html=True)

    health_extras()   # added


# =====================================================================
# TAB: RED FLAGS (added) - code in flags_tab() above, maths in redflags.py
# =====================================================================
with tab_flags:
    tab_banner("flag", "Red flag check", "Warning signs to check — not proof of wrongdoing.", "flags")
    flags_tab()


# =====================================================================
# TAB: FORECAST (scenario + statistical trend) - maths lives in forecast.py
# =====================================================================
FC_KEYS = {"growth": "fc_growth", "fade": "fc_fade", "ebitda": "fc_ebitda", "tax": "fc_tax", "payout": "fc_payout"}
ADV_KEYS = {"dep": "fc_dep", "interest": "fc_interest", "other_income": "fc_oi"}


def _apply_preset():
    name = st.session_state.get("fc_preset", "Base")
    if name in fc.SCENARIOS:
        for k, key in FC_KEYS.items():
            st.session_state[key] = float(fc.SCENARIOS[name][k])
        for k, key in ADV_KEYS.items():
            st.session_state[key] = float(fc.ADVANCED_DEFAULTS[k])


def _mark_custom():
    st.session_state["fc_preset"] = "Custom"


if "fc_preset" not in st.session_state:
    st.session_state["fc_preset"] = "Base"
    _apply_preset()

with tab_fc:
    st.markdown(
        """<div class="sc-hero"><h2>🔮 Forecast — Titan FY27 to FY31</h2>
        <p>Pick a scenario or move the sliders: the projected revenue, profit, EPS and dividend update instantly.
        Forecasts start from FY26 revenue <b>excluding bullion</b> (gold-bar) sales. These are model estimates for
        learning — not predictions you should invest on.</p></div>""", unsafe_allow_html=True)

    hist_core = CORE_REVENUE
    n_hist = len(YEARS) - 1
    ref_cagr = cagr(hist_core.iloc[0], hist_core.iloc[-1], n_hist)
    ref_cagr3 = cagr(hist_core.iloc[-4], hist_core.iloc[-1], 3)
    hist_margin = (M_ALL["ebitda"] / hist_core * 100)

    # ---------- controls ----------
    c1, c2 = st.columns([1.6, 1])
    with c1:
        st.radio("Scenario", ["Bear", "Base", "Bull", "Custom"], key="fc_preset", horizontal=True,
                 on_change=_apply_preset,
                 help="Bear / Base / Bull load ready-made assumptions. Moving any slider switches to Custom.")
    with c2:
        n_ahead = st.slider("Years to forecast", 1, 5, 5, key="fc_years")
    if st.session_state["fc_preset"] in fc.SCENARIOS:
        st.markdown(f'<div class="note">📌 {fc.SCENARIO_NOTES[st.session_state["fc_preset"]]}</div>',
                    unsafe_allow_html=True)

    s1, s2, s3, s4, s5 = st.columns(5)
    with s1:
        st.slider("Revenue growth, first year (%)", 0.0, 40.0, step=0.5, key="fc_growth", on_change=_mark_custom,
                  help=f"History: {ref_cagr:.1f}% a year over {YEARS[0]}–{YEARS[-1]}, {ref_cagr3:.1f}% over the last 3 years.")
    with s2:
        st.slider("Growth slows by (pts / year)", 0.0, 5.0, step=0.5, key="fc_fade", on_change=_mark_custom,
                  help="Big companies usually grow a bit slower each year. 1 = 18%, 17%, 16% …")
    with s3:
        st.slider("EBITDA margin (%)", 6.0, 16.0, step=0.1, key="fc_ebitda", on_change=_mark_custom,
                  help=f"{YEARS[-1]} actual: {hist_margin.iloc[-1]:.1f}% · {len(YEARS)}-year average: {hist_margin.mean():.1f}% (on revenue excl. bullion).")
    with s4:
        st.slider("Tax rate (%)", 18.0, 32.0, step=0.5, key="fc_tax", on_change=_mark_custom,
                  help=f"FY26 actual: {M_ALL.loc[YEARS[-1], 'tax_rate']:.1f}%")
    with s5:
        st.slider("Dividend payout (%)", 0.0, 60.0, step=1.0, key="fc_payout", on_change=_mark_custom,
                  help=f"FY26 actual: {M_ALL.loc[YEARS[-1], 'payout_ratio']:.0f}% of EPS")
    with st.expander("Advanced: smaller costs as % of revenue"):
        a1, a2, a3 = st.columns(3)
        with a1:
            st.slider("Depreciation (%)", 0.5, 2.0, step=0.05, key="fc_dep", on_change=_mark_custom)
        with a2:
            st.slider("Interest cost (%)", 0.5, 3.0, step=0.05, key="fc_interest", on_change=_mark_custom)
        with a3:
            st.slider("Other income (%)", 0.0, 1.5, step=0.05, key="fc_oi", on_change=_mark_custom)

    ss = st.session_state
    mine = fc.scenario_forecast(FC_BASE, n_ahead, ss.fc_growth, ss.fc_fade, ss.fc_ebitda, ss.fc_tax, ss.fc_payout,
                                dep=ss.fc_dep, interest=ss.fc_interest, other_income=ss.fc_oi,
                                shares_cr=SHARES_OUTSTANDING_CR, last_fy=YEARS[-1])
    rng = preset_forecasts(n_ahead)
    bear, bull = rng["Bear"], rng["Bull"]
    fy_end = mine.index[-1]
    last = YEARS[-1]

    kpi_row([
        kpi(f"Revenue excl. bullion · {fy_end}E", crore(mine.loc[fy_end, "revenue"]),
            note=f"{pct(cagr(hist_core.iloc[-1], mine.loc[fy_end, 'revenue'], n_ahead))} a year from {last}"),
        kpi(f"Net profit · {fy_end}E", crore(mine.loc[fy_end, "pat"]),
            note=f"{pct(cagr(FIN.loc[last, 'pat'], mine.loc[fy_end, 'pat'], n_ahead))} a year from {last}"),
        kpi(f"EPS · {fy_end}E", f"₹{mine.loc[fy_end, 'eps']:.1f}", note=f"{last} actual ₹{FIN.loc[last, 'eps']:.2f}"),
        kpi(f"Dividend / share · {fy_end}E", f"₹{mine.loc[fy_end, 'dps']:.1f}", note=f"{last} actual ₹{FIN.loc[last, 'dps']:g}"),
        kpi(f"Net margin · {fy_end}E", pct(mine.loc[fy_end, "pat_margin"]),
            note=f"{last} actual {pct(FIN.loc[last, 'pat'] / hist_core.iloc[-1] * 100)}"),
    ])

    def fc_bar_chart(hist_vals, col, title, decimals=0):
        fig = go.Figure()
        fig.add_trace(go.Bar(x=YEARS, y=hist_vals, name="Actual", marker_color=GOLD,
                             hovertemplate="%{x}: ₹%{y:,.0f} cr<extra>Actual</extra>"))
        err_hi = np.clip(bull[col].values - mine[col].values, 0, None)
        err_lo = np.clip(mine[col].values - bear[col].values, 0, None)
        fig.add_trace(go.Bar(
            x=list(mine.index), y=mine[col], name="Forecast (your scenario)", marker_color="rgba(212,175,55,0.55)",
            marker_pattern=dict(shape="/", fgcolor=HATCH, solidity=0.3),
            error_y=dict(type="data", symmetric=False, array=err_hi, arrayminus=err_lo, color="rgba(140,128,110,0.9)", thickness=1.2,
                         width=6),
            customdata=np.stack([bear[col].values, bull[col].values], axis=1),
            hovertemplate="%{x}E: ₹%{y:,.0f} cr<br>Bear–Bull: ₹%{customdata[0]:,.0f} – ₹%{customdata[1]:,.0f} cr"
                          "<extra>Forecast</extra>"))
        fig.add_vline(x=len(YEARS) - 0.5, line=dict(color="rgba(212,175,55,0.5)", width=1, dash="dot"))
        fig.add_annotation(x=len(YEARS) - 0.5, y=1.0, yref="paper", text="forecast →", showarrow=False,
                           xanchor="left", font=dict(color=MUTED, size=11))
        style_fig(fig, title, height=380, hovermode="closest")
        fig.update_layout(barmode="overlay")
        fig.update_xaxes(tickangle=0, tickfont=dict(size=9.5))
        return fig

    c1, c2 = st.columns(2, gap="large")
    with c1:
        show_chart(fc_bar_chart(hist_core.values, "revenue", "Revenue excl. bullion (₹ crore)"), "fc_rev")
    with c2:
        show_chart(fc_bar_chart(FIN["pat"].values, "pat", "Net profit (₹ crore)"), "fc_pat")
    st.markdown('<div class="note">Striped bars = your forecast. The thin whiskers show the range between the '
                '<b>Bear</b> and <b>Bull</b> scenarios.</div>', unsafe_allow_html=True)

    c1, c2 = st.columns([1.2, 1], gap="large")
    with c1:
        fig = go.Figure()
        fx = list(mine.index)
        fig.add_trace(go.Scatter(x=fx + fx[::-1], y=list(bull["eps"]) + list(bear["eps"])[::-1], fill="toself",
                                 mode="lines", fillcolor="rgba(212,175,55,0.12)", line=dict(width=0), hoverinfo="skip",
                                 name="Bear–Bull range"))
        fig.add_trace(go.Scatter(x=YEARS, y=FIN["eps"], name="Actual EPS", mode="lines+markers",
                                 line=dict(color=GOLD, width=2.4), marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                                 hovertemplate="%{x}: ₹%{y:.2f}<extra>Actual</extra>"))
        fig.add_trace(go.Scatter(x=[YEARS[-1]] + fx, y=[FIN.loc[last, "eps"]] + list(mine["eps"]),
                                 name="Forecast EPS", mode="lines+markers", line=dict(color=ACCENT, width=2.4, dash="dash"),
                                 marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                                 hovertemplate="%{x}: ₹%{y:.1f}<extra>Forecast</extra>"))
        style_fig(fig, "Earnings per share (₹)", height=360, yprefix="₹")
        fig.update_xaxes(categoryorder="array", categoryarray=YEARS + fx, tickangle=0, tickfont=dict(size=9.5))
        show_chart(fig, "fc_eps")
    with c2:
        tbl = pd.DataFrame({
            "Revenue growth": [f"{v:.1f}%" for v in mine["growth"]],
            "Revenue (₹ cr)": [inr(v) for v in mine["revenue"]],
            "EBITDA (₹ cr)": [inr(v) for v in mine["ebitda"]],
            "Net profit (₹ cr)": [inr(v) for v in mine["pat"]],
            "Net margin": [f"{v:.1f}%" for v in mine["pat_margin"]],
            "EPS (₹)": [f"{v:.1f}" for v in mine["eps"]],
            "Dividend (₹)": [f"{v:.1f}" for v in mine["dps"]],
        }, index=[f"{y}E" for y in mine.index]).T
        section("Forecast table", "E = estimate")
        show_table(tbl)

    # ---------- what could the share be worth? ----------
    section("What could the share be worth?", "Simple maths: forecast EPS × a P/E multiple you choose (illustrative only)")
    live = bot_price_info()
    cur_pe = live["pe"] if live else 60.0
    c1, c2 = st.columns([1, 2.2], gap="large")
    with c1:
        pe_pick = st.slider("P/E multiple", 20, 100, int(min(max(round(cur_pe / 5) * 5, 20), 100)), step=5,
                            key="fc_pe", help="How many times yearly earnings investors pay. Titan has usually "
                                              "traded at a high P/E because of its steady growth.")
        if live:
            st.markdown(f'<div class="note">Today: ₹{inr(live["last"], 0)} per share, which is '
                        f'{live["pe"]:.0f}× {last} EPS.</div>', unsafe_allow_html=True)
        st.markdown('<div class="note">This is a classroom illustration, not a price target or investment advice.</div>',
                    unsafe_allow_html=True)
    with c2:
        implied = mine["eps"] * pe_pick
        fig = go.Figure(go.Bar(x=[f"{y}E" for y in mine.index], y=implied, marker_color=GOLD,
                               text=[f"₹{inr(v)}" for v in implied], textposition="outside", cliponaxis=False,
                               textfont=dict(color=INK2, size=11),
                               hovertemplate="%{x}: ₹%{y:,.0f} per share<extra></extra>"))
        if live:
            fig.add_hline(y=live["last"], line=dict(color=BLUE, width=1.5, dash="dot"),
                          annotation_text=f"today ₹{inr(live['last'], 0)}", annotation_position="top left",
                          annotation_font=dict(color=BLUE, size=11))
        style_fig(fig, f"Implied value per share at {pe_pick}× earnings", height=320, legend=False, yprefix="₹",
                  hovermode="closest")
        fig.update_yaxes(range=[0, max(implied.max(), live["last"] if live else 0) * 1.2])
        show_chart(fig, "fc_value")

    # ---------- sensitivity ----------
    section("Sensitivity: what matters most?",
            f"Net profit in {fy_end}E (₹ crore) if growth or margin turn out different — your other settings stay the same")
    g0, m0 = ss.fc_growth, ss.fc_ebitda
    g_list = [g0 + d for d in (-8, -4, 0, 4, 8)]
    m_list = [round(m0 + d, 1) for d in (-1.2, -0.6, 0, 0.6, 1.2)]
    grid = np.array([[fc.scenario_forecast(FC_BASE, n_ahead, g, ss.fc_fade, m, ss.fc_tax, ss.fc_payout,
                                           dep=ss.fc_dep, interest=ss.fc_interest, other_income=ss.fc_oi,
                                           shares_cr=SHARES_OUTSTANDING_CR, last_fy=last)["pat"].iloc[-1]
                      for m in m_list] for g in g_list])
    text = [[("★ " if (i == 2 and j == 2) else "") + inr(v) for j, v in enumerate(row)] for i, row in enumerate(grid)]
    fig = go.Figure(go.Heatmap(
        z=grid, x=[f"{m:.1f}%" for m in m_list], y=[f"{g:.1f}%" for g in g_list], text=text, texttemplate="%{text}",
        textfont=dict(size=12, color="#FFFFFF"), xgap=3, ygap=3,
        colorscale=[[0, "#2A2216"], [0.5, "#7A5A1C"], [1, "#D4AF37"]], showscale=False,
        hovertemplate="Growth %{y}, EBITDA margin %{x}<br>Net profit ₹%{z:,.0f} cr<extra></extra>"))
    style_fig(fig, None, height=330, legend=False, hovermode="closest")
    fig.update_xaxes(title=dict(text="EBITDA margin →", font=dict(color=MUTED, size=12)), side="bottom")
    fig.update_yaxes(title=dict(text="First-year revenue growth →", font=dict(color=MUTED, size=12)),
                     gridcolor="rgba(0,0,0,0)", zeroline=False, autorange="reversed")
    show_chart(fig, "fc_sens")
    st.markdown('<div class="note">★ = your current scenario. Brighter = more profit.</div>', unsafe_allow_html=True)

    # ---------- statistical trend ----------
    section("Statistical trend forecast", "No assumptions — just extends the past growth trend (log-linear regression) with an 80% range")
    c1, c2, c3 = st.columns([1.3, 1.2, 1.5])
    with c1:
        t_metric = st.selectbox("Metric", ["Revenue excl. bullion", "Net profit", "EPS"], key="fc_tmetric")
    with c2:
        drop_covid = st.toggle("Leave out FY21 (COVID year)", value=True, key="fc_dropcovid",
                               help="FY21 was distorted by lockdowns, so it can bend the trend.")
    series = {"Revenue excl. bullion": hist_core, "Net profit": FIN["pat"], "EPS": FIN["eps"]}[t_metric]
    hist_fit, tfc, info = fc.trend_forecast(series, n_ahead, exclude=("FY21",) if drop_covid else ())
    with c3:
        st.markdown(f'<div class="note" style="padding-top:6px">Trend growth: <b style="color:var(--t-gold-h)">'
                    f'{info["growth"]:.1f}% a year</b> · fit quality R² = {info["r2"]:.2f} '
                    f'(1.0 = perfect) · based on {info["n"]} years.</div>', unsafe_allow_html=True)
    is_money = t_metric != "EPS"
    unit = "₹%{y:,.0f} cr" if is_money else "₹%{y:,.2f}"
    rfmt = ",.0f" if is_money else ",.1f"
    fig = go.Figure()
    fx = list(tfc.index)
    fig.add_trace(go.Scatter(x=fx + fx[::-1], y=list(tfc["high"]) + list(tfc["low"])[::-1], fill="toself",
                             mode="lines", fillcolor="rgba(57,135,229,0.14)", line=dict(width=0), hoverinfo="skip",
                             name="80% range"))
    fig.add_trace(go.Scatter(x=YEARS, y=hist_fit["trend"], name="Trend line", mode="lines",
                             line=dict(color="rgba(140,128,110,0.56)", width=1.5, dash="dot"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=YEARS, y=hist_fit["actual"], name="Actual", mode="lines+markers",
                             line=dict(color=GOLD, width=2.4), marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                             hovertemplate=f"%{{x}}: {unit}<extra>Actual</extra>"))
    fig.add_trace(go.Scatter(x=[YEARS[-1]] + fx, y=[hist_fit["trend"].iloc[-1]] + list(tfc["forecast"]),
                             name="Trend forecast", mode="lines+markers", line=dict(color=BLUE, width=2.4, dash="dash"),
                             marker=dict(size=8, line=dict(color=SURFACE, width=2)),
                             customdata=np.stack([[np.nan] + list(tfc["low"]), [np.nan] + list(tfc["high"])], axis=1),
                             hovertemplate=f"%{{x}}: {unit}<br>80% range: %{{customdata[0]:{rfmt}}} – %{{customdata[1]:{rfmt}}}"
                                           f"<extra>Trend</extra>"))
    if drop_covid:
        fig.add_annotation(x="FY21", y=float(series["FY21"]), text="left out", showarrow=True, arrowhead=0, ay=-30,
                           font=dict(color=MUTED, size=11), arrowcolor=MUTED)
    style_fig(fig, f"{t_metric}: actual and trend forecast", height=400, yprefix="₹")
    fig.update_xaxes(categoryorder="array", categoryarray=YEARS + fx, tickangle=0, tickfont=dict(size=10))
    show_chart(fig, "fc_trend")
    st.markdown(f'<div class="note">How to read it: if Titan keeps growing the way it did in the past, {t_metric.lower()} '
                f'in {fy_end} would land around <b>{"₹" + inr(tfc["forecast"].iloc[-1]) + (" cr" if is_money else "")}</b>, '
                f'most likely between {"₹" + inr(tfc["low"].iloc[-1])} and {"₹" + inr(tfc["high"].iloc[-1])}'
                f'{" cr" if is_money else ""}. Compare this with your scenario above — if your numbers are far above '
                f'the trend, you are assuming Titan does better than its own history.</div>', unsafe_allow_html=True)

    st.write("")
    bad_case_studio()   # added: bad-case stress test


# =====================================================================
# TAB 7: DATA & SOURCES
# =====================================================================
with tab_data:
    tab_banner("database", "Data & sources", "Every number, the page it came from, and the automatic checks.", "grid")
    section("Raw data from the annual reports", "Consolidated figures in ₹ crore unless stated · edit the CSV files in the data/ folder to change them")
    raw = pd.read_csv(DATA_DIR / "titan_financials.csv")
    for stmt in ["Profit & Loss", "Balance Sheet", "Cash Flow"]:
        with st.expander(stmt, expanded=(stmt == "Profit & Loss")):
            part = raw[raw["statement"] == stmt].set_index("label")
            nice = pd.DataFrame({y: [f"{v:.2f}" if u == "Rs per share" else inr(v)
                                     for v, u in zip(part[y], part["unit"])] for y in YEARS}, index=part.index)
            nice.insert(0, "Unit", part["unit"].str.replace("Rs", "₹"))
            show_table(nice)
    with st.expander("Segments"):
        show_table(SEG_RAW, hide_index=True)
    with st.expander("Shareholding pattern (%)"):
        show_table(SHARE)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.download_button("⬇️ Financials CSV", (DATA_DIR / "titan_financials.csv").read_bytes(),
                           "titan_financials.csv", "text/csv")
    with c2:
        st.download_button("⬇️ Segments CSV", (DATA_DIR / "titan_segments.csv").read_bytes(),
                           "titan_segments.csv", "text/csv")
    with c3:
        out = M_ALL[[c for c, *_ in RATIOS.values()]].copy()
        out.columns = list(RATIOS.keys())
        st.download_button("⬇️ Ratios CSV", out.round(2).to_csv().encode(), "titan_ratios.csv", "text/csv")
    with c4:
        st.download_button("⬇️ Shareholding CSV", (DATA_DIR / "titan_shareholding.csv").read_bytes(),
                           "titan_shareholding.csv", "text/csv")

    # ---------- automatic checks that the numbers add up ----------
    section("Data checks", "The dashboard re-adds the numbers to make sure nothing was typed wrongly")
    f = FIN
    seg_all = SEG_RAW.set_index(["metric", "segment"])[YEARS].astype(float)
    tests = []
    for y in YEARS:
        r = f.loc[y]
        expenses = r["cogs"] + r["employee_cost"] + r["other_expenses"] + r["depreciation"] + r["finance_cost"]
        pbt_calc = r["revenue"] + r["other_income"] - expenses + r["share_of_jv"] - r["exceptional"]
        tests.append((f"{y}: revenue − expenses = profit before tax", abs(pbt_calc - r["pbt"]) <= 2))
        tests.append((f"{y}: profit before tax − tax = net profit", abs(r["pbt"] - r["tax"] - r["pat"]) <= 2))
        tests.append((f"{y}: segment revenues add up to total income",
                      abs(seg_all.loc["revenue", y].sum() - (r["revenue"] + r["excise_duty"] + r["other_income"])) <= 2))
        tests.append((f"{y}: segment profits − interest − one-offs = profit before tax",
                      abs(seg_all.loc["ebit", y].sum() - r["finance_cost"] - r["exceptional"] - r["pbt"]) <= 2))
        tests.append((f"{y}: net profit ÷ number of shares ≈ reported EPS (within 5%; EPS excludes minority share)",
                      abs(r["pat"] / SHARES_OUTSTANDING_CR / r["eps"] - 1) <= 0.05))
    passed = sum(ok for _, ok in tests)
    if passed == len(tests):
        st.success(f"✅ All {len(tests)} checks passed — every year's statements add up.")
    else:
        st.error(f"{len(tests) - passed} of {len(tests)} checks failed:")
        for name, ok in tests:
            if not ok:
                st.write("❌", name)

    section("Sources & method")
    st.markdown(
        """<div class="card"><p>
        <b>Financial statements:</b> Titan Company Limited Annual Reports for FY2017-18, 2019-20, 2020-21, 2021-22,
        2022-23, 2023-24, 2024-25 and 2025-26 — consolidated balance sheet, statement of profit and loss, cash-flow
        statement and the segment-information note. FY17–FY18 are from the 2017-18 report, FY19 from the previous-year
        column of the 2019-20 report, and FY20 as shown in the 2020-21 report. FY17–FY18 revenue is net of excise duty.<br>
        <b>Share prices:</b> daily NSE prices from Yahoo Finance via the <code>yfinance</code> Python library
        (refreshed every 15 minutes; live quote every minute). A copy is saved in <code>data/</code> so the dashboard
        still opens without internet.<br>
        <b>Shareholding:</b> quarterly shareholding-pattern filings (BSE).<br>
        <b>Store count:</b> Titan's Q4FY26 business update (3,603 stores incl. 127 Damas stores).<br><br>
        <b>Notes:</b> “Revenue” = revenue from operations, which includes bullion (gold-bar) sales. Toggle
        “excluding bullion” in the sidebar to see the core business. Cost of goods sold = materials consumed +
        purchases of stock-in-trade ± change in inventories. This dashboard is for learning purposes and is not
        investment advice.</p></div>""",
        unsafe_allow_html=True,
    )

    sources_extras()   # added: source register, Screener cross-check, Excel file
