#!/usr/bin/env python3
"""Update the single live status line in README.md from public GitHub data.

Zero third-party dependencies (Python 3 stdlib only).
Uses GitHub's public contributions fragment (includes anonymized private counts
without exposing any private repo names) plus the public REST API.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "Veerpratapsingh08")
README_PATH = Path(__file__).resolve().parents[2] / "README.md"
START = "<!--START_SECTION:status-->"
END = "<!--END_SECTION:status-->"


def http_get(url: str, accept: str = "application/vnd.github+json") -> str:
    headers = {
        "User-Agent": "Veerpratapsingh08-status/1.0",
        "Accept": accept,
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_status() -> str:
    html = http_get(
        f"https://github.com/users/{USERNAME}/contributions",
        accept="text/html",
    )
    m = re.search(r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year", html)
    contribs = int(m.group(1).replace(",", "")) if m else 0

    repos = json.loads(
        http_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100")
    )
    if not isinstance(repos, list):
        repos = []
    own = [r for r in repos if not r.get("fork") and not r.get("archived") and r.get("name") != USERNAME]
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))
    today = dt.date.today().isoformat()

    star_word = "star" if stars == 1 else "stars"
    return f"`{contribs:,} contributions in the last year · {len(own)} public repos · {stars} {star_word} · updated {today}`"


def main() -> None:
    readme = README_PATH.read_text(encoding="utf-8")
    if START not in readme or END not in readme:
        print("Status markers missing from README.md", file=sys.stderr)
        sys.exit(1)

    line = fetch_status()
    pattern = re.compile(rf"{re.escape(START)}.*?{re.escape(END)}", re.DOTALL)
    updated = pattern.sub(f"{START}\n{line}\n{END}", readme)
    if updated == readme:
        print("Status unchanged.")
        return

    README_PATH.write_text(updated, encoding="utf-8")
    print(f"Updated status: {line}")


if __name__ == "__main__":
    main()

