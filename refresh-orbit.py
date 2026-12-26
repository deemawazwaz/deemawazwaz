#!/usr/bin/env python3
"""Render the public GitHub contribution calendar as one orbital SVG."""
import argparse
import calendar
import collections
import datetime as dt
import html
import json
import math
import os
from pathlib import Path
import re
import urllib.request
from html.parser import HTMLParser

ROOT = Path(__file__).resolve().parent
USER = "deemawazwaz"

class ContributionHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.tips = {}
        self.tip = None
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "ContributionCalendar-day" in a.get("class", "").split() and a.get("id") and a.get("data-date"):
            self.days[a["id"]] = a["data-date"]
        if tag == "tool-tip" and a.get("for"):
            self.tip = a["for"]
            self.tips[self.tip] = ""
    def handle_data(self, text):
        if self.tip:
            self.tips[self.tip] += text
    def handle_endtag(self, tag):
        if tag == "tool-tip":
            self.tip = None
    def entries(self):
        out = {}
        for key, date in self.days.items():
            tip = self.tips.get(key, "").strip()
            if re.match(r"^No contributions?", tip, re.I):
                out[date] = 0
            else:
                m = re.match(r"^([\d,]+)\s+contributions?", tip, re.I)
                if m:
                    out[date] = int(m.group(1).replace(",", ""))
        return out

def retrieve():
    req = urllib.request.Request(
        f"https://github.com/users/{USER}/contributions",
        headers={"User-Agent": "DeemaProfileCalendar/1.0", "Accept": "text/html", "Accept-Language": "en-US"})
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read(3_000_000).decode("utf-8", errors="strict")
    parser = ContributionHTML()
    parser.feed(raw)
    return parser.entries()

def validated(values):
    dates = sorted((dt.date.fromisoformat(d), int(n)) for d, n in values.items())
    if len(dates) < 365 or any(n < 0 for _, n in dates):
        raise ValueError("GitHub returned an incomplete contribution calendar; preserving previous render.")
    dates = dates[-365:]
    if any((b[0] - a[0]).days != 1 for a, b in zip(dates, dates[1:])):
        raise ValueError("Calendar has missing dates.")
    return dates

def render(data):
    dates = validated(data)
    first, last = dates[0][0], dates[-1][0]
    total = sum(n for _, n in dates)
    active = sum(n > 0 for _, n in dates)
    months = collections.OrderedDict()
    for d, n in dates:
        key = (d.year, d.month)
        months[key] = months.get(key, 0) + n
    maximum = max(5, math.ceil(max(months.values()) / 5) * 5)
    template = (ROOT / "activity-orbit.svg").read_text()
    template = template.replace('viewBox="0 0 1000 176"', 'viewBox="0 0 1000 430"').replace('width="1000" height="176"', 'width="1000" height="430"').replace('height="174.8"', 'height="428.8"')
    template = template.replace('aria-label="A year in orbit. Every contribution, part of the constellation."', f'aria-label="A year in orbit. {total} public GitHub contributions in the last 365 days."')
    template = template.replace('</defs>', '<linearGradient id="bar" x1="0" y1="1" x2="0" y2="0"><stop stop-color="#535487"/><stop offset="1" stop-color="#bfa8ff"/></linearGradient></defs>')
    template = template.replace('</style>', '.starpoint{animation:twinkle 3.6s ease-in-out infinite}@media(prefers-reduced-motion:reduce){.starpoint{animation:none}}</style>')
    chart = ['<path d="M31 175H969" stroke="#7768a0" opacity=".35"/>',
        '<text x="32" y="206" font-family="monospace" font-size="12" letter-spacing="2" fill="#bdb3ec">365 DAYS / PUBLIC ACTIVITY</text>',
        f'<text x="29" y="274" font-family="Georgia,serif" font-weight="bold" font-size="65" fill="#f8f4ff">{total}</text>',
        '<text x="32" y="296" font-family="Arial,sans-serif" font-size="15" fill="#d3c9f0">contributions</text>',
        f'<text x="32" y="331" font-family="Arial,sans-serif" font-weight="bold" font-size="22" fill="#98e9e0">{active}</text>',
        '<text x="32" y="350" font-family="Arial,sans-serif" font-size="13" fill="#d3c9f0">active days</text>',
        '<path d="M220 196V369" stroke="#7768a0" opacity=".3"/>',
        '<text x="255" y="206" font-family="monospace" font-size="12" letter-spacing="2" fill="#bdb3ec">MONTHLY CONSTELLATION</text>']
    left, right, baseline, top = 260, 965, 350, 233
    stride = (right-left)/len(months)
    for tick in [0, maximum/2, maximum]:
        y = baseline - (tick/maximum)*(baseline-top)
        chart.append(f'<path d="M255 {y:.2f}H965" stroke="#8072ad" stroke-dasharray="3 7" opacity=".24"/>')
    for i, ((year, month), count) in enumerate(months.items()):
        x = left + stride*(i+.5)
        bar_h = (count/maximum)*(baseline-top)
        y = baseline - bar_h
        name = calendar.month_abbr[month]
        if i == 0 or i == len(months)-1:
            name += f" ’{str(year)[-2:]}"
        chart.append(f'<g><title>{html.escape(calendar.month_name[month])} {year}: {count} contributions within the displayed window</title>')
        if count:
            chart.append(f'<rect x="{x-13:.2f}" y="{y:.2f}" width="26" height="{bar_h:.2f}" rx="7" fill="url(#bar)" opacity=".91"/>')
            chart.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="4.3" fill="#a2f7ee" class="starpoint" style="animation-delay:{(i%5)*.5:.1f}s"/>')
            chart.append(f'<text x="{x:.2f}" y="{y-9:.2f}" font-family="Arial,sans-serif" font-size="12" text-anchor="middle" fill="#e6defd">{count}</text>')
        else:
            chart.append(f'<circle cx="{x:.2f}" cy="{baseline-2}" r="2" fill="#8578af" opacity=".75"/>')
        chart.append(f'<text x="{x:.2f}" y="370" font-family="monospace" font-size="10.4" text-anchor="middle" fill="#d8ccef">{name}</text></g>')
    chart += ['<path d="M31 389H969" stroke="#7768a0" opacity=".3"/>',
        f'<text x="32" y="410" font-family="monospace" font-size="11" fill="#aca4d1">{first:%d %b %Y} — {last:%d %b %Y} · GitHub public calendar</text>',
        '<text x="968" y="410" font-family="monospace" font-size="11" text-anchor="end" fill="#a3e9e2">EXPLORE THE FULL SKY ↗</text>']
    marker = '<rect x=".6" y=".6"'
    if marker not in template:
        raise ValueError("Artwork template changed unexpectedly.")
    rendered = template.replace(marker, "".join(chart) + marker)
    return rendered

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", help="Optional verified calendar JSON fixture")
    ap.add_argument("--output", default=str(ROOT/"activity-year.svg"))
    args = ap.parse_args()
    data = json.loads(Path(args.data).read_text()) if args.data else retrieve()
    Path(args.output).write_text(render(data), encoding="utf-8")
