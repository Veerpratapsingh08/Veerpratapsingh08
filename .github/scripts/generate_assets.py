#!/usr/bin/env python3
"""Generate monochrome glass SVG monograph assets for Veerpratapsingh08.

Zero third-party dependencies (Python 3 stdlib only).
Fetches live public GitHub telemetry, falls back gracefully to cached
assets/telemetry.json if offline or rate-limited, and emits paired
dark (obsidian/chrome) and light (bone-paper/graphite) SVG assets.
"""

from __future__ import annotations

import calendar
import datetime as dt
import html
import json
import math
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

USERNAME = os.environ.get("GITHUB_USERNAME", "Veerpratapsingh08")
ROOT = Path(__file__).resolve().parents[2]
ASSETS_DIR = ROOT / "assets"
CACHE_PATH = ASSETS_DIR / "telemetry.json"

SANS = "ui-sans-serif, -apple-system, BlinkMacSystemFont, 'SF Pro Display', 'Segoe UI', Inter, Helvetica, Arial, sans-serif"
MONO = "'SF Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'JetBrains Mono', monospace"

THEMES: dict[str, dict[str, Any]] = {
    "dark": {
        "canvas": "#09090b",
        "slab_top": "#16161a",
        "slab_bot": "#0c0c0f",
        "slab_inner": "#121216",
        "surface": "#18181b",
        "surface_hi": "#222227",
        "border": "rgba(255,255,255,0.10)",
        "border_strong": "rgba(255,255,255,0.18)",
        "rim_top": "rgba(255,255,255,0.34)",
        "rim_mid": "rgba(255,255,255,0.06)",
        "rim_bot": "rgba(255,255,255,0.02)",
        "grid_dot": "#27272a",
        "hairline": "rgba(255,255,255,0.08)",
        "hairline_strong": "rgba(255,255,255,0.20)",
        "glow": "#ffffff",
        "glow_op": 0.085,
        "glow_op_soft": 0.045,
        "ink": "#fafafa",
        "ink_2": "#a1a1aa",
        "ink_3": "#71717a",
        "ink_4": "#3f3f46",
        "chrome_1": "#ffffff",
        "chrome_2": "#d4d4d8",
        "chrome_3": "#71717a",
        "pill_primary_bg_1": "#ffffff",
        "pill_primary_bg_2": "#d4d4d8",
        "pill_primary_ink": "#09090b",
        "pill_bg_1": "#1c1c20",
        "pill_bg_2": "#111114",
        "pill_ink": "#e4e4e7",
        "tag_bg": "#0c0c0d",
        "tag_border": "rgba(255,255,255,0.22)",
        "dot_levels": ["#18181b", "#3f3f46", "#71717a", "#d4d4d8", "#ffffff"],
        "dot_l0_stroke": "#27272a",
        # Isometric column faces: (top, left, right)
        "iso_levels": [
            ("#17171b", "#101014", "#0c0c0f"),
            ("#32323a", "#232329", "#18181d"),
            ("#63636e", "#46464f", "#2e2e36"),
            ("#b4b4be", "#83838d", "#575760"),
            ("#fafafa", "#c8c8d0", "#8e8e98"),
        ],
        "iso_base_stroke": "#27272a",
        "floor_glow": "rgba(255,255,255,0.09)",
        "shadow_color": "#000000",
        "shadow_op": 0.55,
    },
    "light": {
        "canvas": "#ffffff",
        "slab_top": "#ffffff",
        "slab_bot": "#f4f4f5",
        "slab_inner": "#f7f7f8",
        "surface": "#f4f4f5",
        "surface_hi": "#e4e4e7",
        "border": "rgba(9,9,11,0.10)",
        "border_strong": "rgba(9,9,11,0.18)",
        "rim_top": "rgba(255,255,255,0.95)",
        "rim_mid": "rgba(9,9,11,0.08)",
        "rim_bot": "rgba(9,9,11,0.14)",
        "grid_dot": "#e4e4e7",
        "hairline": "rgba(9,9,11,0.08)",
        "hairline_strong": "rgba(9,9,11,0.20)",
        "glow": "#09090b",
        "glow_op": 0.04,
        "glow_op_soft": 0.025,
        "ink": "#09090b",
        "ink_2": "#52525b",
        "ink_3": "#71717a",
        "ink_4": "#d4d4d8",
        "chrome_1": "#09090b",
        "chrome_2": "#27272a",
        "chrome_3": "#52525b",
        "pill_primary_bg_1": "#18181b",
        "pill_primary_bg_2": "#09090b",
        "pill_primary_ink": "#fafafa",
        "pill_bg_1": "#ffffff",
        "pill_bg_2": "#f4f4f5",
        "pill_ink": "#18181b",
        "tag_bg": "#ffffff",
        "tag_border": "rgba(9,9,11,0.22)",
        "dot_levels": ["#f4f4f5", "#d4d4d8", "#a1a1aa", "#52525b", "#09090b"],
        "dot_l0_stroke": "#e4e4e7",
        "iso_levels": [
            ("#ececef", "#dfdfe4", "#d2d2d8"),
            ("#d4d4da", "#bebec6", "#a8a8b2"),
            ("#9e9ea8", "#84848e", "#6d6d78"),
            ("#52525b", "#3f3f46", "#2c2c32"),
            ("#18181b", "#27272a", "#09090b"),
        ],
        "iso_base_stroke": "#d4d4d8",
        "floor_glow": "rgba(9,9,11,0.06)",
        "shadow_color": "#09090b",
        "shadow_op": 0.08,
    },
}


def esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


def http_get(url: str, headers: dict[str, str] | None = None, timeout: int = 15) -> str:
    req_headers = {
        "User-Agent": "Veerpratapsingh08-profile-generator/1.0",
        "Accept": "application/vnd.github+json, text/html;q=0.9",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        req_headers["Authorization"] = f"Bearer {token}"
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_contributions_html(username: str) -> dict[str, Any]:
    """Parse GitHub's public contributions fragment (includes anonymized private counts)."""
    raw = http_get(
        f"https://github.com/users/{username}/contributions",
        headers={"Accept": "text/html", "X-Requested-With": "XMLHttpRequest"},
    )
    header_match = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", raw)
    header_total = int(header_match.group(1).replace(",", "")) if header_match else 0

    # Map tooltip ID -> exact count
    counts_by_id: dict[str, int] = {}
    for m in re.finditer(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]+)</tool-tip>', raw
    ):
        cell_id, label = m.group(1), m.group(2).strip()
        if label.lower().startswith("no contribution"):
            counts_by_id[cell_id] = 0
        else:
            num = re.search(r"(\d+)\s+contribution", label)
            counts_by_id[cell_id] = int(num.group(1)) if num else 0

    # Parse every day cell
    days: list[dict[str, Any]] = []
    for tag_match in re.finditer(r"<td\b[^>]*ContributionCalendar-day[^>]*>", raw):
        tag = tag_match.group(0)
        d_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        l_m = re.search(r'data-level="(\d)"', tag)
        id_m = re.search(r'id="([^"]+)"', tag)
        if not d_m or not l_m:
            continue
        date_str = d_m.group(1)
        level = int(l_m.group(1))
        cell_id = id_m.group(1) if id_m else ""
        count = counts_by_id.get(cell_id, 0)
        if count == 0 and level > 0:
            # Fallback estimate only if GitHub ever changes tooltip markup
            count = {1: 1, 2: 3, 3: 6, 4: 10}.get(level, 1)
        days.append({"date": date_str, "count": count, "level": level})

    days.sort(key=lambda d: d["date"])
    if not days:
        raise ValueError("No contribution cells parsed from GitHub HTML")

    sum_counts = sum(d["count"] for d in days)
    total = header_total or sum_counts
    return {"total": total, "days": days}


def fetch_github_profile(username: str) -> dict[str, Any]:
    user = json.loads(http_get(f"https://api.github.com/users/{username}"))
    repos = json.loads(
        http_get(f"https://api.github.com/users/{username}/repos?per_page=100&sort=pushed")
    )
    if not isinstance(repos, list):
        repos = []
    own_repos = [
        r for r in repos if not r.get("fork") and not r.get("archived") and r.get("name") != username
    ]
    all_own = [r for r in repos if not r.get("fork")]

    stars = sum(int(r.get("stargazers_count", 0)) for r in all_own)
    forks = sum(int(r.get("forks_count", 0)) for r in all_own)

    # Primary language distribution by repository count (matches portfolio EngineeringSection.tsx
    # so large .ipynb JSON outputs do not drown out TypeScript/Python engineering work).
    lang_counts: dict[str, int] = {}
    for r in own_repos:
        lang = r.get("language")
        if lang:
            lang_counts[lang] = lang_counts.get(lang, 0) + 1
    total_lang_repos = sum(lang_counts.values()) or 1
    languages = [
        {"name": name, "repos": cnt, "percent": round(cnt * 100 / total_lang_repos)}
        for name, cnt in sorted(lang_counts.items(), key=lambda x: (-x[1], x[0]))[:5]
    ]

    repo_map = {
        r["name"].lower(): {
            "name": r["name"],
            "stars": int(r.get("stargazers_count", 0)),
            "forks": int(r.get("forks_count", 0)),
            "language": r.get("language") or "Code",
            "pushed_at": (r.get("pushed_at") or "")[:10],
            "url": r.get("html_url") or f"https://github.com/{username}/{r['name']}",
            "homepage": r.get("homepage") or "",
        }
        for r in all_own
    }

    # Public signal log: prefer recent public events, fall back to latest pushed public repos.
    events_log: list[dict[str, str]] = []
    try:
        events = json.loads(http_get(f"https://api.github.com/users/{username}/events/public?per_page=20"))
        if isinstance(events, list):
            seen: set[tuple[str, str]] = set()
            for ev in events:
                etype = ev.get("type", "")
                repo_name = (ev.get("repo") or {}).get("name", "")
                short_repo = repo_name.split("/")[-1] if "/" in repo_name else repo_name
                when = (ev.get("created_at") or "")[:10]
                if not short_repo:
                    continue
                if etype == "PushEvent":
                    n = (ev.get("payload") or {}).get("size") or len((ev.get("payload") or {}).get("commits") or [])
                    kind = "PUSH"
                    detail = f"{short_repo}" + (f" · {n}c" if n else "")
                elif etype == "ReleaseEvent":
                    tag = ((ev.get("payload") or {}).get("release") or {}).get("tag_name") or ""
                    kind = "REL "
                    detail = f"{short_repo} {tag}".strip()
                elif etype == "PullRequestEvent":
                    action = (ev.get("payload") or {}).get("action") or "updated"
                    kind = "PR  "
                    detail = f"{short_repo} · {action}"
                elif etype == "CreateEvent":
                    ref_type = (ev.get("payload") or {}).get("ref_type") or "repo"
                    kind = "INIT"
                    detail = f"{short_repo} ({ref_type})"
                else:
                    continue
                key = (kind, short_repo)
                if key in seen:
                    continue
                seen.add(key)
                events_log.append({"kind": kind, "label": detail, "date": when})
                if len(events_log) >= 4:
                    break
    except Exception:
        pass

    lang_short = {
        "TypeScript": "TS",
        "JavaScript": "JS",
        "Python": "PY",
        "Jupyter Notebook": "IPYNB",
        "HTML": "HTML",
        "CSS": "CSS",
        "C++": "C++",
        "Shell": "SH",
    }
    if len(events_log) < 4:
        existing_labels = {e["label"].split(" · ")[0].split(" ")[0] for e in events_log}
        sorted_recent = sorted(
            [r for r in own_repos if r["name"] not in existing_labels],
            key=lambda r: r.get("pushed_at") or "",
            reverse=True,
        )
        for r in sorted_recent:
            raw_lang = r.get("language") or "Repo"
            short = lang_short.get(raw_lang, raw_lang[:5].upper())
            events_log.append(
                {
                    "kind": "SYNC",
                    "label": f"{r['name']} [{short}]",
                    "date": (r.get("pushed_at") or "")[:10],
                }
            )
            if len(events_log) >= 4:
                break

    return {
        "followers": int(user.get("followers", 0)),
        "public_repos": len(own_repos),
        "total_public_repos": int(user.get("public_repos", len(all_own))),
        "stars": stars,
        "forks": forks,
        "languages": languages,
        "repo_map": repo_map,
        "recent_activity": events_log[:4],
    }


def compute_contribution_metrics(days: list[dict[str, Any]], header_total: int) -> dict[str, Any]:
    today_iso = dt.date.today().isoformat()
    active_days = sum(1 for d in days if d["count"] > 0)
    peak_day = max(days, key=lambda d: d["count"]) if days else {"date": today_iso, "count": 0}

    # Longest streak
    longest = 0
    run = 0
    for d in days:
        if d["count"] > 0:
            run += 1
            longest = max(longest, run)
        else:
            run = 0

    # Current streak (ignore trailing empty today so streak stays accurate before first commit of the day)
    past = [d for d in days if d["date"] <= today_iso]
    current = 0
    idx = len(past) - 1
    if idx >= 0 and past[idx]["count"] == 0:
        idx -= 1
    while idx >= 0 and past[idx]["count"] > 0:
        current += 1
        idx -= 1

    # Monthly rollup (last 12 distinct YYYY-MM keys)
    monthly_totals: dict[str, int] = {}
    for d in past:
        ym = d["date"][:7]
        monthly_totals[ym] = monthly_totals.get(ym, 0) + d["count"]
    months_sorted = sorted(monthly_totals.items())[-12:]
    monthly = [
        {"ym": ym, "label": calendar.month_abbr[int(ym[5:7])].upper(), "count": cnt}
        for ym, cnt in months_sorted
    ]
    best_month = max(monthly, key=lambda m: m["count"]) if monthly else {"label": "—", "count": 0}

    # Day-of-week cadence (Mon..Sun)
    dow_counts = [0] * 7
    for d in past:
        date_obj = dt.date.fromisoformat(d["date"])
        dow_counts[date_obj.weekday()] += d["count"]
    dow_labels = ["M", "T", "W", "T", "F", "S", "S"]
    dow = [{"label": dow_labels[i], "count": dow_counts[i]} for i in range(7)]

    # Exactly 52 weeks x 7 days ending on the latest week (Sunday-first grid)
    last_date = dt.date.fromisoformat(days[-1]["date"])
    # Align into weeks starting Sunday (matching GitHub's grid)
    by_date = {d["date"]: d for d in days}
    # Start on Sunday 51 weeks before the Sunday of last_date's week
    days_since_sun = (last_date.weekday() + 1) % 7
    last_sun = last_date - dt.timedelta(days=days_since_sun)
    start_sun = last_sun - dt.timedelta(weeks=51)
    grid: list[list[dict[str, Any]]] = []
    for w in range(52):
        col = []
        for r in range(7):
            cur = start_sun + dt.timedelta(days=w * 7 + r)
            iso = cur.isoformat()
            col.append(by_date.get(iso, {"date": iso, "count": 0, "level": 0}))
        grid.append(col)

    return {
        "total": header_total or sum(d["count"] for d in days),
        "active_days": active_days,
        "current_streak": current,
        "longest_streak": longest,
        "peak_count": peak_day["count"],
        "peak_date": peak_day["date"],
        "best_month": best_month,
        "monthly": monthly,
        "dow": dow,
        "grid": grid,
        "range_start": start_sun.isoformat(),
        "range_end": (start_sun + dt.timedelta(days=52 * 7 - 1)).isoformat(),
    }


def load_telemetry() -> dict[str, Any]:
    cached: dict[str, Any] = {}
    if CACHE_PATH.exists():
        try:
            cached = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cached = {}

    contrib_ok = False
    profile_ok = False
    contrib: dict[str, Any] = {}
    profile: dict[str, Any] = {}

    if os.environ.get("USE_CACHE_ONLY") != "1":
        try:
            contrib = fetch_contributions_html(USERNAME)
            contrib_ok = True
        except Exception as exc:
            print(f"[warn] contributions fetch failed: {exc}", file=sys.stderr)
        try:
            profile = fetch_github_profile(USERNAME)
            profile_ok = True
        except Exception as exc:
            print(f"[warn] profile API fetch failed: {exc}", file=sys.stderr)

    if not contrib_ok:
        if "contributions" in cached:
            contrib = cached["contributions"]
        else:
            today = dt.date.today()
            contrib = {
                "total": 0,
                "days": [
                    {"date": (today - dt.timedelta(days=i)).isoformat(), "count": 0, "level": 0}
                    for i in range(364, -1, -1)
                ],
            }
    if not profile_ok:
        profile = cached.get(
            "profile",
            {
                "followers": 0,
                "public_repos": 0,
                "total_public_repos": 0,
                "stars": 0,
                "forks": 0,
                "languages": [],
                "repo_map": {},
                "recent_activity": [],
            },
        )

    metrics = compute_contribution_metrics(contrib["days"], contrib["total"])
    today_date = dt.date.today()
    data = {
        "username": USERNAME,
        "synced_date": today_date.strftime("%d %b %Y").upper(),
        "year": today_date.year,
        "contributions": contrib,
        "profile": profile,
        "metrics": metrics,
    }
    if contrib_ok or profile_ok:
        ASSETS_DIR.mkdir(parents=True, exist_ok=True)
        # Store compact cache without redundant grid copy
        CACHE_PATH.write_text(
            json.dumps(
                {
                    "username": USERNAME,
                    "synced_date": data["synced_date"],
                    "contributions": contrib,
                    "profile": profile,
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return data


def svg_shell(width: int, height: int, title: str, defs: str, style: str, body: str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">\n'
        f"  <title>{esc(title)}</title>\n"
        f"  <defs>\n{defs}\n  </defs>\n"
        f"  <style>\n{style}\n  </style>\n"
        f"{body}\n"
        f"</svg>\n"
    )


def common_defs(t: dict[str, Any], prefix: str) -> str:
    return f"""    <linearGradient id="{prefix}-slab" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['slab_top']}" />
      <stop offset="100%" stop-color="{t['slab_bot']}" />
    </linearGradient>
    <linearGradient id="{prefix}-rim" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['rim_top']}" />
      <stop offset="38%" stop-color="{t['rim_mid']}" />
      <stop offset="100%" stop-color="{t['rim_bot']}" />
    </linearGradient>
    <linearGradient id="{prefix}-chrome" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['chrome_1']}" />
      <stop offset="52%" stop-color="{t['chrome_2']}" />
      <stop offset="100%" stop-color="{t['chrome_3']}" />
    </linearGradient>
    <radialGradient id="{prefix}-glow-tr" cx="76%" cy="22%" r="58%">
      <stop offset="0%" stop-color="{t['glow']}" stop-opacity="{t['glow_op']}" />
      <stop offset="100%" stop-color="{t['glow']}" stop-opacity="0" />
    </radialGradient>
    <radialGradient id="{prefix}-glow-bl" cx="14%" cy="92%" r="50%">
      <stop offset="0%" stop-color="{t['glow']}" stop-opacity="{t['glow_op_soft']}" />
      <stop offset="100%" stop-color="{t['glow']}" stop-opacity="0" />
    </radialGradient>
    <pattern id="{prefix}-dots" width="24" height="24" patternUnits="userSpaceOnUse">
      <circle cx="1.2" cy="1.2" r="0.9" fill="{t['grid_dot']}" />
    </pattern>"""


def vps_monogram(x: float, y: float, scale: float, stroke: str) -> str:
    """Minimal geometric vector reconstruction of Veer's VPS monogram."""
    return f"""  <g transform="translate({x},{y}) scale({scale})" fill="none" stroke="{stroke}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
    <path d="M 1 2 L 10.5 26 L 20 2" />
    <path d="M 20 2 L 20 26" />
    <path d="M 20 2 L 30 2 C 36 2 38 14 30 14 L 20 14" />
    <path d="M 52 5.5 C 48.5 1 40 1.5 39.5 7.5 C 39 13 53 13 52.5 20.5 C 52 26.5 42.5 27.5 38.5 22.5" />
  </g>"""


def pentagon_tag(x: float, y: float, label: str, t: dict[str, Any], dot: bool = True) -> str:
    """Recreates the signature .tag-pent sharp-cornered pentagon tag from spatial.css."""
    char_w = 6.9
    w = max(120, int(len(label) * char_w + (48 if dot else 34)))
    h = 28
    tip = 10
    pts_outer = f"0,0 {w - tip},0 {w},{h / 2} {w - tip},{h} 0,{h}"
    pts_inner = f"1,1 {w - tip - 0.5},1 {w - 1.3},{h / 2} {w - tip - 0.5},{h - 1} 1,{h - 1}"
    dot_svg = ""
    text_x = 12
    if dot:
        dot_svg = f"""    <circle cx="16" cy="{h / 2}" r="3.2" fill="{t['ink']}" class="status-core" />
    <circle cx="16" cy="{h / 2}" r="3.2" fill="none" stroke="{t['ink']}" stroke-width="1" class="status-ring" />"""
        text_x = 28
    return f"""  <g transform="translate({x},{y})">
    <polygon points="{pts_outer}" fill="{t['tag_border']}" />
    <polygon points="{pts_inner}" fill="{t['tag_bg']}" />
{dot_svg}
    <text x="{text_x}" y="18" fill="{t['ink_2']}" font-family="{MONO}" font-size="10.5" font-weight="500" letter-spacing="0.06em">{esc(label)}</text>
  </g>"""


def registration_marks(x: float, y: float, w: float, h: float, color: str, arm: int = 8) -> str:
    pts = [
        (x, y, 1, 1),
        (x + w, y, -1, 1),
        (x, y + h, 1, -1),
        (x + w, y + h, -1, -1),
    ]
    lines = []
    for px, py, dx, dy in pts:
        lines.append(
            f'    <path d="M {px} {py + dy * arm} L {px} {py} L {px + dx * arm} {py}" '
            f'fill="none" stroke="{color}" stroke-width="1" opacity="0.55" />'
        )
    return "\n".join(lines)


def render_hero(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 1200, 410
    p = f"hero-{theme_name}"
    m = data["metrics"]
    prof = data["profile"]

    # Rotating titles matching portfolio src/data/hero.ts
    # First item uses a dedicated keyframe starting visible at frame 0% so static
    # previewers/thumbnails always render a populated subtitle immediately.
    roles = [
        "Systems Engineer",
        "ML Architect",
        "Combat Roboticist",
        "Full-Stack Builder",
        "UI / UX Designer",
    ]
    role_texts = "\n".join(
        f'      <text x="0" y="28" class="role {"r-first" if i == 0 else f"r{i}"}" fill="{t["ink_2"]}" font-family="{SANS}" '
        f'font-size="25" font-weight="400" letter-spacing="-0.02em">{esc(role)}</text>'
        for i, role in enumerate(roles)
    )

    # Floating isometric glass plates inspired by porfolio/public/og-image.png
    right_art = f"""  <g transform="translate(868, 200)" opacity="0.95">
    <!-- Ambient halo -->
    <circle cx="0" cy="0" r="155" fill="none" stroke="{t['hairline']}" stroke-width="1" stroke-dasharray="3 6" class="orbit-slow" />
    <circle cx="0" cy="0" r="118" fill="none" stroke="{t['hairline_strong']}" stroke-width="0.9" opacity="0.55" />
    <ellipse cx="0" cy="0" rx="168" ry="62" fill="none" stroke="{t['hairline_strong']}" stroke-width="0.9" transform="rotate(-18)" opacity="0.5" />
    <ellipse cx="0" cy="0" rx="135" ry="44" fill="none" stroke="{t['hairline']}" stroke-width="1" transform="rotate(24)" opacity="0.6" />

    <!-- Back glass hexagon slab -->
    <g class="float-a">
      <polygon points="0,-108 94,-54 94,54 0,108 -94,54 -94,-54" fill="{t['surface']}" fill-opacity="0.38" stroke="url(#{p}-rim)" stroke-width="1.2" />
      <polygon points="0,-78 68,-39 68,39 0,78 -68,39 -68,-39" fill="none" stroke="{t['hairline_strong']}" stroke-width="0.8" />
    </g>

    <!-- Front tilted translucent cube-wireframe -->
    <g class="float-b" transform="translate(18,-10)">
      <polygon points="0,-54 47,-27 47,27 0,54 -47,27 -47,-27" fill="url(#{p}-slab)" fill-opacity="0.72" stroke="url(#{p}-rim)" stroke-width="1.3" />
      <line x1="0" y1="-54" x2="0" y2="54" stroke="{t['hairline']}" stroke-width="0.9" />
      <line x1="-47" y1="-27" x2="47" y2="27" stroke="{t['hairline']}" stroke-width="0.9" />
      <line x1="47" y1="-27" x2="-47" y2="27" stroke="{t['hairline']}" stroke-width="0.9" />
      <circle cx="0" cy="0" r="14" fill="{t['surface_hi']}" fill-opacity="0.9" stroke="url(#{p}-rim)" stroke-width="1.2" />
      <circle cx="0" cy="0" r="3.2" fill="{t['ink']}" />
    </g>

    <!-- Floating brushed-chrome spheres echoing og-image.png -->
    <circle cx="-116" cy="-58" r="21" fill="url(#{p}-orb)" stroke="{t['rim_top']}" stroke-opacity="0.35" stroke-width="0.8" class="float-c" />
    <circle cx="118" cy="52" r="15" fill="url(#{p}-orb)" stroke="{t['rim_top']}" stroke-opacity="0.3" stroke-width="0.8" class="float-a" />
    <circle cx="-86" cy="96" r="8" fill="url(#{p}-orb)" opacity="0.85" class="float-b" />
    <circle cx="96" cy="-94" r="5" fill="{t['ink']}" opacity="0.65" />
    <circle cx="-142" cy="18" r="2.5" fill="{t['ink_2']}" opacity="0.8" />
    <circle cx="148" cy="-16" r="2.5" fill="{t['ink_2']}" opacity="0.8" />

    <!-- Coordinate ticks -->
    <text x="-170" y="-128" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.14em">UTC+05:30  ·  IST</text>
    <text x="172" y="138" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.14em">FRAME // 00—{data['year']}</text>
  </g>"""

    defs = common_defs(t, p) + f"""
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="28" /></clipPath>
    <radialGradient id="{p}-orb" cx="32%" cy="28%" r="68%">
      <stop offset="0%" stop-color="{'#ffffff' if theme_name == 'dark' else '#e4e4e7'}" stop-opacity="{'0.95' if theme_name == 'dark' else '1'}" />
      <stop offset="48%" stop-color="{'#52525b' if theme_name == 'dark' else '#71717a'}" stop-opacity="0.9" />
      <stop offset="100%" stop-color="{'#09090b' if theme_name == 'dark' else '#18181b'}" stop-opacity="0.95" />
    </radialGradient>
    <clipPath id="{p}-role-clip"><rect x="0" y="0" width="520" height="40" /></clipPath>"""

    style = """    .status-core { animation: corePulse 2.4s ease-in-out infinite; }
    .status-ring { transform-box: fill-box; transform-origin: center; animation: ringOut 2.4s cubic-bezier(0.2, 0.6, 0.3, 1) infinite; }
    @keyframes corePulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.55; } }
    @keyframes ringOut { 0% { transform: scale(0.7); opacity: 0.85; } 100% { transform: scale(2.8); opacity: 0; } }

    .orbit-slow { transform-origin: 0px 0px; animation: spin 46s linear infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
    .float-a { animation: floatA 8s ease-in-out infinite; }
    .float-b { animation: floatB 10s ease-in-out infinite; }
    .float-c { animation: floatC 7s ease-in-out infinite; }
    @keyframes floatA { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(-7px); } }
    @keyframes floatB { 0%, 100% { transform: translate(18px, -10px); } 50% { transform: translate(18px, -19px); } }
    @keyframes floatC { 0%, 100% { transform: translateY(0px); } 50% { transform: translateY(8px); } }

    .role { opacity: 0; transform: translateY(22px); animation: roleRoll 15s cubic-bezier(0.22, 1, 0.36, 1) infinite; }
    .r-first { opacity: 1; transform: translateY(0px); animation: roleFirst 15s cubic-bezier(0.22, 1, 0.36, 1) infinite; }
    .r1 { animation-delay: 3s; }
    .r2 { animation-delay: 6s; }
    .r3 { animation-delay: 9s; }
    .r4 { animation-delay: 12s; }
    @keyframes roleFirst {
      0%, 16% { opacity: 1; transform: translateY(0px); }
      20%, 95.9% { opacity: 0; transform: translateY(-22px); }
      96% { opacity: 0; transform: translateY(22px); }
      100% { opacity: 1; transform: translateY(0px); }
    }
    @keyframes roleRoll {
      0% { opacity: 0; transform: translateY(22px); }
      4%, 16% { opacity: 1; transform: translateY(0px); }
      20%, 100% { opacity: 0; transform: translateY(-22px); }
    }
    @media (prefers-reduced-motion: reduce) {
      .status-core, .status-ring, .orbit-slow, .float-a, .float-b, .float-c, .role, .r-first { animation: none !important; }
      .r-first { opacity: 1; transform: translateY(0px); }
    }"""

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect width="{w}" height="{h}" fill="url(#{p}-slab)" rx="28" />
    <rect width="{w}" height="{h}" fill="url(#{p}-glow-tr)" />
    <rect width="{w}" height="{h}" fill="url(#{p}-glow-bl)" />
    <rect width="{w}" height="{h}" fill="url(#{p}-dots)" opacity="0.55" />

    <!-- Subtle editorial gridlines -->
    <line x1="690" y1="0" x2="690" y2="{h}" stroke="{t['hairline']}" stroke-width="1" />
    <line x1="0" y1="322" x2="{w}" y2="322" stroke="{t['hairline']}" stroke-width="1" />

{right_art}

    <!-- Top rail: VPS monogram + pentagon status tag + edition -->
{vps_monogram(56, 40, 1.0, t['ink'])}
    <line x1="126" y1="54" x2="152" y2="54" stroke="{t['hairline_strong']}" stroke-width="1" />
    <text x="166" y="58" fill="{t['ink_3']}" font-family="{MONO}" font-size="10.5" letter-spacing="0.16em">MONOGRAPH // VPS-08</text>
{pentagon_tag(436, 40, "BUILDING REAL SYSTEMS", t, dot=True)}

    <!-- Brushed-chrome display headline -->
    <text x="56" y="168" fill="url(#{p}-chrome)" font-family="{SANS}" font-size="68" font-weight="600" letter-spacing="-0.048em">Veer Pratap Singh</text>

    <!-- Rolling role line matching animated-hero.tsx -->
    <g transform="translate(58, 184)" clip-path="url(#{p}-role-clip)">
{role_texts}
    </g>

    <!-- Editorial subcopy -->
    <text x="58" y="254" fill="{t['ink_2']}" font-family="{SANS}" font-size="15.5" font-weight="400">Software, hardware, and thoughtful design — built with clarity,</text>
    <text x="58" y="278" fill="{t['ink_3']}" font-family="{SANS}" font-size="15.5" font-weight="400">quiet intensity, and calm execution.</text>

    <!-- Bottom KPI whisper rail -->
    <g transform="translate(58, 355)">
      <text x="0" y="0" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">365D CONTRIBS</text>
      <text x="0" y="24" fill="{t['ink']}" font-family="{SANS}" font-size="22" font-weight="500" letter-spacing="-0.03em">{m['total']:,}</text>

      <line x1="138" y1="-10" x2="138" y2="28" stroke="{t['hairline']}" stroke-width="1" />
      <text x="160" y="0" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">PUBLIC REPOS</text>
      <text x="160" y="24" fill="{t['ink']}" font-family="{SANS}" font-size="22" font-weight="500" letter-spacing="-0.03em">{prof['public_repos']}</text>

      <line x1="292" y1="-10" x2="292" y2="28" stroke="{t['hairline']}" stroke-width="1" />
      <text x="314" y="0" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">ROBOTICS TITLES</text>
      <text x="314" y="24" fill="{t['ink']}" font-family="{SANS}" font-size="22" font-weight="500" letter-spacing="-0.03em">4× Champ</text>

      <line x1="472" y1="-10" x2="472" y2="28" stroke="{t['hairline']}" stroke-width="1" />
      <text x="494" y="0" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">MOTTO</text>
      <text x="494" y="24" fill="{t['ink_2']}" font-family="{SANS}" font-size="14" font-style="italic">Built different. Calm about it.</text>
    </g>

    <text x="1144" y="370" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">SYNC · {esc(data['synced_date'])}</text>
  </g>
{registration_marks(20, 20, w - 40, h - 40, t['ink_3'])}
  <rect x="0.75" y="0.75" width="{w - 1.5}" height="{h - 1.5}" rx="28" fill="none" stroke="url(#{p}-rim)" stroke-width="1.2" />"""

    return svg_shell(w, h, "Veer Pratap Singh — Systems Engineer, ML Architect & Designer", defs, style, body)


def render_pill(label: str, theme_name: str, primary: bool = False, width: int = 148, icon: str = "") -> str:
    t = THEMES[theme_name]
    h = 40
    bg_1 = t["pill_primary_bg_1"] if primary else t["pill_bg_1"]
    bg_2 = t["pill_primary_bg_2"] if primary else t["pill_bg_2"]
    ink = t["pill_primary_ink"] if primary else t["pill_ink"]
    stroke = "rgba(255,255,255,0.22)" if (primary and theme_name == "dark") else t["border_strong"]
    if primary and theme_name == "light":
        stroke = "#09090b"

    defs = f"""    <linearGradient id="pg-{theme_name}-{int(primary)}" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{bg_1}" />
      <stop offset="100%" stop-color="{bg_2}" />
    </linearGradient>"""

    icon_x = 18
    text_x = width / 2 + (5 if icon else 0)
    icon_svg = ""
    if icon == "arrow":
        text_x = width / 2 - 7
        icon_svg = (
            f'  <path d="M {width - 26} 23 L {width - 18} 15 M {width - 24} 15 L {width - 18} 15 L {width - 18} 21" '
            f'fill="none" stroke="{ink}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" opacity="0.8" />'
        )
    elif icon == "dot":
        icon_svg = f'  <circle cx="{icon_x}" cy="20" r="3" fill="{ink}" opacity="0.85" />'

    body = f"""  <rect x="0.75" y="0.75" width="{width - 1.5}" height="{h - 1.5}" rx="20" fill="url(#pg-{theme_name}-{int(primary)})" stroke="{stroke}" stroke-width="1" />
{icon_svg}
  <text x="{text_x}" y="24.5" text-anchor="middle" fill="{ink}" font-family="{SANS}" font-size="13" font-weight="500" letter-spacing="-0.01em">{esc(label)}</text>"""
    return svg_shell(width, h, label, defs, "", body)


def render_philosophy(theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 1200, 260
    p = f"phil-{theme_name}"
    defs = common_defs(t, p)

    cards = [
        (
            "01",
            "Who I Am",
            ["Quiet intensity. Emotionally", "deep, calm, and soft-spoken", "with intentional action."],
            f'<circle cx="14" cy="11" r="4.5" fill="none" stroke="{t["ink"]}" stroke-width="1.4"/><path d="M 6 22 C 6 17.5 22 17.5 22 22" fill="none" stroke="{t["ink"]}" stroke-width="1.4" stroke-linecap="round"/>',
        ),
        (
            "02",
            "What I Build",
            ["Real systems across web, ML,", "and hardware. Theory without", "execution means nothing."],
            f'<polyline points="9,9 4,14 9,19" fill="none" stroke="{t["ink"]}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/><polyline points="19,9 24,14 19,19" fill="none" stroke="{t["ink"]}" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/><line x1="15.5" y1="7" x2="12.5" y2="21" stroke="{t["ink"]}" stroke-width="1.4" stroke-linecap="round"/>',
        ),
        (
            "03",
            "Levity Design",
            ["Lightness, floating geometry,", "calm power, and spacious", "minimalism that breathes."],
            f'<polygon points="14,4 16.5,11.5 24,14 16.5,16.5 14,24 11.5,16.5 4,14 11.5,11.5" fill="none" stroke="{t["ink"]}" stroke-width="1.4" stroke-linejoin="round"/>',
        ),
        (
            "04",
            "Arena-Tested",
            ["4× Robotics Champion across", "Robowars &amp; Robocon (2025–26).", "Flysky + custom C++ logic."],
            f'<polygon points="14,4 22.5,9 22.5,19 14,24 5.5,19 5.5,9" fill="none" stroke="{t["ink"]}" stroke-width="1.4" stroke-linejoin="round"/><circle cx="14" cy="14" r="2.8" fill="{t["ink"]}"/>',
        ),
    ]

    gap = 18
    cw = (w - gap * 3) / 4  # 286.5
    header = f"""  <text x="2" y="18" fill="{t['ink']}" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="0.08em">01</text>
  <text x="28" y="18" fill="{t['ink_3']}" font-family="{SANS}" font-size="12.5" font-weight="500" letter-spacing="0.02em">Philosophy &amp; Craft</text>
  <line x1="168" y1="14" x2="{w}" y2="14" stroke="{t['hairline']}" stroke-width="1" />"""

    card_svgs = []
    for i, (idx, title, lines, icon_svg) in enumerate(cards):
        cx = i * (cw + gap)
        cy = 38
        ch = h - cy - 2
        text_lines = "\n".join(
            f'      <text x="24" y="{144 + li * 21}" fill="{t["ink_2"]}" font-family="{SANS}" font-size="13.5" font-weight="400">{ln}</text>'
            for li, ln in enumerate(lines)
        )
        card_svgs.append(
            f"""  <g transform="translate({cx:.1f},{cy})">
    <rect x="0.6" y="0.6" width="{cw - 1.2:.1f}" height="{ch - 1.2}" rx="20" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <rect x="24" y="24" width="40" height="40" rx="12" fill="{t['surface_hi']}" fill-opacity="0.7" stroke="{t['border_strong']}" stroke-width="1" />
    <g transform="translate(30,30)">{icon_svg}</g>
    <text x="{cw - 24:.1f}" y="38" text-anchor="end" fill="{t['ink_4']}" font-family="{MONO}" font-size="11" letter-spacing="0.08em">{idx}</text>
    <text x="24" y="114" fill="{t['ink']}" font-family="{SANS}" font-size="20" font-weight="500" letter-spacing="-0.025em">{esc(title)}</text>
{text_lines}
  </g>"""
        )

    body = header + "\n" + "\n".join(card_svgs)
    return svg_shell(w, h, "01 Philosophy & Craft", defs, "", body)


def render_work_card(spec: dict[str, Any], theme_name: str, repo_info: dict[str, Any] | None) -> str:
    t = THEMES[theme_name]
    w, h = 588, 250
    p = f"wk-{spec['id']}-{theme_name}"
    defs = common_defs(t, p) + f"""
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="22" /></clipPath>"""

    meta_right = spec["year"]
    if repo_info and repo_info.get("stars", 0) > 0:
        meta_right = f"★ {repo_info['stars']}  ·  {spec['year']}"

    # Tech pills row
    px = 28
    py = 186
    tag_svgs = []
    for tag in spec["tags"][:4]:
        tw = int(len(tag) * 6.4 + 20)
        if px + tw > 372:
            break
        tag_svgs.append(
            f'    <rect x="{px}" y="{py}" width="{tw}" height="24" rx="12" fill="{t["surface_hi"]}" fill-opacity="0.65" stroke="{t["border"]}" stroke-width="0.9" />'
            f'\n    <text x="{px + tw / 2:.1f}" y="{py + 15.5}" text-anchor="middle" fill="{t["ink_2"]}" font-family="{MONO}" font-size="9.5" letter-spacing="0.03em">{esc(tag)}</text>'
        )
        px += tw + 7

    schematic = spec["schematic"](t)
    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect width="{w}" height="{h}" fill="url(#{p}-slab)" rx="22" />
    <rect width="{w}" height="{h}" fill="url(#{p}-glow-tr)" opacity="0.55" />

    <!-- Right technical schematic zone -->
    <g transform="translate(384, 34)">
      <rect x="0" y="0" width="176" height="182" rx="14" fill="{t['slab_inner']}" stroke="{t['hairline']}" stroke-width="1" />
{schematic}
      <text x="12" y="169" fill="{t['ink_3']}" font-family="{MONO}" font-size="8.5" letter-spacing="0.12em">{esc(spec['code'])}</text>
      <circle cx="160" cy="166" r="2.2" fill="{t['ink_3']}" opacity="0.7" />
    </g>

    <!-- Header -->
    <text x="28" y="42" fill="{t['ink_3']}" font-family="{MONO}" font-size="10" letter-spacing="0.12em">{esc(spec['index'])}  ·  {esc(meta_right)}</text>
    <text x="28" y="84" fill="{t['ink']}" font-family="{SANS}" font-size="27" font-weight="500" letter-spacing="-0.035em">{esc(spec['title'])}</text>
    <text x="28" y="106" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">{esc(spec['role'])}</text>

    <!-- Body description -->
    <text x="28" y="136" fill="{t['ink_2']}" font-family="{SANS}" font-size="13.5">{esc(spec['desc1'])}</text>
    <text x="28" y="156" fill="{t['ink_2']}" font-family="{SANS}" font-size="13.5">{esc(spec['desc2'])}</text>

    <!-- Tags -->
{chr(10).join(tag_svgs)}

    <!-- Domain micro-caption -->
    <text x="28" y="232" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.06em">{esc(spec['url_label'])} ↗</text>
  </g>
  <rect x="0.6" y="0.6" width="{w - 1.2}" height="{h - 1.2}" rx="22" fill="none" stroke="url(#{p}-rim)" stroke-width="1.1" />"""

    return svg_shell(w, h, f"{spec['title']} — {spec['desc1']}", defs, "", body)


def schematic_carbodesk(t: dict[str, Any]) -> str:
    return f"""      <line x1="16" y1="30" x2="160" y2="30" stroke="{t['hairline']}" stroke-dasharray="2 4"/>
      <line x1="16" y1="68" x2="160" y2="68" stroke="{t['hairline']}" stroke-dasharray="2 4"/>
      <line x1="16" y1="106" x2="160" y2="106" stroke="{t['hairline']}" stroke-dasharray="2 4"/>
      <line x1="16" y1="140" x2="160" y2="140" stroke="{t['hairline']}"/>
      <path d="M 16 116 L 38 106 L 54 112 L 72 86 L 90 92 L 106 64 L 122 68 L 140 40 L 160 46 L 160 140 L 16 140 Z" fill="{t['ink']}" fill-opacity="0.06"/>
      <path d="M 16 116 L 38 106 L 54 112 L 72 86 L 90 92 L 106 64" fill="none" stroke="{t['ink']}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/>
      <path d="M 106 64 L 122 68 L 140 40 L 160 46" fill="none" stroke="{t['ink_2']}" stroke-width="1.5" stroke-dasharray="4 3" stroke-linecap="round"/>
      <circle cx="106" cy="64" r="3.6" fill="{t['ink']}"/>
      <circle cx="106" cy="64" r="7.5" fill="none" stroke="{t['ink']}" stroke-opacity="0.3"/>
      <rect x="120" y="18" width="40" height="14" rx="4" fill="{t['surface_hi']}" stroke="{t['border']}"/>
      <text x="140" y="28" text-anchor="middle" fill="{t['ink_2']}" font-family="{MONO}" font-size="7.5">LSTM</text>"""


def schematic_gitstructura(t: dict[str, Any]) -> str:
    return f"""      <g transform="translate(88, 92)">
        <polygon points="0,-58 64,-22 0,14 -64,-22" fill="{t['surface_hi']}" fill-opacity="0.5" stroke="{t['border_strong']}" stroke-width="1"/>
        <!-- Extruded treemap blocks -->
        <polygon points="-44,-22 -8,-42 18,-27 -18,-7" fill="{t['ink']}" fill-opacity="0.88"/>
        <polygon points="-44,-22 -18,-7 -18,12 -44,-3" fill="{t['ink_2']}" fill-opacity="0.72"/>
        <polygon points="-18,-7 18,-27 18,-8 -18,12" fill="{t['ink_3']}" fill-opacity="0.72"/>
        <polygon points="-4,4 22,-10 48,5 22,19" fill="{t['ink_2']}" fill-opacity="0.65"/>
        <polygon points="-4,4 22,19 22,30 -4,15" fill="{t['ink_3']}" fill-opacity="0.55"/>
        <polygon points="22,19 48,5 48,16 22,30" fill="{t['ink_4']}" fill-opacity="0.75"/>
        <polygon points="-46,10 -22,-3 0,9 -24,22" fill="{t['surface_hi']}" stroke="{t['border_strong']}" stroke-width="0.9"/>
        <polygon points="-46,10 -24,22 -24,38 -46,26" fill="{t['ink_3']}" fill-opacity="0.35"/>
        <polygon points="-24,22 0,9 0,25 -24,38" fill="{t['ink_4']}" fill-opacity="0.45"/>
        <line x1="-64" y1="22" x2="0" y2="58" stroke="{t['hairline']}"/>
        <line x1="0" y1="58" x2="64" y2="22" stroke="{t['hairline']}"/>
      </g>"""


def schematic_algoviz(t: dict[str, Any]) -> str:
    dots = []
    for r in range(5):
        for c in range(6):
            cx = 26 + c * 25
            cy = 28 + r * 24
            wall = (r, c) in {(1, 2), (2, 2), (3, 2), (2, 4)}
            on_path = (r, c) in {(4, 0), (3, 0), (2, 0), (1, 0), (0, 0), (0, 1), (0, 2), (0, 3), (1, 3), (2, 3), (3, 3), (4, 3), (4, 4), (4, 5)}
            if wall:
                dots.append(f'<rect x="{cx - 5}" y="{cy - 5}" width="10" height="10" rx="2" fill="{t["ink_4"]}" opacity="0.7"/>')
            elif on_path:
                dots.append(f'<circle cx="{cx}" cy="{cy}" r="2.8" fill="{t["ink"]}"/>')
            else:
                dots.append(f'<circle cx="{cx}" cy="{cy}" r="1.6" fill="{t["ink_4"]}"/>')
    return (
        f'      <path d="M 26 124 L 26 28 L 101 28 L 101 124 L 151 124" fill="none" stroke="{t["ink"]}" stroke-width="1.6" stroke-linejoin="round" opacity="0.8"/>\n      '
        + "\n      ".join(dots)
        + f'\n      <circle cx="26" cy="124" r="6" fill="none" stroke="{t["ink"]}" stroke-width="1.3"/>'
        + f'\n      <circle cx="151" cy="124" r="6" fill="{t["ink"]}" fill-opacity="0.2" stroke="{t["ink"]}" stroke-width="1.3"/>'
    )


def schematic_rig2real(t: dict[str, Any]) -> str:
    return f"""      <g transform="translate(88, 84)">
        <circle cx="0" cy="0" r="56" fill="none" stroke="{t['hairline']}" stroke-width="1"/>
        <circle cx="0" cy="0" r="42" fill="none" stroke="{t['hairline_strong']}" stroke-width="0.9" stroke-dasharray="3 4"/>
        <circle cx="0" cy="0" r="24" fill="none" stroke="{t['ink_2']}" stroke-width="1"/>
        <polygon points="0,-46 40,23 -40,23" fill="none" stroke="{t['ink']}" stroke-width="1.1" opacity="0.75"/>
        <polygon points="0,46 -40,-23 40,-23" fill="none" stroke="{t['ink_2']}" stroke-width="0.9" opacity="0.55"/>
        <circle cx="0" cy="0" r="4" fill="{t['ink']}"/>
        <circle cx="0" cy="-46" r="2.2" fill="{t['ink']}"/>
        <circle cx="40" cy="23" r="2.2" fill="{t['ink']}"/>
        <circle cx="-40" cy="23" r="2.2" fill="{t['ink']}"/>
      </g>"""


def schematic_bbd(t: dict[str, Any]) -> str:
    return f"""      <g transform="translate(22, 26)">
        <rect x="28" y="0" width="96" height="68" rx="8" fill="{t['surface_hi']}" fill-opacity="0.65" stroke="{t['border_strong']}"/>
        <line x1="40" y1="16" x2="108" y2="16" stroke="{t['ink_2']}" stroke-width="2" stroke-linecap="round"/>
        <line x1="40" y1="28" x2="96" y2="28" stroke="{t['ink_4']}" stroke-width="2" stroke-linecap="round"/>
        <line x1="40" y1="40" x2="86" y2="40" stroke="{t['ink_4']}" stroke-width="2" stroke-linecap="round"/>
        <rect x="0" y="42" width="54" height="76" rx="9" fill="{t['slab_bot']}" stroke="{t['ink']}" stroke-opacity="0.45" stroke-width="1.2"/>
        <rect x="10" y="56" width="34" height="22" rx="4" fill="{t['surface_hi']}" stroke="{t['border']}"/>
        <line x1="10" y1="88" x2="40" y2="88" stroke="{t['ink_2']}" stroke-width="1.6" stroke-linecap="round"/>
        <line x1="10" y1="98" x2="32" y2="98" stroke="{t['ink_4']}" stroke-width="1.6" stroke-linecap="round"/>
        <line x1="20" y1="110" x2="34" y2="110" stroke="{t['ink_3']}" stroke-width="1.6" stroke-linecap="round"/>
        <rect x="76" y="76" width="56" height="40" rx="6" fill="{t['surface']}" stroke="{t['border_strong']}"/>
        <circle cx="92" cy="96" r="5" fill="none" stroke="{t['ink']}" stroke-width="1.2"/>
        <line x1="104" y1="92" x2="122" y2="92" stroke="{t['ink_2']}" stroke-width="1.5" stroke-linecap="round"/>
        <line x1="104" y1="101" x2="117" y2="101" stroke="{t['ink_4']}" stroke-width="1.5" stroke-linecap="round"/>
      </g>"""


def schematic_robotics(t: dict[str, Any]) -> str:
    return f"""      <g transform="translate(88, 86)">
        <circle cx="0" cy="0" r="58" fill="none" stroke="{t['hairline']}" stroke-dasharray="2 5"/>
        <line x1="-68" y1="0" x2="68" y2="0" stroke="{t['hairline']}" stroke-width="0.9"/>
        <line x1="0" y1="-64" x2="0" y2="64" stroke="{t['hairline']}" stroke-width="0.9"/>
        <!-- Wedge combat chassis top-down blueprint -->
        <polygon points="-38,-22 38,-22 48,10 0,34 -48,10" fill="{t['surface_hi']}" fill-opacity="0.7" stroke="{t['ink']}" stroke-width="1.3"/>
        <rect x="-48" y="-14" width="10" height="24" rx="2.5" fill="{t['ink']}" fill-opacity="0.82"/>
        <rect x="38" y="-14" width="10" height="24" rx="2.5" fill="{t['ink']}" fill-opacity="0.82"/>
        <polygon points="-22,-22 22,-22 14,-34 -14,-34" fill="{t['ink']}" fill-opacity="0.85"/>
        <rect x="-18" y="-8" width="36" height="20" rx="3" fill="none" stroke="{t['ink_2']}" stroke-width="1" stroke-dasharray="3 2"/>
        <circle cx="0" cy="2" r="3" fill="{t['ink']}"/>
        <path d="M -52 -46 L -40 -46 M -46 -52 L -46 -40" stroke="{t['ink_3']}" stroke-width="0.9"/>
        <path d="M 40 46 L 52 46 M 46 40 L 46 52" stroke="{t['ink_3']}" stroke-width="0.9"/>
      </g>"""


WORK_SPECS: list[dict[str, Any]] = [
    {
        "id": "carbodesk",
        "index": "01",
        "title": "CarboDesk",
        "role": "PROJECT LEAD  ·  ML ARCHITECT",
        "year": "2025—26",
        "desc1": "Carbon pricing intelligence combining",
        "desc2": "sequential DL & geopolitical sentiment.",
        "tags": ["PyTorch", "FastAPI", "Next.js", "Docker"],
        "url_label": "carbo-desk.vercel.app",
        "code": "MODEL // SEQ-CARBON",
        "repo": None,
        "schematic": schematic_carbodesk,
    },
    {
        "id": "gitstructura",
        "index": "02",
        "title": "GitStructura",
        "role": "CREATOR  ·  FULL-STACK",
        "year": "2024",
        "desc1": "Turns any GitHub repo into an interactive",
        "desc2": "2.5D treemap with a live Git simulator.",
        "tags": ["Next.js", "TypeScript", "React", "Git"],
        "url_label": "gitstructura.vercel.app",
        "code": "VIS // 2.5D-TREEMAP",
        "repo": "gitstructura",
        "schematic": schematic_gitstructura,
    },
    {
        "id": "algoviz",
        "index": "03",
        "title": "AlgoViz",
        "role": "OPEN SOURCE  ·  VISUALIZER",
        "year": "2024",
        "desc1": "Real-time sorting races, A* / Dijkstra",
        "desc2": "pathfinding, and data structure lab.",
        "tags": ["Next.js", "TypeScript", "Tailwind", "OSS"],
        "url_label": "algovizvps.vercel.app",
        "code": "SIM // A*-PATHFIND",
        "repo": "algoviz",
        "schematic": schematic_algoviz,
    },
    {
        "id": "rig2real",
        "index": "04",
        "title": "Rig2Real",
        "role": "TEAM LEAD  ·  AI ENGINEER",
        "year": "2025",
        "desc1": "Bridging ancient knowledge systems with",
        "desc2": "data-backed modern sustainability goals.",
        "tags": ["Next.js", "Flask", "Postgres", "Docker"],
        "url_label": "rig2-real.vercel.app",
        "code": "SYS // HERITAGE-AI",
        "repo": None,
        "schematic": schematic_rig2real,
    },
    {
        "id": "bbd",
        "index": "05",
        "title": "BBD College Papers",
        "role": "WEB & IOS LEAD  ·  UI / UX",
        "year": "2024—26",
        "desc1": "Student exam platform spanning desktop,",
        "desc2": "iOS, and Android with Supabase backend.",
        "tags": ["Next.js", "Supabase", "TypeScript", "iOS"],
        "url_label": "bbdcollegepapers.in",
        "code": "APP // CAMPUS-NET",
        "repo": None,
        "schematic": schematic_bbd,
    },
    {
        "id": "robotics",
        "index": "06",
        "title": "Robowars × Robocon",
        "role": "HARDWARE & LOGIC LEAD  ·  BLITZKRIEG",
        "year": "2025—26",
        "desc1": "4× championship combat bot architecture",
        "desc2": "engineered with Flysky & custom C++.",
        "tags": ["C++", "Flysky", "ESP32", "CAD"],
        "url_label": "instagram.com/blitz_kreg",
        "code": "HW // 1ST-PLACE-4X",
        "repo": None,
        "schematic": schematic_robotics,
    },
]


def render_telemetry(data: dict[str, Any], theme_name: str) -> str:
    """Section 03 — Homage to portfolio EngineeringSection.tsx (dot calendar + metrics)."""
    t = THEMES[theme_name]
    w, h = 1200, 560
    p = f"tel-{theme_name}"
    m = data["metrics"]
    prof = data["profile"]
    defs = common_defs(t, p)

    # Top slab: 52-week monochrome circular dot matrix
    # Slab x=0, y=38, w=1200, h=288
    dot_r = 4.6
    step_x = 15.8
    step_y = 16.0
    cal_x = 318
    cal_y = 114

    # Month labels across the top of the dot matrix (prevent collision when month flips on week 1)
    month_labels: list[str] = []
    last_month = -1
    last_label_wi = -4
    for wi, col in enumerate(m["grid"]):
        first_day = dt.date.fromisoformat(col[0]["date"])
        if first_day.month != last_month and wi < 50:
            last_month = first_day.month
            if wi - last_label_wi >= 3:
                last_label_wi = wi
                lbl = calendar.month_abbr[first_day.month].upper()
                month_labels.append(
                    f'    <text x="{cal_x + wi * step_x:.1f}" y="{cal_y - 16}" fill="{t["ink_3"]}" '
                    f'font-family="{MONO}" font-size="9" letter-spacing="0.06em">{lbl}</text>'
                )

    # Dots
    dot_svgs: list[str] = []
    for wi, col in enumerate(m["grid"]):
        cx = cal_x + wi * step_x + dot_r
        for di, cell in enumerate(col):
            cy = cal_y + di * step_y + dot_r
            lvl = max(0, min(4, int(cell.get("level", 0))))
            fill = t["dot_levels"][lvl]
            stroke_attr = f' stroke="{t["dot_l0_stroke"]}" stroke-width="0.6"' if lvl == 0 else ""
            cls = ' class="peak-dot"' if lvl == 4 else ""
            delay = f' style="animation-delay:{(wi % 12) * 0.25:.2f}s"' if lvl == 4 else ""
            title = f"{cell['date']}: {cell['count']} contributions"
            dot_svgs.append(
                f'    <circle cx="{cx:.1f}" cy="{cy:.1f}" r="{dot_r}" fill="{fill}"{stroke_attr}{cls}{delay}>'
                f"<title>{esc(title)}</title></circle>"
            )

    # Legend dots
    legend_x = cal_x + 52 * step_x - 118
    legend_svgs = [
        f'    <text x="{legend_x - 32}" y="{cal_y + 7 * step_y + 24}" fill="{t["ink_3"]}" font-family="{MONO}" font-size="9">LESS</text>'
    ]
    for li, fill in enumerate(t["dot_levels"]):
        lx = legend_x + li * 15
        stroke_attr = f' stroke="{t["dot_l0_stroke"]}" stroke-width="0.6"' if li == 0 else ""
        legend_svgs.append(
            f'    <circle cx="{lx}" cy="{cal_y + 7 * step_y + 20.5}" r="4" fill="{fill}"{stroke_attr} />'
        )
    legend_svgs.append(
        f'    <text x="{legend_x + 76}" y="{cal_y + 7 * step_y + 24}" fill="{t["ink_3"]}" font-family="{MONO}" font-size="9">MORE</text>'
    )

    # Monthly velocity bars (bottom-left of top slab)
    monthly = m["monthly"]
    max_mo = max((x["count"] for x in monthly), default=1) or 1
    vel_svgs = []
    bx0, by_base = 34, 294
    bw = 16
    bgap = 5
    for i, item in enumerate(monthly):
        bh = max(3, int(round((item["count"] / max_mo) * 44)))
        fill = t["ink"] if item["count"] == max_mo else t["ink_3"]
        op = "0.95" if item["count"] == max_mo else "0.45"
        vel_svgs.append(
            f'    <rect x="{bx0 + i * (bw + bgap)}" y="{by_base - bh}" width="{bw}" height="{bh}" rx="3" fill="{fill}" fill-opacity="{op}">'
            f"<title>{esc(item['ym'])}: {item['count']}</title></rect>"
        )

    # Day-of-week cadence micro bars (under calendar left)
    max_dow = max((d["count"] for d in m["dow"]), default=1) or 1
    dow_svgs = []
    dx0 = 318
    for i, item in enumerate(m["dow"]):
        bw_d = max(4, int(round((item["count"] / max_dow) * 70)))
        col_x = dx0 + i * 96
        dow_svgs.append(
            f'    <text x="{col_x}" y="290" fill="{t["ink_3"]}" font-family="{MONO}" font-size="8.5">{item["label"]}</text>'
            f'\n    <rect x="{col_x + 12}" y="283" width="70" height="5" rx="2.5" fill="{t["surface_hi"]}" />'
            f'\n    <rect x="{col_x + 12}" y="283" width="{bw_d}" height="5" rx="2.5" fill="{t["ink"]}" fill-opacity="{0.45 + 0.55 * (item["count"] / max_dow):.2f}" />'
        )

    # Bottom Row: 3 sleek bento slabs matching EngineeringSection.tsx
    # Card A (0..388): Streaks & Peaks | Card B (406..794): Language Mix (by repo) | Card C (812..1200): Live Signal Log
    b_y = 346
    b_h = 212
    b_gap = 18
    b_w = (w - b_gap * 2) / 3  # 388

    # Language rows
    langs = prof.get("languages") or []
    lang_rows = []
    for li, item in enumerate(langs[:4]):
        ly = 84 + li * 30
        bar_w = max(8, int(round(item["percent"] * 2.0)))
        shade = [t["ink"], t["ink_2"], t["ink_3"], t["ink_4"]][li % 4]
        lang_rows.append(
            f'      <circle cx="26" cy="{ly - 4}" r="3.2" fill="{shade}" />'
            f'\n      <text x="38" y="{ly}" fill="{t["ink"] if li == 0 else t["ink_2"]}" font-family="{MONO}" font-size="11.5" font-weight="500">{esc(item["name"])}</text>'
            f'\n      <rect x="172" y="{ly - 8}" width="144" height="5" rx="2.5" fill="{t["surface_hi"]}" />'
            f'\n      <rect x="172" y="{ly - 8}" width="{min(144, int(bar_w * 0.72))}" height="5" rx="2.5" fill="{shade}" />'
            f'\n      <text x="362" y="{ly}" text-anchor="end" fill="{t["ink_3"]}" font-family="{MONO}" font-size="11">{item["percent"]}%</text>'
        )
    if not lang_rows:
        lang_rows.append(
            f'      <text x="26" y="120" fill="{t["ink_3"]}" font-family="{MONO}" font-size="11">Awaiting GitHub API sync…</text>'
        )

    # Recent activity rows (format cleanly as repo name + compact badge to avoid mid-word cuts)
    act_rows = []
    for ai, ev in enumerate((prof.get("recent_activity") or [])[:4]):
        ay = 84 + ai * 30
        raw_lbl = ev["label"]
        tag_suffix = ""
        m_br = re.match(r"^(.*?)\s*\[([^\]]+)\]$", raw_lbl)
        if m_br:
            base, tag_suffix = m_br.group(1), m_br.group(2)
        else:
            base = raw_lbl
        max_len = 22 if tag_suffix else 28
        shown = base if len(base) <= max_len else base[: max_len - 1] + "…"
        if tag_suffix:
            shown = f"{shown}  · {tag_suffix}"
        act_rows.append(
            f'      <rect x="24" y="{ay - 12}" width="40" height="16" rx="4" fill="{t["surface_hi"]}" stroke="{t["border"]}" stroke-width="0.7" />'
            f'\n      <text x="44" y="{ay - 0.5}" text-anchor="middle" fill="{t["ink_2"]}" font-family="{MONO}" font-size="8.5" letter-spacing="0.06em">{esc(ev["kind"].strip())}</text>'
            f'\n      <text x="74" y="{ay}" fill="{t["ink"] if ai == 0 else t["ink_2"]}" font-family="{MONO}" font-size="10.4">{esc(shown)}</text>'
            f'\n      <text x="364" y="{ay}" text-anchor="end" fill="{t["ink_3"]}" font-family="{MONO}" font-size="9.5">{esc(ev["date"][5:])}</text>'
        )
    if not act_rows:
        act_rows.append(
            f'      <text x="24" y="120" fill="{t["ink_3"]}" font-family="{MONO}" font-size="11">Quiet channel — building locally.</text>'
        )

    style = """    .peak-dot { animation: peakBreath 3.6s ease-in-out infinite; }
    @keyframes peakBreath { 0%, 100% { opacity: 1; } 50% { opacity: 0.48; } }
    @media (prefers-reduced-motion: reduce) { .peak-dot { animation: none !important; } }"""

    body = f"""  <text x="2" y="18" fill="{t['ink']}" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="0.08em">04</text>
  <text x="28" y="18" fill="{t['ink_3']}" font-family="{SANS}" font-size="12.5" font-weight="500" letter-spacing="0.02em">Live Telemetry &amp; Contribution Calendar</text>
  <line x1="278" y1="14" x2="1032" y2="14" stroke="{t['hairline']}" stroke-width="1" />
  <text x="{w}" y="18" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.1em">AUTO-SYNC · 6H CADENCE</text>

  <!-- TOP SLAB: 52-WEEK MONOCHROME DOT MATRIX -->
  <g transform="translate(0, 38)">
    <rect x="0.6" y="0.6" width="{w - 1.2}" height="288" rx="22" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <line x1="286" y1="24" x2="286" y2="264" stroke="{t['hairline']}" stroke-width="1" />

    <!-- Left KPI column -->
    <text x="34" y="42" fill="{t['ink_3']}" font-family="{MONO}" font-size="10" letter-spacing="0.14em">YEAR CONTRIBUTIONS</text>
    <text x="34" y="102" fill="url(#{p}-chrome)" font-family="{SANS}" font-size="56" font-weight="600" letter-spacing="-0.045em">{m['total']:,}</text>
    <text x="34" y="128" fill="{t['ink_2']}" font-family="{MONO}" font-size="10.5">{m['active_days']} active days · peak {m['peak_count']}/day</text>
    <text x="34" y="146" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5">{esc(m['range_start'])} → {esc(m['range_end'])}</text>

    <text x="34" y="198" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.14em">12-MONTH VELOCITY</text>
    <g transform="translate(0, -34)">
{chr(10).join(vel_svgs)}
    </g>
    <text x="34" y="274" fill="{t['ink_3']}" font-family="{MONO}" font-size="8.5" letter-spacing="0.06em">BEST · {esc(m['best_month']['label'])} ({m['best_month']['count']})</text>

    <!-- Right Calendar header -->
    <text x="318" y="42" fill="{t['ink_3']}" font-family="{MONO}" font-size="10" letter-spacing="0.12em">52-WEEK CONTRIBUTION CALENDAR</text>
    <text x="1164" y="42" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5">@{esc(USERNAME)}</text>
  </g>

  <!-- Calendar content in global coordinates matching cal_x/cal_y -->
{chr(10).join(month_labels)}
{chr(10).join(dot_svgs)}
{chr(10).join(legend_svgs)}
  <!-- Day-of-week cadence inside bottom of top slab -->
{chr(10).join(dow_svgs)}

  <!-- BOTTOM BENTO ROW -->
  <!-- Card A: Cadence & Streaks -->
  <g transform="translate(0, {b_y})">
    <rect x="0.6" y="0.6" width="{b_w - 1.2}" height="{b_h - 1.2}" rx="20" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <text x="26" y="34" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.12em">CADENCE &amp; STREAKS</text>
    <line x1="26" y1="48" x2="362" y2="48" stroke="{t['hairline']}" stroke-width="1" />

    <text x="26" y="84" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">CURRENT</text>
    <text x="26" y="118" fill="{t['ink']}" font-family="{SANS}" font-size="34" font-weight="500" letter-spacing="-0.03em">{m['current_streak']}d</text>

    <line x1="184" y1="68" x2="184" y2="124" stroke="{t['hairline']}" stroke-width="1" />
    <text x="206" y="84" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">LONGEST</text>
    <text x="206" y="118" fill="{t['ink']}" font-family="{SANS}" font-size="34" font-weight="500" letter-spacing="-0.03em">{m['longest_streak']}d</text>

    <line x1="26" y1="142" x2="362" y2="142" stroke="{t['hairline']}" stroke-width="1" />
    <text x="26" y="168" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">STARS</text>
    <text x="26" y="190" fill="{t['ink_2']}" font-family="{MONO}" font-size="14">{prof['stars']}</text>
    <text x="140" y="168" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">FOLLOWERS</text>
    <text x="140" y="190" fill="{t['ink_2']}" font-family="{MONO}" font-size="14">{prof['followers']}</text>
    <text x="272" y="168" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">PUBLIC</text>
    <text x="272" y="190" fill="{t['ink_2']}" font-family="{MONO}" font-size="14">{prof['public_repos']} repos</text>
  </g>

  <!-- Card B: Language Mix (repo count, honest vs .ipynb JSON bloat) -->
  <g transform="translate({b_w + b_gap:.1f}, {b_y})">
    <rect x="0.6" y="0.6" width="{b_w - 1.2}" height="{b_h - 1.2}" rx="20" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <text x="26" y="34" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.12em">LANGUAGES · BY REPO</text>
    <text x="362" y="34" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9">PUBLIC</text>
    <line x1="26" y1="48" x2="362" y2="48" stroke="{t['hairline']}" stroke-width="1" />
{chr(10).join(lang_rows)}
  </g>

  <!-- Card C: Public Signal Log -->
  <g transform="translate({(b_w + b_gap) * 2:.1f}, {b_y})">
    <rect x="0.6" y="0.6" width="{b_w - 1.2}" height="{b_h - 1.2}" rx="20" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <text x="24" y="34" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.12em">SIGNAL LOG</text>
    <text x="364" y="34" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9">LIVE PUBLIC</text>
    <line x1="24" y1="48" x2="364" y2="48" stroke="{t['hairline']}" stroke-width="1" />
{chr(10).join(act_rows)}
  </g>"""

    return svg_shell(w, h, "03 Live Telemetry & Contribution Calendar", defs, style, body)


def render_isometric(data: dict[str, Any], theme_name: str) -> str:
    """Bespoke smoked-glass & brushed-chrome 3D isometric contribution skyline."""
    t = THEMES[theme_name]
    w, h = 1200, 410
    p = f"iso-{theme_name}"
    m = data["metrics"]
    grid = m["grid"]
    defs = common_defs(t, p) + f"""
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="24" /></clipPath>"""

    # True 2:1 dimetric projection centered cleanly inside 1200x410 with generous margin
    # 52 weeks along +x_i (right-down), 7 days along +y_i (left-down)
    dx = 9.4
    dy = 4.5
    origin_x = 408.0
    origin_y = 104.0
    gap = 0.84  # slight spacing between crystal pillars
    max_count = max(m["peak_count"], 1)

    pillars: list[str] = []
    # Painter's algorithm: back-to-front (smaller week + day index first)
    for wi in range(52):
        for di in range(7):
            cell = grid[wi][di]
            cnt = int(cell.get("count", 0))
            lvl = max(0, min(4, int(cell.get("level", 0))))
            top_c, left_c, right_c = t["iso_levels"][lvl]

            # Height maps non-linearly so small commits read clearly and spikes soar
            if cnt == 0:
                ph = 3.2
            else:
                ph = 7.0 + (math.sqrt(cnt) / math.sqrt(max_count)) * 88.0

            cx = origin_x + (wi - di) * dx
            cy = origin_y + (wi + di) * dy
            sx = dx * gap
            sy = dy * gap

            # Base diamond corners (top, right, bottom, left)
            bt = (cx, cy - sy)
            br = (cx + sx, cy)
            bb = (cx, cy + sy)
            bl = (cx - sx, cy)

            # Extruded top diamond corners
            tt = (bt[0], bt[1] - ph)
            tr = (br[0], br[1] - ph)
            tb = (bb[0], bb[1] - ph)
            tl = (bl[0], bl[1] - ph)

            stroke = f' stroke="{t["iso_base_stroke"]}" stroke-width="0.35"' if lvl == 0 else ""
            top_pts = f"{tt[0]:.1f},{tt[1]:.1f} {tr[0]:.1f},{tr[1]:.1f} {tb[0]:.1f},{tb[1]:.1f} {tl[0]:.1f},{tl[1]:.1f}"
            left_pts = f"{tl[0]:.1f},{tl[1]:.1f} {tb[0]:.1f},{tb[1]:.1f} {bb[0]:.1f},{bb[1]:.1f} {bl[0]:.1f},{bl[1]:.1f}"
            right_pts = f"{tb[0]:.1f},{tb[1]:.1f} {tr[0]:.1f},{tr[1]:.1f} {br[0]:.1f},{br[1]:.1f} {bb[0]:.1f},{bb[1]:.1f}"

            peak_cls = ' class="iso-peak"' if lvl == 4 else ""
            pillars.append(
                f'    <g{peak_cls}><title>{esc(cell["date"])}: {cnt}</title>'
                f'<polygon points="{left_pts}" fill="{left_c}"{stroke}/>'
                f'<polygon points="{right_pts}" fill="{right_c}"{stroke}/>'
                f'<polygon points="{top_pts}" fill="{top_c}"{stroke}/></g>'
            )

    style = """    .iso-peak { animation: peakGlint 4.2s ease-in-out infinite; }
    @keyframes peakGlint { 0%, 100% { opacity: 1; } 50% { opacity: 0.72; } }
    @media (prefers-reduced-motion: reduce) { .iso-peak { animation: none !important; } }"""

    # Floor slab border diamond under grid
    fc_x, fc_y = origin_x + (25.5 - 3) * dx, origin_y + (25.5 + 3) * dy
    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect width="{w}" height="{h}" fill="url(#{p}-slab)" rx="24" />
    <rect width="{w}" height="{h}" fill="url(#{p}-glow-tr)" opacity="0.6" />
    <rect width="{w}" height="{h}" fill="url(#{p}-dots)" opacity="0.35" />

    <!-- Floor reflection ellipse -->
    <ellipse cx="{fc_x:.1f}" cy="{fc_y + 10:.1f}" rx="390" ry="105" fill="{t['floor_glow']}" />

    <!-- Header labels -->
    <text x="36" y="42" fill="{t['ink_3']}" font-family="{MONO}" font-size="10" letter-spacing="0.14em">ELEVATION MODEL // 52W × 7D</text>
    <text x="36" y="68" fill="{t['ink']}" font-family="{SANS}" font-size="22" font-weight="500" letter-spacing="-0.03em">Contribution Topography</text>

    <text x="1164" y="42" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="10" letter-spacing="0.12em">PEAK {m['peak_count']} / DAY</text>
    <text x="1164" y="62" text-anchor="end" fill="{t['ink_2']}" font-family="{MONO}" font-size="9.5">{esc(m['peak_date'])}</text>

    <!-- 3D Monochrome Isometric Pillars -->
{chr(10).join(pillars)}

    <!-- Bottom architectural caption -->
    <text x="36" y="382" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.12em">SQRT-SCALED EXTRUSION · MONOCHROME GLASS</text>
    <text x="1164" y="382" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.12em">{esc(m['range_start'])}  —  {esc(m['range_end'])}</text>
  </g>
{registration_marks(18, 18, w - 36, h - 36, t['ink_3'], 7)}
  <rect x="0.6" y="0.6" width="{w - 1.2}" height="{h - 1.2}" rx="24" fill="none" stroke="url(#{p}-rim)" stroke-width="1.1" />"""

    return svg_shell(w, h, "Contribution Topography — 3D Isometric Monochrome Skyline", defs, style, body)


def render_stack(theme_name: str) -> str:
    """SkillsOrbit-inspired tilted 3D squircle glass orbit + categorized stack ledger."""
    t = THEMES[theme_name]
    w, h = 1200, 340
    p = f"stk-{theme_name}"
    defs = common_defs(t, p)

    # Tilted orbital squircle tiles inspired directly by SkillsOrbit.tsx
    orbit_items = [
        "TS", "Next", "React", "Py", "Torch", "FastAPI",
        "Node", "Supa", "C++", "ESP32", "Pi", "Docker",
    ]
    ocx, ocy = 285.0, 178.0
    rx, ry = 205.0, 74.0

    nodes_back = []
    nodes_front = []
    for i, lbl in enumerate(orbit_items):
        ang = (i / len(orbit_items)) * math.tau - math.pi * 0.42
        nx = ocx + math.cos(ang) * rx
        ny = ocy + math.sin(ang) * ry
        depth = (math.sin(ang) + 1) / 2  # 0 = far back, 1 = front
        size = 38 + depth * 22
        op = 0.30 + depth * 0.70
        fs = 8.8 + depth * 2.5
        tile = (
            f'    <g transform="translate({nx - size / 2:.1f},{ny - size / 2:.1f})" opacity="{op:.2f}">'
            f'\n      <rect width="{size:.1f}" height="{size:.1f}" rx="{size * 0.28:.1f}" '
            f'fill="{t["surface_hi"] if depth > 0.5 else t["surface"]}" stroke="url(#{p}-rim)" stroke-width="1.1" />'
            f'\n      <text x="{size / 2:.1f}" y="{size / 2 + fs * 0.36:.1f}" text-anchor="middle" '
            f'fill="{t["ink"]}" font-family="{MONO}" font-size="{fs:.1f}" font-weight="600">{esc(lbl)}</text>'
            f"\n    </g>"
        )
        if depth < 0.5:
            nodes_back.append((depth, tile))
        else:
            nodes_front.append((depth, tile))

    nodes_back.sort(key=lambda x: x[0])
    nodes_front.sort(key=lambda x: x[0])

    groups = [
        ("SYSTEMS & WEB", "Next.js · React · TypeScript · Tailwind · Framer Motion · Node.js · Django · Supabase · Postgres"),
        ("ML & INTELLIGENCE", "PyTorch · TensorFlow · Scikit-Learn · Pandas · NumPy · OpenCV · FastAPI · LangChain · Gemini API"),
        ("HARDWARE & ROBOTICS", "ESP32 · Raspberry Pi · Arduino · Embedded C / C++ · Flysky RF · PID Loops · Motor Drivers · CAD"),
        ("INFRA & CRAFT", "Git · Docker · Linux · Vercel · Firebase · Figma · Spline · Ghostscript · PWA"),
    ]
    row_svgs = []
    for gi, (label, items) in enumerate(groups):
        gy = 92 + gi * 54
        row_svgs.append(
            f'    <text x="588" y="{gy}" fill="{t["ink_3"]}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">{esc(label)}</text>'
            f'\n    <text x="588" y="{gy + 20}" fill="{t["ink"] if gi == 0 else t["ink_2"]}" font-family="{SANS}" font-size="13.5" font-weight="400">{esc(items)}</text>'
            + (f'\n    <line x1="588" y1="{gy + 34}" x2="1158" y2="{gy + 34}" stroke="{t["hairline"]}" stroke-width="1" />' if gi < 3 else "")
        )

    style = """    .core-ring { transform-origin: 285px 178px; animation: coreSpin 36s linear infinite; }
    @keyframes coreSpin { to { transform: rotate(360deg); } }
    @media (prefers-reduced-motion: reduce) { .core-ring { animation: none !important; } }"""

    body = f"""  <text x="2" y="18" fill="{t['ink']}" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="0.08em">03</text>
  <text x="28" y="18" fill="{t['ink_3']}" font-family="{SANS}" font-size="12.5" font-weight="500" letter-spacing="0.02em">Architecture &amp; Stack Orbit</text>
  <line x1="210" y1="14" x2="{w}" y2="14" stroke="{t['hairline']}" stroke-width="1" />

  <g transform="translate(0, 38)">
    <rect x="0.6" y="0.6" width="{w - 1.2}" height="298" rx="22" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <line x1="556" y1="26" x2="556" y2="272" stroke="{t['hairline']}" stroke-width="1" />

    <!-- Floor glow & elliptical orbit track -->
    <ellipse cx="{ocx}" cy="{ocy + 68}" rx="178" ry="26" fill="{t['floor_glow']}" />
    <ellipse cx="{ocx}" cy="{ocy}" rx="{rx}" ry="{ry}" fill="none" stroke="{t['hairline_strong']}" stroke-width="1" stroke-dasharray="3 5" />

    <!-- Back orbit tiles -->
{chr(10).join(tile for _, tile in nodes_back)}

    <!-- Central chrome core -->
    <circle cx="{ocx}" cy="{ocy}" r="42" fill="none" stroke="{t['hairline']}" stroke-width="1" stroke-dasharray="2 6" class="core-ring" />
    <circle cx="{ocx}" cy="{ocy}" r="30" fill="{t['slab_bot']}" stroke="url(#{p}-rim)" stroke-width="1.3" />
    <text x="{ocx}" y="{ocy + 4}" text-anchor="middle" fill="{t['ink']}" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="0.16em">VPS</text>

    <!-- Front orbit tiles -->
{chr(10).join(tile for _, tile in nodes_front)}

    <text x="36" y="34" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">STACK RING · 12 CORES</text>
    <text x="36" y="274" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.1em">SOFTWARE  ↔  ML  ↔  HARDWARE</text>

    <!-- Right structured stack ledger -->
    <text x="588" y="34" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.14em">LAYERED CAPABILITIES</text>
    <g transform="translate(0, -18)">
{chr(10).join(row_svgs)}
    </g>
  </g>"""

    return svg_shell(w, h, "Architecture & Stack Orbit", defs, style, body)


def render_timeline(theme_name: str) -> str:
    """Section 04 — Precision caliper timeline matching portfolio src/data/timeline.ts."""
    t = THEMES[theme_name]
    w, h = 1200, 240
    p = f"tl-{theme_name}"
    defs = common_defs(t, p)

    entries = [
        ("2023", "Foundations", "Self-learning JS, Python", "and first web builds.", False),
        ("2024", "Web & Robotics", "Next.js apps, Arduino,", "Raspberry Pi & campus tools.", False),
        ("2025", "Systems & Arena", "Production stacks + 1st in", "Robowars & Robocon.", False),
        ("2026", "ML & Repeat Champ", "CarboDesk, FreeCV & back-to-", "back Utkarsh championships.", True),
    ]

    axis_y = 112
    xs = [150, 450, 750, 1050]
    nodes = []
    for (year, title, l1, l2, active), cx in zip(entries, xs):
        dot = (
            f'      <circle cx="{cx}" cy="{axis_y}" r="11" fill="none" stroke="{t["ink"]}" stroke-width="1" opacity="0.45" class="tl-ring" />'
            f'\n      <circle cx="{cx}" cy="{axis_y}" r="5" fill="{t["ink"]}" />'
            if active
            else f'      <circle cx="{cx}" cy="{axis_y}" r="4.5" fill="{t["slab_bot"]}" stroke="{t["ink_2"]}" stroke-width="1.6" />'
        )
        nodes.append(
            f'      <line x1="{cx}" y1="{axis_y - 20}" x2="{cx}" y2="{axis_y + 20}" stroke="{t["hairline_strong"]}" stroke-width="1" />'
            f"\n{dot}"
            f'\n      <text x="{cx}" y="78" text-anchor="middle" fill="{t["ink"] if active else t["ink_3"]}" font-family="{MONO}" font-size="13" font-weight="600" letter-spacing="0.1em">{year}</text>'
            f'\n      <text x="{cx}" y="152" text-anchor="middle" fill="{t["ink"]}" font-family="{SANS}" font-size="16" font-weight="500" letter-spacing="-0.02em">{esc(title)}</text>'
            f'\n      <text x="{cx}" y="175" text-anchor="middle" fill="{t["ink_2"]}" font-family="{SANS}" font-size="12.5">{esc(l1)}</text>'
            f'\n      <text x="{cx}" y="193" text-anchor="middle" fill="{t["ink_3"]}" font-family="{SANS}" font-size="12.5">{esc(l2)}</text>'
        )

    # Caliper minor ticks along axis
    ticks = [
        f'      <line x1="{tx}" y1="{axis_y - 4}" x2="{tx}" y2="{axis_y + 4}" stroke="{t["hairline"]}" stroke-width="1" />'
        for tx in range(70, 1131, 30)
        if all(abs(tx - cx) > 12 for cx in xs)
    ]

    style = """    .tl-ring { transform-box: fill-box; transform-origin: center; animation: tlPulse 2.6s ease-out infinite; }
    @keyframes tlPulse { 0% { transform: scale(0.7); opacity: 0.8; } 100% { transform: scale(1.9); opacity: 0; } }
    @media (prefers-reduced-motion: reduce) { .tl-ring { animation: none !important; } }"""

    body = f"""  <text x="2" y="18" fill="{t['ink']}" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="0.08em">05</text>
  <text x="28" y="18" fill="{t['ink_3']}" font-family="{SANS}" font-size="12.5" font-weight="500" letter-spacing="0.02em">Chronology &amp; Milestones</text>
  <line x1="204" y1="14" x2="{w}" y2="14" stroke="{t['hairline']}" stroke-width="1" />

  <g transform="translate(0, 38)">
    <rect x="0.6" y="0.6" width="{w - 1.2}" height="198" rx="22" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1.1" />
    <line x1="56" y1="{axis_y}" x2="1144" y2="{axis_y}" stroke="{t['hairline_strong']}" stroke-width="1" />
{chr(10).join(ticks)}
{chr(10).join(nodes)}
  </g>"""

    return svg_shell(w, h, "04 Chronology & Milestones", defs, style, body)


def render_section_header(index: str, label: str, right_label: str, theme_name: str, line_x: int = 180) -> str:
    t = THEMES[theme_name]
    w, h = 1200, 28
    right_svg = (
        f'  <text x="{w}" y="18" text-anchor="end" fill="{t["ink_3"]}" font-family="{MONO}" font-size="9.5" letter-spacing="0.1em">{esc(right_label)}</text>'
        if right_label
        else ""
    )
    body = f"""  <text x="2" y="18" fill="{t['ink']}" font-family="{MONO}" font-size="11" font-weight="600" letter-spacing="0.08em">{esc(index)}</text>
  <text x="28" y="18" fill="{t['ink_3']}" font-family="{SANS}" font-size="12.5" font-weight="500" letter-spacing="0.02em">{esc(label)}</text>
  <line x1="{line_x}" y1="14" x2="{w if not right_label else w - len(right_label) * 7.2 - 18:.0f}" y2="14" stroke="{t['hairline']}" stroke-width="1" />
{right_svg}"""
    return svg_shell(w, h, f"{index} {label}", "", "", body)


def render_hud(data: dict[str, Any], theme_name: str) -> str:
    """Monochrome re-imagining of the original VPS-CORE HUD uplink console.

    Keeps all three iconic modules (rotating spatial wireframe, system events log,
    and throughput sparkline + 7-period frequency bars), upgraded to match the
    portfolio's obsidian/chrome & bone-paper/graphite glass aesthetic and driven
    by real live GitHub contribution data.
    """
    t = THEMES[theme_name]
    w, h = 1200, 316
    p = f"hud-{theme_name}"
    m = data["metrics"]
    prof = data["profile"]
    days = data["contributions"]["days"]

    # Last 14 days sparkline series (real GitHub counts)
    last14 = [int(d.get("count", 0)) for d in days[-14:]]
    while len(last14) < 14:
        last14.insert(0, 0)
    max14 = max(last14) or 1
    sx0, sx_step = 20.0, 260.0 / 13.0
    sy_base, sy_h = 104.0, 48.0
    spark_pts = [
        (sx0 + i * sx_step, sy_base - (v / max14) * sy_h) for i, v in enumerate(last14)
    ]
    spark_line = " ".join(f"{'M' if i == 0 else 'L'} {x:.1f} {y:.1f}" for i, (x, y) in enumerate(spark_pts))
    spark_area = f"{spark_line} L {spark_pts[-1][0]:.1f} {sy_base:.1f} L {spark_pts[0][0]:.1f} {sy_base:.1f} Z"
    peak_i = max(range(len(last14)), key=lambda i: last14[i])
    peak_x, peak_y = spark_pts[peak_i]
    end_x, end_y = spark_pts[-1]

    # Last 7 weekly totals bar chart (real GitHub counts)
    last49 = [int(d.get("count", 0)) for d in days[-49:]]
    while len(last49) < 49:
        last49.insert(0, 0)
    weekly = [sum(last49[i : i + 7]) for i in range(0, 49, 7)]
    max_w = max(weekly) or 1
    bx0, bw, bgap, by_base, b_max_h = 20, 26, 13.0, 206, 56
    bars_svg = []
    for i, val in enumerate(weekly):
        bh = 3 if val == 0 else max(6, int(round((val / max_w) * b_max_h)))
        bx = bx0 + i * (bw + bgap)
        is_hi = val == max_w and val > 0
        fill = t["ink"] if is_hi else (t["ink_3"] if val > 0 else t["surface_hi"])
        op = "0.96" if is_hi else ("0.55" if val > 0 else "0.9")
        bars_svg.append(
            f'      <rect x="{bx:.1f}" y="{by_base - bh}" width="{bw}" height="{bh}" rx="3" fill="{fill}" fill-opacity="{op}">'
            f"<title>W-{6 - i}: {val} contributions</title></rect>"
        )

    # Staggered terminal event log lines (legible at frame 0 with subtle scan highlight)
    events = [
        ("00:01", "INFO", "Boot sequence initiated · VPS-CORE", False),
        ("00:02", "SUCC", "Portfolio live → veerpratapsingh.vercel.app", False),
        ("00:04", "INFO", "Calibrating ESP32 / Flysky drivers (1000Hz)", False),
        ("00:06", "SUCC", "CarboDesk + GitStructura telemetry synced", False),
        ("00:08", "SYNC", f"{m['total']:,} contribs · streak {m['current_streak']}d / best {m['longest_streak']}d", False),
        ("00:10", "WAIT", "Awaiting next build input", True),
    ]
    log_svgs = []
    for i, (ts, tag, msg, caret) in enumerate(events):
        ly = 74 + i * 25.5
        pill_fill = t["ink"] if tag == "SUCC" else t["surface_hi"]
        pill_ink = t["canvas"] if tag == "SUCC" else t["ink_2"]
        pill_stroke = "none" if tag == "SUCC" else t["border"]
        msg_fill = t["ink"] if tag in ("SUCC", "SYNC") else t["ink_2"]
        caret_svg = (
            f'<rect x="{133 + len(msg) * 6.9:.1f}" y="{ly - 9.5}" width="6.5" height="12" fill="{t["ink"]}" class="hud-caret" />'
            if caret
            else ""
        )
        log_svgs.append(
            f'      <g class="hud-line hl{i}">'
            f'<text x="20" y="{ly}" fill="{t["ink_3"]}" font-family="{MONO}" font-size="10.5">[{ts}]</text>'
            f'<rect x="74" y="{ly - 11}" width="40" height="15" rx="4" fill="{pill_fill}" stroke="{pill_stroke}" stroke-width="0.7" />'
            f'<text x="94" y="{ly}" text-anchor="middle" fill="{pill_ink}" font-family="{MONO}" font-size="8.6" font-weight="600" letter-spacing="0.06em">{tag}</text>'
            f'<text x="126" y="{ly}" fill="{msg_fill}" font-family="{MONO}" font-size="11.2">{esc(msg)}</text>'
            f"{caret_svg}</g>"
        )

    defs = common_defs(t, p) + f"""
    <clipPath id="{p}-clip"><rect x="1" y="1" width="{w - 2}" height="{h - 2}" rx="24" /></clipPath>
    <linearGradient id="{p}-spark-fill" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['ink']}" stop-opacity="0.16" />
      <stop offset="100%" stop-color="{t['ink']}" stop-opacity="0" />
    </linearGradient>"""

    style = """    .hud-cw { transform-origin: 0px 0px; animation: hudSpin 18s linear infinite; }
    .hud-ccw { transform-origin: 0px 0px; animation: hudSpin 26s linear infinite reverse; }
    .hud-fast { transform-origin: 0px 0px; animation: hudSpin 12s linear infinite; }
    @keyframes hudSpin { to { transform: rotate(360deg); } }

    .hud-pulse { animation: hudPulse 2.4s ease-in-out infinite; }
    .hud-ring { transform-box: fill-box; transform-origin: center; animation: hudRing 2.4s ease-out infinite; }
    @keyframes hudPulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.45; } }
    @keyframes hudRing { 0% { transform: scale(0.7); opacity: 0.85; } 100% { transform: scale(2.8); opacity: 0; } }

    .hud-caret { animation: hudBlink 1.1s steps(1) infinite; }
    @keyframes hudBlink { 0%, 49% { opacity: 1; } 50%, 100% { opacity: 0; } }

    .hud-line { animation: hudScan 9s ease-in-out infinite; }
    .hl0 { animation-delay: 0s; }
    .hl1 { animation-delay: 1.5s; }
    .hl2 { animation-delay: 3.0s; }
    .hl3 { animation-delay: 4.5s; }
    .hl4 { animation-delay: 6.0s; }
    .hl5 { animation-delay: 7.5s; }
    @keyframes hudScan {
      0%, 100% { opacity: 0.84; }
      10% { opacity: 1; }
      25% { opacity: 0.72; }
    }

    @media (prefers-reduced-motion: reduce) {
      .hud-cw, .hud-ccw, .hud-fast, .hud-pulse, .hud-ring, .hud-caret, .hud-line { animation: none !important; }
      .hud-line { opacity: 1; }
    }"""

    body = f"""  <g clip-path="url(#{p}-clip)">
    <rect width="{w}" height="{h}" fill="url(#{p}-slab)" rx="24" />
    <rect width="{w}" height="{h}" fill="url(#{p}-glow-tr)" opacity="0.55" />
    <rect width="{w}" height="{h}" fill="url(#{p}-dots)" opacity="0.45" />

    <!-- Top telemetry uplink bar -->
    <rect x="0" y="0" width="{w}" height="40" fill="{t['surface']}" fill-opacity="0.55" />
    <line x1="0" y1="40" x2="{w}" y2="40" stroke="{t['hairline']}" stroke-width="1" />
    <text x="24" y="24" fill="{t['ink_2']}" font-family="{MONO}" font-size="10.5" font-weight="600" letter-spacing="0.12em">SYSTEM_TELEMETRY_UPLINK // NODE: VPS-CORE</text>
    <text x="1146" y="24" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="10" letter-spacing="0.12em">STATUS: NOMINAL</text>
    <circle cx="1166" cy="20" r="3.4" fill="{t['ink']}" class="hud-pulse" />
    <circle cx="1166" cy="20" r="3.4" fill="none" stroke="{t['ink']}" stroke-width="1" class="hud-ring" />

    <!-- MODULE 01: SPATIAL AWARENESS -->
    <g transform="translate(22, 58)">
      <rect x="0" y="0" width="300" height="236" rx="16" fill="{t['slab_inner']}" fill-opacity="0.88" stroke="{t['hairline_strong']}" stroke-width="1" />
      <text x="18" y="26" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.12em">MODULE_01: SPATIAL_AWARENESS</text>
      <line x1="18" y1="36" x2="282" y2="36" stroke="{t['hairline']}" stroke-width="1" />

      <!-- Counter-rotating wireframe core (homage to original hud.svg) -->
      <g transform="translate(150, 114)">
        <line x1="-68" y1="0" x2="68" y2="0" stroke="{t['hairline']}" stroke-width="0.8" />
        <line x1="0" y1="-64" x2="0" y2="64" stroke="{t['hairline']}" stroke-width="0.8" />
        <circle cx="0" cy="0" r="56" fill="none" stroke="{t['ink_3']}" stroke-width="0.9" stroke-dasharray="4 5" opacity="0.55" class="hud-cw" />
        <circle cx="0" cy="0" r="38" fill="none" stroke="{t['ink_3']}" stroke-width="0.9" opacity="0.7" class="hud-ccw" />
        <polygon points="0,-46 40,23 -40,23" fill="none" stroke="{t['ink']}" stroke-width="1.15" opacity="0.85" class="hud-fast" />
        <polygon points="0,46 -40,-23 40,-23" fill="none" stroke="{t['ink_2']}" stroke-width="0.95" opacity="0.5" class="hud-ccw" />
        <circle cx="0" cy="0" r="3.4" fill="{t['ink']}" />
      </g>

      <text x="18" y="198" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.06em">PITCH: <tspan fill="{t['ink_2']}">+12.4°</tspan></text>
      <text x="18" y="216" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.06em">YAW:   <tspan fill="{t['ink_2']}">-04.1°</tspan></text>
      <text x="282" y="198" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.06em">ACTIVE: <tspan fill="{t['ink_2']}">{m['active_days']}d</tspan></text>
      <text x="282" y="216" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.06em">REPOS: <tspan fill="{t['ink_2']}">{prof['public_repos']}</tspan></text>
    </g>

    <!-- MODULE 02: SYSTEM EVENTS -->
    <g transform="translate(340, 58)">
      <rect x="0" y="0" width="520" height="236" rx="16" fill="{t['slab_inner']}" fill-opacity="0.88" stroke="{t['hairline_strong']}" stroke-width="1" />
      <text x="20" y="26" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.12em">MODULE_02: SYSTEM_EVENTS</text>
      <text x="500" y="26" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9" letter-spacing="0.08em">SYNC · {esc(data['synced_date'])}</text>
      <line x1="20" y1="36" x2="500" y2="36" stroke="{t['hairline']}" stroke-width="1" />
{chr(10).join(log_svgs)}
    </g>

    <!-- MODULE 03: PERFORMANCE (Live 14d Sparkline + 7w Bars) -->
    <g transform="translate(878, 58)">
      <rect x="0" y="0" width="300" height="236" rx="16" fill="{t['slab_inner']}" fill-opacity="0.88" stroke="{t['hairline_strong']}" stroke-width="1" />
      <text x="20" y="26" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.12em">MODULE_03: PERFORMANCE</text>
      <line x1="20" y1="36" x2="280" y2="36" stroke="{t['hairline']}" stroke-width="1" />

      <text x="20" y="54" fill="{t['ink_3']}" font-family="{MONO}" font-size="8.8" letter-spacing="0.1em">THROUGHPUT · 14D</text>
      <text x="280" y="54" text-anchor="end" fill="{t['ink_2']}" font-family="{MONO}" font-size="8.8">PEAK {max14}</text>
      <line x1="20" y1="{sy_base:.1f}" x2="280" y2="{sy_base:.1f}" stroke="{t['hairline']}" stroke-width="1" />
      <path d="{spark_area}" fill="url(#{p}-spark-fill)" />
      <path d="{spark_line}" fill="none" stroke="{t['ink']}" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round" />
      <circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="3.2" fill="{t['ink']}" />
      <circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="3.0" fill="{t['slab_bot']}" stroke="{t['ink']}" stroke-width="1.4" class="hud-pulse" />

      <text x="20" y="136" fill="{t['ink_3']}" font-family="{MONO}" font-size="8.8" letter-spacing="0.1em">COMMIT_FREQ · 7W</text>
      <text x="280" y="136" text-anchor="end" fill="{t['ink_2']}" font-family="{MONO}" font-size="8.8">MAX {max_w}</text>
      <line x1="20" y1="{by_base}" x2="280" y2="{by_base}" stroke="{t['hairline']}" stroke-width="1" />
{chr(10).join(bars_svg)}
      <text x="20" y="222" fill="{t['ink_3']}" font-family="{MONO}" font-size="8.2" letter-spacing="0.08em">W-6</text>
      <text x="280" y="222" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="8.2" letter-spacing="0.08em">NOW</text>
    </g>
  </g>
  <rect x="0.6" y="0.6" width="{w - 1.2}" height="{h - 1.2}" rx="24" fill="none" stroke="url(#{p}-rim)" stroke-width="1.1" />"""

    return svg_shell(w, h, "VPS-CORE System Telemetry Uplink Console", defs, style, body)


def render_footer(data: dict[str, Any], theme_name: str) -> str:
    t = THEMES[theme_name]
    w, h = 1200, 96
    p = f"ft-{theme_name}"
    defs = common_defs(t, p)
    body = f"""  <rect x="0.6" y="0.6" width="{w - 1.2}" height="{h - 1.2}" rx="20" fill="url(#{p}-slab)" stroke="url(#{p}-rim)" stroke-width="1" />
{vps_monogram(34, 34, 0.9, t['ink'])}
  <line x1="98" y1="34" x2="98" y2="62" stroke="{t['hairline']}" stroke-width="1" />
  <text x="116" y="46" fill="{t['ink']}" font-family="{SANS}" font-size="13.5" font-weight="500" letter-spacing="-0.01em">Quiet intensity. Practical work.</text>
  <text x="116" y="63" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">PRECISION  ·  LEVITY  ·  EXECUTION</text>
  <text x="1164" y="46" text-anchor="end" fill="{t['ink_2']}" font-family="{MONO}" font-size="10.5" letter-spacing="0.08em">VEERPRATAPSINGH.VERCEL.APP</text>
  <text x="1164" y="63" text-anchor="end" fill="{t['ink_3']}" font-family="{MONO}" font-size="9.5" letter-spacing="0.08em">@{esc(USERNAME.upper())}  ·  {esc(data['synced_date'])}</text>"""
    return svg_shell(w, h, "Veer Pratap Singh — Colophon", defs, "", body)


def write_svg(name: str, content: str) -> None:
    path = ASSETS_DIR / name
    path.write_text(content, encoding="utf-8")


def main() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    data = load_telemetry()
    repo_map = data["profile"].get("repo_map") or {}

    pills = [
        ("portfolio", "Portfolio", True, 146, "arrow"),
        ("projects", "Archive", False, 118, ""),
        ("journal", "Journal", False, 114, ""),
        ("guestbook", "Guestbook", False, 128, ""),
        ("linkedin", "LinkedIn", False, 118, ""),
        ("x", "X", False, 82, ""),
        ("email", "Email", False, 108, "dot"),
    ]

    for theme in ("dark", "light"):
        write_svg(f"hero-{theme}.svg", render_hero(data, theme))
        write_svg(f"philosophy-{theme}.svg", render_philosophy(theme))
        write_svg(f"section-works-{theme}.svg", render_section_header("02", "Selected Systems & Works", "CLICK ANY CARD", theme, line_x=208))
        write_svg(f"telemetry-{theme}.svg", render_telemetry(data, theme))
        write_svg(f"isometric-{theme}.svg", render_isometric(data, theme))
        write_svg(f"hud-{theme}.svg", render_hud(data, theme))
        write_svg(f"stack-{theme}.svg", render_stack(theme))
        write_svg(f"timeline-{theme}.svg", render_timeline(theme))
        write_svg(f"footer-{theme}.svg", render_footer(data, theme))

        for spec in WORK_SPECS:
            r_info = repo_map.get(spec["repo"].lower()) if spec["repo"] else None
            write_svg(f"work-{spec['id']}-{theme}.svg", render_work_card(spec, theme, r_info))

        for pid, label, primary, width, icon in pills:
            write_svg(f"pill-{pid}-{theme}.svg", render_pill(label, theme, primary=primary, width=width, icon=icon))

    m = data["metrics"]
    p = data["profile"]
    print(
        f"Generated SVG monograph suite for @{USERNAME}: "
        f"{m['total']} contribs, {m['active_days']} active days, "
        f"streak {m['current_streak']}d/{m['longest_streak']}d, "
        f"{p['public_repos']} public repos, {p['stars']} stars, {p['followers']} followers."
    )


if __name__ == "__main__":
    main()
