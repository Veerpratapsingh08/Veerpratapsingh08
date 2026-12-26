#!/usr/bin/env python3
"""Generate the minimal borderless live telemetry strip (dark + light SVG).

Zero third-party dependencies (Python 3 stdlib only).
Transparent background — sits directly on GitHub's native #0d1117 / #ffffff
canvas with no outer card box, no gradients, and no fake dashboard labels.
Uses GitHub's native contribution green (#3fb950 dark / #1a7f37 light) as
the sole live accent.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "Veerpratapsingh08")
ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "assets"

SANS = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'SF Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace"

THEMES: dict[str, dict[str, str]] = {
    "dark": {
        "ink": "#e6edf3",
        "muted": "#8b949e",
        "faint": "#484f58",
        "rule": "#30363d",
        "bar": "#30363d",
        "bar_mid": "#56616e",
        "accent": "#3fb950",
        "wash": "#3fb950",
        "bg_dot": "#0d1117",
    },
    "light": {
        "ink": "#1f2328",
        "muted": "#656d76",
        "faint": "#8c959f",
        "rule": "#d0d7de",
        "bar": "#eaeef2",
        "bar_mid": "#b8c2cc",
        "accent": "#1a7f37",
        "wash": "#1a7f37",
        "bg_dot": "#ffffff",
    },
}


def http_get(url: str, accept: str = "application/vnd.github+json") -> str:
    headers = {
        "User-Agent": "Veerpratapsingh08-pulse/1.0",
        "Accept": accept,
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_data() -> dict[str, Any]:
    raw = http_get(
        f"https://github.com/users/{USERNAME}/contributions",
        accept="text/html",
    )
    header = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", raw)
    total = int(header.group(1).replace(",", "")) if header else 0

    counts_by_id: dict[str, int] = {}
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', raw):
        cid, label = m.group(1), m.group(2).strip()
        if label.lower().startswith("no contribution"):
            counts_by_id[cid] = 0
        else:
            num = re.search(r"(\d+)\s+contribution", label)
            counts_by_id[cid] = int(num.group(1)) if num else 0

    days: list[dict[str, Any]] = []
    for tag_m in re.finditer(r"<td\b[^>]*ContributionCalendar-day[^>]*>", raw):
        tag = tag_m.group(0)
        d_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        l_m = re.search(r'data-level="(\d)"', tag)
        id_m = re.search(r'id="([^"]+)"', tag)
        if not d_m or not l_m:
            continue
        cid = id_m.group(1) if id_m else ""
        lvl = int(l_m.group(1))
        cnt = counts_by_id.get(cid, 0)
        if cnt == 0 and lvl > 0:
            cnt = {1: 1, 2: 3, 3: 6, 4: 10}.get(lvl, 1)
        days.append({"date": d_m.group(1), "count": cnt})
    days.sort(key=lambda d: d["date"])

    today_iso = dt.date.today().isoformat()
    past = [d for d in days if d["date"] <= today_iso]
    last14 = [d["count"] for d in past[-14:]]
    while len(last14) < 14:
        last14.insert(0, 0)

    last49 = [d["count"] for d in past[-49:]]
    while len(last49) < 49:
        last49.insert(0, 0)
    weekly = [sum(last49[i : i + 7]) for i in range(0, 49, 7)]

    repos = json.loads(http_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100"))
    if not isinstance(repos, list):
        repos = []
    own = [r for r in repos if not r.get("fork") and not r.get("archived") and r.get("name") != USERNAME]
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))

    return {
        "total": total or sum(d["count"] for d in past),
        "last14": last14,
        "weekly": weekly,
        "repos": len(own),
        "stars": stars,
        "updated": today_iso,
    }


def render_pulse(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 960, 136

    # Center: 14-day waveform (x=176..556, width=380)
    last14 = data["last14"]
    max14 = max(last14) or 1
    sx0, sx_w = 178.0, 378.0
    sy_base, sy_h = 104.0, 56.0
    step = sx_w / 13.0
    pts = [(sx0 + i * step, sy_base - (v / max14) * sy_h) for i, v in enumerate(last14)]
    line_d = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y) in enumerate(pts))
    area_d = f"{line_d} L {pts[-1][0]:.1f} {sy_base:.1f} L {pts[0][0]:.1f} {sy_base:.1f} Z"
    peak_i = max(range(len(last14)), key=lambda i: last14[i])
    pk_x, pk_y = pts[peak_i]
    end_x, end_y = pts[-1]

    # Right: 7-week bars (x=598..958)
    weekly = data["weekly"]
    max_w = max(weekly) or 1
    bx0, bw, bgap, by_base, b_max = 600, 36, 17, 104, 54
    bars = []
    for i, val in enumerate(weekly):
        bh = 2 if val == 0 else max(6, int(round((val / max_w) * b_max)))
        bx = bx0 + i * (bw + bgap)
        is_now = i == len(weekly) - 1
        is_peak = val == max_w and val > 0
        fill = t["accent"] if (is_now or is_peak) else (t["bar_mid"] if val > 0 else t["bar"])
        op = "0.95" if (is_now or is_peak) else ("0.55" if val > 0 else "0.75")
        bars.append(
            f'  <rect x="{bx}" y="{by_base - bh}" width="{bw}" height="{bh}" rx="2" fill="{fill}" fill-opacity="{op}">'
            f"<title>week -{6 - i}: {val} contributions</title></rect>"
        )

    star_lbl = "star" if data["stars"] == 1 else "stars"
    summary = f"{data['total']:,} contributions · {data['repos']} repos · {data['stars']} {star_lbl}"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{html.escape(summary, quote=True)}">
  <title>{html.escape(summary)}</title>
  <defs>
    <linearGradient id="wash-{theme_name}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['wash']}" stop-opacity="0.18" />
      <stop offset="100%" stop-color="{t['wash']}" stop-opacity="0" />
    </linearGradient>
  </defs>
  <style>
    .cw {{ transform-origin: 0px 0px; animation: spin 20s linear infinite; }}
    .ccw {{ transform-origin: 0px 0px; animation: spin 28s linear infinite reverse; }}
    .pulse {{ animation: beat 2.4s ease-in-out infinite; }}
    .ring {{ transform-box: fill-box; transform-origin: center; animation: ring 2.4s ease-out infinite; }}
    @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
    @keyframes beat {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.45; }} }}
    @keyframes ring {{ 0% {{ transform: scale(0.8); opacity: 0.75; }} 100% {{ transform: scale(2.8); opacity: 0; }} }}
    @media (prefers-reduced-motion: reduce) {{
      .cw, .ccw, .pulse, .ring {{ animation: none !important; }}
    }}
  </style>

  <!-- Subtle top & bottom framing hairlines (no box card, transparent background) -->
  <line x1="0" y1="1" x2="{w}" y2="1" stroke="{t['rule']}" stroke-width="1" />
  <line x1="0" y1="{h - 1}" x2="{w}" y2="{h - 1}" stroke="{t['rule']}" stroke-width="1" />
  <line x1="146" y1="20" x2="146" y2="{h - 20}" stroke="{t['rule']}" stroke-width="1" />
  <line x1="578" y1="20" x2="578" y2="{h - 20}" stroke="{t['rule']}" stroke-width="1" />

  <!-- Left: rotating wireframe homage to original hud.svg -->
  <g transform="translate(72, 68)">
    <line x1="-50" y1="0" x2="50" y2="0" stroke="{t['rule']}" stroke-width="0.8" />
    <line x1="0" y1="-48" x2="0" y2="48" stroke="{t['rule']}" stroke-width="0.8" />
    <circle cx="0" cy="0" r="42" fill="none" stroke="{t['faint']}" stroke-width="0.9" stroke-dasharray="3 4" class="cw" />
    <circle cx="0" cy="0" r="28" fill="none" stroke="{t['muted']}" stroke-width="0.9" opacity="0.55" class="ccw" />
    <polygon points="0,-34 30,17 -30,17" fill="none" stroke="{t['ink']}" stroke-width="1.15" opacity="0.85" class="cw" />
    <polygon points="0,34 -30,-17 30,-17" fill="none" stroke="{t['muted']}" stroke-width="0.9" opacity="0.5" class="ccw" />
    <circle cx="0" cy="0" r="3" fill="{t['accent']}" class="pulse" />
    <circle cx="0" cy="0" r="3" fill="none" stroke="{t['accent']}" stroke-width="1" class="ring" />
  </g>

  <!-- Center: real 14-day commit waveform -->
  <text x="178" y="28" fill="{t['muted']}" font-family="{MONO}" font-size="11">last 14 days</text>
  <text x="556" y="28" text-anchor="end" fill="{t['muted']}" font-family="{MONO}" font-size="11">peak {max14}</text>
  <line x1="178" y1="{sy_base:.1f}" x2="556" y2="{sy_base:.1f}" stroke="{t['rule']}" stroke-width="1" />
  <path d="{area_d}" fill="url(#wash-{theme_name})" />
  <path d="{line_d}" fill="none" stroke="{t['ink']}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" />
  <circle cx="{pk_x:.1f}" cy="{pk_y:.1f}" r="3.2" fill="{t['accent']}" />
  <circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="3.2" fill="{t['bg_dot']}" stroke="{t['accent']}" stroke-width="1.6" class="pulse" />
  <text x="178" y="122" fill="{t['faint']}" font-family="{MONO}" font-size="9.5">-13d</text>
  <text x="556" y="122" text-anchor="end" fill="{t['faint']}" font-family="{MONO}" font-size="9.5">today</text>

  <!-- Right: real 7-week frequency ticks + plain live summary -->
  <text x="600" y="28" fill="{t['ink']}" font-family="{SANS}" font-size="12" font-weight="500">{html.escape(summary)}</text>
  <line x1="600" y1="{by_base}" x2="954" y2="{by_base}" stroke="{t['rule']}" stroke-width="1" />
{chr(10).join(bars)}
  <text x="600" y="122" fill="{t['faint']}" font-family="{MONO}" font-size="9.5">w-6</text>
  <text x="954" y="122" text-anchor="end" fill="{t['faint']}" font-family="{MONO}" font-size="9.5">{data['updated']}</text>
</svg>
"""


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    data = fetch_data()
    for theme in ("dark", "light"):
        (ASSETS / f"pulse-{theme}.svg").write_text(render_pulse(data, theme), encoding="utf-8")
    print(
        f"Updated pulse SVGs: {data['total']} contribs, {data['repos']} repos, "
        f"{data['stars']} stars, 14d peak {max(data['last14'])}, 7w max {max(data['weekly'])}"
    )


if __name__ == "__main__":
    main()

