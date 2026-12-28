#!/usr/bin/env python3
"""profile-cards-action: self-hosted GitHub profile stat cards.

Fetches a user's public contribution calendar and repository languages through
the GitHub GraphQL API and writes SVG cards to an output folder. Standard
library only, so it runs on any GitHub-hosted runner with no install step.

Environment variables (set by action.yml):
  GH_TOKEN      token used for the GraphQL API (the workflow's GITHUB_TOKEN works)
  GH_USERNAME   GitHub login to build cards for
  CARDS         comma-separated list: activity, streak, languages
  THEME         bento-dark | bento-light | glass
  OUTPUT_DIR    folder to write SVGs into
  SAMPLE_JSON   optional path to a saved API response (tests and previews)
"""
import html
import json
import os
import sys
import urllib.request
from collections import OrderedDict
from datetime import date, timedelta

FONT = "'Segoe UI', Inter, -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif"
MONO = "'JetBrains Mono', 'SF Mono', Consolas, Menlo, monospace"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

THEMES = {
    "bento-dark": dict(bg="#111114", border="#26262b", text="#f4f4f5", muted="#a1a1aa", dim="#71717a", track="#26262b",
                       accents=["#818cf8", "#a78bfa", "#34d399", "#fbbf24", "#38bdf8", "#fb7185"],
                       bar=("#6366f1", "#38bdf8"), glow=0.22, glass=False),
    "bento-light": dict(bg="#ffffff", border="#e4e4e7", text="#18181b", muted="#52525b", dim="#71717a", track="#e4e4e7",
                        accents=["#4f46e5", "#7c3aed", "#059669", "#d97706", "#0284c7", "#e11d48"],
                        bar=("#4f46e5", "#0ea5e9"), glow=0.10, glass=False),
    "glass": dict(bg="#050816", border="#ffffff", text="#ffffff", muted="#cbd5e1", dim="#94a3b8", track="#ffffff26",
                  accents=["#38bdf8", "#818cf8", "#2dd4bf", "#a78bfa", "#60a5fa", "#f0abfc"],
                  bar=("#4f46e5", "#38bdf8"), glow=0.0, glass=True,
                  blobs=["#1d4ed8", "#4338ca", "#0e7490", "#3730a3"]),
}

QUERY = """query($login: String!) {
  user(login: $login) {
    name
    contributionsCollection {
      restrictedContributionsCount
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      nodes { languages(first: 10, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name color } } } }
    }
  }
}"""


# ---------------------------------------------------------------- data
def fetch(login, token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-cards-action"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if data.get("errors"):
        sys.exit(f"GitHub API error: {data['errors'][0].get('message')}")
    user = data["data"]["user"]
    if user is None:
        sys.exit(f"GitHub user '{login}' not found")
    return user


def days_of(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    return [d for w in cal["weeks"] for d in w["contributionDays"]]


def streaks(days, today=None):
    """Current and longest streak (in days) within the calendar window.
    Today may still be empty without breaking the current streak."""
    today = (today or date.today()).isoformat()
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] > 0 else 0
        longest = max(longest, run)
    current, seq = 0, list(reversed(days))
    if seq and seq[0]["date"] == today and seq[0]["contributionCount"] == 0:
        seq = seq[1:]
    for d in seq:
        if d["contributionCount"] == 0:
            break
        current += 1
    return current, longest


def summarize(user, today=None):
    cc = user["contributionsCollection"]
    days = days_of(user)
    months = OrderedDict()
    for d in days:
        months[d["date"][:7]] = months.get(d["date"][:7], 0) + d["contributionCount"]
    current, longest = streaks(days, today)
    best = max(days, key=lambda d: d["contributionCount"]) if days else {"date": "-", "contributionCount": 0}
    langs = {}
    for repo in (user.get("repositories") or {}).get("nodes") or []:
        for e in repo["languages"]["edges"]:
            n = e["node"]
            cur = langs.setdefault(n["name"], {"size": 0, "color": n.get("color") or "#94a3b8"})
            cur["size"] += e["size"]
    total_size = sum(v["size"] for v in langs.values()) or 1
    top = sorted(langs.items(), key=lambda kv: -kv[1]["size"])[:6]
    return dict(
        name=user.get("name") or "",
        total=cc["contributionCalendar"]["totalContributions"],
        private=cc["restrictedContributionsCount"],
        active=sum(1 for d in days if d["contributionCount"] > 0),
        months=list(months.items())[-12:],
        best=best, current=current, longest=longest,
        languages=[(k, v["color"], v["size"] / total_size) for k, v in top],
    )


# ---------------------------------------------------------------- drawing
class Card:
    def __init__(self, w, h, theme):
        self.w, self.h, self.t = w, h, THEMES[theme]
        self.defs, self.body, self.n = [], [], 0

    def uid(self, p):
        self.n += 1
        return f"{p}{self.n}"

    def tile(self, x, y, w, h, accent, corner="tl"):
        t = self.t
        if t["glass"]:
            self.body.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="22" fill="url(#sheen)" stroke="url(#edge)" stroke-width="1.3"/>')
            return
        g = self.uid("g")
        cx, cy = {"tl": ("0%", "0%"), "tr": ("100%", "0%"), "bl": ("0%", "100%"), "br": ("100%", "100%")}[corner]
        self.defs.append(f'<radialGradient id="{g}" cx="{cx}" cy="{cy}" r="85%"><stop offset="0" stop-color="{accent}" stop-opacity="{t["glow"]}"/>'
                         f'<stop offset="1" stop-color="{accent}" stop-opacity="0"/></radialGradient>')
        self.body.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="{t["bg"]}"/>'
                         f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="24" fill="url(#{g})"/>'
                         f'<rect x="{x + .5}" y="{y + .5}" width="{w - 1}" height="{h - 1}" rx="24" fill="none" stroke="{t["border"]}"/>')

    def text(self, x, y, s, size=14, weight=400, fill=None, anchor="start", font=FONT, extra=""):
        self.body.append(f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" '
                         f'fill="{fill or self.t["text"]}" text-anchor="{anchor}" {extra}>{html.escape(str(s))}</text>')

    def label(self, x, y, s, accent):
        self.body.append(f'<circle cx="{x + 4}" cy="{y - 4}" r="4" fill="{accent}"/>')
        self.text(x + 16, y, s.upper(), 12, 700, accent, font=MONO, extra='letter-spacing="1.5"')

    def svg(self, title):
        t = self.t
        backdrop = ""
        if t["glass"]:
            self.defs.append(
                '<filter id="soft" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="55"/></filter>'
                '<linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.15"/><stop offset="1" stop-color="#fff" stop-opacity="0.05"/></linearGradient>'
                '<linearGradient id="edge" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity="0.5"/><stop offset="0.5" stop-color="#fff" stop-opacity="0.12"/><stop offset="1" stop-color="#fff" stop-opacity="0.32"/></linearGradient>'
                f'<clipPath id="outer"><rect width="{self.w}" height="{self.h}" rx="28"/></clipPath>')
            pts = [(0.15, 0.2), (0.45, 0.95), (0.75, 0.15), (0.95, 0.85)]
            blobs = "".join(f'<circle cx="{px * self.w:.0f}" cy="{py * self.h:.0f}" r="{max(self.w, self.h) * 0.25:.0f}" fill="{c}" opacity="0.6"/>'
                            for (px, py), c in zip(pts, t["blobs"]))
            backdrop = f'<g clip-path="url(#outer)"><rect width="{self.w}" height="{self.h}" fill="{t["bg"]}"/><g filter="url(#soft)">{blobs}</g></g>'
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}" '
                f'role="img" aria-label="{html.escape(title)}"><title>{html.escape(title)}</title>'
                f'<defs>{"".join(self.defs)}</defs>{backdrop}{"".join(self.body)}</svg>')


def activity_card(s, theme):
    c = Card(1200, 360, theme)
    a = c.t["accents"]
    pad = 20 if c.t["glass"] else 0
    tiles = [(f"{s['total']:,}", "contributions, 1 year", a[0]),
             (f"{s['private']:,}", "in private repositories", a[1]),
             (f"{s['active']}", "active days", a[2]),
             (f"{s['current']}", "day current streak", a[3])]
    tw, th = 180 - pad // 2, 170 - pad
    for i, (big, small, col) in enumerate(tiles):
        x, y = pad + (i % 2) * (tw + 20), pad + (i // 2) * (th + 20)
        c.tile(x, y, tw, th, col, ["tl", "tr", "bl", "br"][i])
        c.body.append(f'<rect x="{x + 24}" y="{y + 26}" width="28" height="4" rx="2" fill="{col}"/>')
        c.text(x + 24, y + 86, big, 38, 800, extra='letter-spacing="-1"')
        c.text(x + 26, y + 116, small, 13, 600, c.t["muted"])
    cx0 = pad + 2 * tw + 40
    c.tile(cx0, pad, 1200 - cx0 - pad, 360 - 2 * pad, a[4], "tr")
    c.label(cx0 + 34, pad + 46, "Monthly activity", a[4])
    gx, gy, gw, gh = cx0 + 40, pad + 84, 1200 - cx0 - pad - 80, 190 - pad
    g = c.uid("bar")
    c.defs.append(f'<linearGradient id="{g}" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="{c.t["bar"][0]}"/><stop offset="1" stop-color="{c.t["bar"][1]}"/></linearGradient>')
    months = s["months"] or [(date.today().strftime("%Y-%m"), 0)]
    mx = max(v for _, v in months) or 1
    bw = gw / len(months)
    for i, (m, v) in enumerate(months):
        h = max(4, v / mx * (gh - 28))
        x, w = gx + i * bw + bw * 0.2, bw * 0.6
        c.body.append(f'<rect x="{x:.1f}" y="{gy + gh - h:.1f}" width="{w:.1f}" height="{h:.1f}" rx="6" fill="url(#{g})"/>')
        c.text(f"{x + w / 2:.1f}", f"{gy + gh - h - 8:.1f}", v, 12, 700, anchor="middle")
        c.text(f"{x + w / 2:.1f}", gy + gh + 22, MONTHS[int(m[5:]) - 1], 12, 600, c.t["muted"], "middle")
    c.text(1200 - pad - 30, 360 - pad - 22, f"Best day {s['best']['contributionCount']} on {s['best']['date']}  ·  updated {date.today().isoformat()}",
           11, 400, c.t["dim"], "end")
    return c.svg(f"GitHub activity: {s['total']} contributions in the last year")


def streak_card(s, theme):
    c = Card(600, 240, theme)
    a = c.t["accents"]
    pad = 16 if c.t["glass"] else 0
    w = (600 - 2 * pad - 20) / 2
    for i, (big, small, col) in enumerate([(s["current"], "Current streak", a[3]), (s["longest"], "Longest streak", a[0])]):
        x = pad + i * (w + 20)
        c.tile(x, pad, w, 240 - 2 * pad, col, "tl" if i == 0 else "tr")
        c.label(x + 26, pad + 42, small, col)
        c.text(x + 24, pad + 138, big, 64, 800, extra='letter-spacing="-2"')
        c.text(x + 26, pad + 174, "days in a row", 14, 600, c.t["muted"])
    return c.svg(f"Streak: current {s['current']} days, longest {s['longest']} days")


def languages_card(s, theme):
    langs = s["languages"]
    c = Card(600, 240, theme)
    pad = 16 if c.t["glass"] else 0
    c.tile(pad, pad, 600 - 2 * pad, 240 - 2 * pad, c.t["accents"][1], "tl")
    c.label(pad + 30, pad + 44, "Top languages", c.t["accents"][1])
    bx, by, bw = pad + 30, pad + 66, 600 - 2 * pad - 60
    clip = c.uid("lc")
    c.defs.append(f'<clipPath id="{clip}"><rect x="{bx}" y="{by}" width="{bw}" height="12" rx="6"/></clipPath>')
    x = bx
    parts = []
    for name, color, share in langs:
        parts.append(f'<rect x="{x:.1f}" y="{by}" width="{bw * share:.1f}" height="12" fill="{color}"/>')
        x += bw * share
    c.body.append(f'<g clip-path="url(#{clip})"><rect x="{bx}" y="{by}" width="{bw}" height="12" fill="{c.t["track"]}"/>{"".join(parts)}</g>')
    if not langs:
        c.text(bx, by + 60, "No public repository languages yet", 14, 600, c.t["muted"])
    for i, (name, color, share) in enumerate(langs):
        lx, ly = bx + (i % 2) * (bw / 2), by + 50 + (i // 2) * 34
        c.body.append(f'<circle cx="{lx + 6}" cy="{ly - 5}" r="6" fill="{color}"/>')
        c.text(lx + 20, ly, name, 15, 700)
        c.text(lx + bw / 2 - 24, ly, f"{share * 100:.1f}%", 14, 600, c.t["muted"], "end")
    return c.svg("Top languages: " + ", ".join(f"{n} {p * 100:.0f}%" for n, _, p in langs))


RENDERERS = {"activity": activity_card, "streak": streak_card, "languages": languages_card}


def main():
    login = os.environ.get("GH_USERNAME", "").strip()
    theme = os.environ.get("THEME", "bento-dark").strip()
    cards = [x.strip() for x in os.environ.get("CARDS", "activity,streak,languages").split(",") if x.strip()]
    out = os.environ.get("OUTPUT_DIR", "profile-cards")
    if theme not in THEMES:
        sys.exit(f"Unknown theme '{theme}'. Use one of: {', '.join(THEMES)}")
    bad = [x for x in cards if x not in RENDERERS]
    if bad:
        sys.exit(f"Unknown card(s) {bad}. Use any of: {', '.join(RENDERERS)}")
    if os.environ.get("SAMPLE_JSON"):
        with open(os.environ["SAMPLE_JSON"]) as f:
            user = json.load(f)
    else:
        if not login:
            sys.exit("GH_USERNAME is empty")
        user = fetch(login, os.environ.get("GH_TOKEN", ""))
    s = summarize(user)
    os.makedirs(out, exist_ok=True)
    for name in cards:
        path = os.path.join(out, f"{name}.svg")
        with open(path, "w", encoding="utf-8") as f:
            f.write(RENDERERS[name](s, theme))
        print(f"wrote {path}")
    print(f"total={s['total']} private={s['private']} active={s['active']} current={s['current']} longest={s['longest']}")


if __name__ == "__main__":
    main()
