import datetime as dt
import json
import os
import textwrap
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("PROFILE_USER", "aqeelabbas454")
TOKEN = os.environ.get("GH_TOKEN", "")
OUT = Path("img")

INK = "#070b14"
SURFACE = "#0c1322"
SURFACE_2 = "#111a2c"
LINE = "#1d2940"
TEXT = "#e6edf7"
MUTED = "#8b9ab3"
TEAL = "#2dd4bf"
VIOLET = "#a78bfa"
SKY = "#38bdf8"
ROSE = "#fb7185"
EMERALD = "#34d399"
INDIGO = "#818cf8"
ACCENTS = [TEAL, SKY, VIOLET, ROSE]
PALETTE = [TEAL, SKY, VIOLET, ROSE, EMERALD, INDIGO]
HEAT = ["#141d31", "#0e4a47", "#12766c", "#1aa592", "#2dd4bf"]
SANS = "'Inter','Segoe UI',Ubuntu,Helvetica,Arial,sans-serif"
MONO = "'JetBrains Mono',ui-monospace,SFMono-Regular,Menlo,Consolas,monospace"

STYLE = (
    "<style>"
    f".s{{font-family:{SANS}}}"
    f".m{{font-family:{MONO}}}"
    ".up{animation:up .8s cubic-bezier(.2,.8,.2,1) both}"
    "@keyframes up{from{opacity:0;transform:translateY(10px)}}"
    ".flow{stroke-dasharray:6 10;animation:flow 1.1s linear infinite}"
    "@keyframes flow{to{stroke-dashoffset:-32}}"
    ".blink{animation:blink 1.1s steps(2) infinite}"
    "@keyframes blink{to{visibility:hidden}}"
    "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    "</style>"
)

QUERY = """
query ($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false, first: 100) {
      totalCount
      nodes {
        name
        description
        stargazerCount
        primaryLanguage { name color }
      }
    }
    pinnedItems(first: 6, types: REPOSITORY) {
      nodes {
        ... on Repository {
          name
          description
          stargazerCount
          primaryLanguage { name color }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays { contributionCount date weekday }
        }
      }
    }
  }
}
"""


def fetch_profile():
    if not TOKEN:
        return None
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "profile-cards",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        payload = json.load(response)
    user = (payload.get("data") or {}).get("user")
    if payload.get("errors") or not user:
        raise SystemExit(f"GitHub query failed: {payload.get('errors')}")
    return user


def empty_profile():
    return {
        "followers": {"totalCount": 0},
        "repositories": {"totalCount": 0, "nodes": []},
        "pinnedItems": {"nodes": []},
        "contributionsCollection": {
            "totalCommitContributions": 0,
            "totalPullRequestContributions": 0,
            "contributionCalendar": {"totalContributions": 0, "weeks": []},
        },
    }


def calendar_weeks(profile):
    weeks = profile["contributionsCollection"]["contributionCalendar"]["weeks"]
    if weeks:
        return weeks
    today = dt.date.today()
    start = today - dt.timedelta(days=today.isoweekday() % 7 + 52 * 7)
    return [
        {
            "contributionDays": [
                {
                    "contributionCount": 0,
                    "date": (start + dt.timedelta(weeks=w, days=d)).isoformat(),
                    "weekday": d,
                }
                for d in range(7)
            ]
        }
        for w in range(53)
    ]


def svg(width, height, label, body, defs=""):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
        f"{STYLE}<defs>{defs}</defs>{body}</svg>"
    )


def panel(width, height):
    return (
        f'<rect width="{width}" height="{height}" rx="18" fill="{SURFACE}"/>'
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="17.5" fill="none" stroke="{LINE}"/>'
    )


def text(x, y, value, size=16, fill=TEXT, weight=400, cls="s", anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" class="{cls}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}"{extra}>{escape(str(value))}</text>'
    )


def clip(value, limit):
    value = value or ""
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def wrap(value, width, lines):
    parts = textwrap.wrap(value or "", width=width)
    if len(parts) > lines:
        parts = parts[:lines]
        parts[-1] = parts[-1].rstrip(" .,;:") + "…"
    return parts


def swatch(name):
    return PALETTE[sum(map(ord, name)) % len(PALETTE)]


def level_of(count, peak):
    if not count or not peak:
        return 0
    return 1 + min(3, count * 4 // peak)


def streaks(counts):
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    trimmed = counts[:-1] if counts and counts[-1] == 0 else counts
    current = 0
    for count in reversed(trimmed):
        if not count:
            break
        current += 1
    return current, longest


def month_labels(weeks):
    labels = []
    previous = None
    for index, week in enumerate(weeks):
        if not week["contributionDays"]:
            continue
        first = dt.date.fromisoformat(week["contributionDays"][0]["date"])
        if first.month != previous and first.day <= 7:
            previous = first.month
            if not labels or index - labels[-1][0] >= 3:
                labels.append((index, first.strftime("%b")))
    return labels


def pipeline():
    stages = [("Prompt", MUTED), ("Schema", SKY), ("Generate", TEAL), ("Validate", VIOLET), ("Ship", TEXT)]
    box_w, box_h, gap, top = 180, 46, 40, 268
    left = (1200 - (len(stages) * box_w + (len(stages) - 1) * gap)) // 2
    parts = []
    for index, (label, color) in enumerate(stages):
        x = left + index * (box_w + gap)
        delay = 0.5 + index * 0.12
        box = (
            f'<rect x="{x}" y="{top}" width="{box_w}" height="{box_h}" rx="12" '
            f'fill="{SURFACE_2}" stroke="{color}" stroke-opacity=".6"/>'
        )
        label_svg = text(x + box_w / 2, top + 29, label, size=16, fill=color, weight=600, cls="m", anchor="middle")
        parts.append(f'<g class="up" style="animation-delay:{delay:.2f}s">{box}{label_svg}</g>')
        if index < len(stages) - 1:
            start_x = x + box_w + 10
            end_x = x + box_w + gap - 10
            mid_y = top + box_h / 2
            parts.append(
                f'<line class="flow" x1="{start_x}" y1="{mid_y}" x2="{end_x}" y2="{mid_y}" '
                f'stroke="{TEAL}" stroke-width="2" stroke-linecap="round"/>'
            )
    return "".join(parts)


def hero():
    defs = (
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{INK}"/><stop offset="1" stop-color="#0b1a33"/></linearGradient>'
        f'<radialGradient id="glowA" cx=".12" cy=".08" r=".6">'
        f'<stop offset="0" stop-color="{TEAL}" stop-opacity=".22"/>'
        f'<stop offset="1" stop-color="{TEAL}" stop-opacity="0"/></radialGradient>'
        f'<radialGradient id="glowB" cx=".92" cy=".95" r=".55">'
        f'<stop offset="0" stop-color="{VIOLET}" stop-opacity=".2"/>'
        f'<stop offset="1" stop-color="{VIOLET}" stop-opacity="0"/></radialGradient>'
        f'<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse">'
        f'<circle cx="1.5" cy="1.5" r="1.2" fill="{LINE}"/></pattern>'
    )
    width, height = 1200, 340
    frame = f'rx="18" width="{width}" height="{height}"'
    body = [
        f'<rect {frame} fill="url(#bg)"/>',
        f'<rect {frame} fill="url(#dots)" opacity=".7"/>',
        f'<rect {frame} fill="url(#glowA)"/>',
        f'<rect {frame} fill="url(#glowB)"/>',
        f'<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="17.5" fill="none" stroke="{LINE}"/>',
        f'<circle cx="1010" cy="130" r="150" fill="none" stroke="{TEAL}" stroke-opacity=".12"/>',
        f'<circle cx="1010" cy="130" r="210" fill="none" stroke="{VIOLET}" stroke-opacity=".1"/>',
        f'<g class="up" style="animation-delay:.1s">'
        + text(64, 92, "AI ENGINEER  ·  LAHORE, PK", size=15, fill=TEAL, weight=600, cls="m", extra=' letter-spacing="2"')
        + "</g>",
        f'<g class="up" style="animation-delay:.2s">'
        + text(60, 172, "Aqeel Abbas", size=76, weight=800, extra=' letter-spacing="-2"')
        + "</g>",
        f'<g class="up" style="animation-delay:.3s">'
        + text(64, 218, "I turn language models into products that hold up in production.", size=22, fill=MUTED)
        + "</g>",
        pipeline(),
    ]
    return svg(width, height, "Aqeel Abbas, AI Engineer", "".join(body), defs)


def focus():
    items = [
        ("01", "LLM features", "Structured output with JSON schemas, so the app gets the shape it expects.", "LLM APIs · schemas · prompts"),
        ("02", "Output validation", "Automated checks and review steps before any AI output reaches users.", "evals · pipelines · QA"),
        ("03", "Applied vision", "Image recognition and calorie estimation, served through an API.", "vision · APIs · dashboards"),
        ("04", "Production systems", "Admin panels, APIs and cloud deployments that keep AI features running.", "Node · Laravel · AWS · Docker"),
    ]
    width, height = 1200, 270
    parts = [panel(width, height), text(34, 52, "What I build", size=22, weight=700)]
    card_w, card_h, gap, top = 270, 176, 20, 74
    for index, (number, title, description, tags) in enumerate(items):
        x = 30 + index * (card_w + gap)
        accent = ACCENTS[index]
        lines = wrap(description, 29, 3)
        desc_svg = "".join(text(x + 22, top + 94 + n * 19, line, size=14, fill=MUTED) for n, line in enumerate(lines))
        parts.append(
            f'<g class="up" style="animation-delay:{0.15 + index * 0.1:.2f}s">'
            f'<rect x="{x}" y="{top}" width="{card_w}" height="{card_h}" rx="16" fill="{SURFACE_2}" stroke="{LINE}"/>'
            f'<rect x="{x + 22}" y="{top}" width="48" height="4" rx="2" fill="{accent}"/>'
            + text(x + 22, top + 34, number, size=13, fill=accent, weight=600, cls="m")
            + text(x + 22, top + 64, title, size=20, weight=700)
            + desc_svg
            + text(x + 22, top + 160, tags, size=12, fill=MUTED, cls="m")
            + "</g>"
        )
    return svg(width, height, "What I build", "".join(parts))


def status():
    width, height = 580, 280
    rows = [
        ("$ whoami", "Aqeel Abbas · AI Engineer", TEXT),
        ("$ based", "Lahore, Pakistan · UTC+5", TEXT),
        ("$ focus", "LLM features, output validation, vision", TEXT),
        ("$ status", "open to AI Engineer roles", TEAL),
        ("$ hiring", "full-time · contract · freelance", TEXT),
    ]
    parts = [panel(width, height)]
    for cx, color in ((28, ROSE), (46, VIOLET), (64, TEAL)):
        parts.append(f'<circle cx="{cx}" cy="28" r="5" fill="{color}"/>')
    parts.append(text(88, 33, "~/profile", size=13, fill=MUTED, cls="m"))
    parts.append(f'<line x1="0" y1="50" x2="{width}" y2="50" stroke="{LINE}"/>')
    y = 92
    for prompt, value, color in rows:
        parts.append(text(28, y, prompt, size=15, fill=TEAL, weight=600, cls="m"))
        parts.append(text(124, y, value, size=15, fill=color, cls="m"))
        y += 34
    parts.append(text(28, y, "$", size=15, fill=TEAL, weight=600, cls="m"))
    parts.append(f'<rect class="blink" x="46" y="{y - 14}" width="9" height="18" fill="{TEAL}"/>')
    return svg(width, height, "Status", "".join(parts))


def stats(profile):
    repos = profile["repositories"]["nodes"]
    activity = profile["contributionsCollection"]
    tiles = [
        ("Public repos", profile["repositories"]["totalCount"]),
        ("Stars earned", sum(repo["stargazerCount"] for repo in repos)),
        ("Followers", profile["followers"]["totalCount"]),
        ("Commits · 12 mo", activity["totalCommitContributions"]),
        ("Pull requests · 12 mo", activity["totalPullRequestContributions"]),
    ]
    width, height, tile_w, gap = 1200, 150, 216, 12
    left = (width - (len(tiles) * tile_w + (len(tiles) - 1) * gap)) // 2
    parts = [panel(width, height)]
    for index, (label, value) in enumerate(tiles):
        x = left + index * (tile_w + gap)
        color = ACCENTS[index % len(ACCENTS)]
        parts.append(
            f'<rect x="{x}" y="28" width="{tile_w}" height="94" rx="14" fill="{SURFACE_2}" stroke="{LINE}"/>'
            + text(x + 22, 80, f"{value:,}", size=34, fill=color, weight=700)
            + text(x + 22, 108, label, size=14, fill=MUTED)
        )
    return svg(width, height, "GitHub statistics", "".join(parts))


def heatmap(profile):
    weeks = calendar_weeks(profile)
    calendar = profile["contributionsCollection"]["contributionCalendar"]
    days = [day for week in weeks for day in week["contributionDays"]]
    peak = max((day["contributionCount"] for day in days), default=0)
    current, longest = streaks([day["contributionCount"] for day in days])
    width, height = 1200, 252
    cell, step, left, top = 12, 16, 40, 110
    parts = [
        panel(width, height),
        text(40, 44, "Contributions", size=18, weight=700),
        text(40, 66, f"{calendar['totalContributions']:,} in the last 12 months", size=14, fill=MUTED),
        f'<line x1="912" y1="84" x2="912" y2="236" stroke="{LINE}"/>',
    ]
    for index, label in month_labels(weeks):
        parts.append(text(left + index * step, 100, label, size=11, fill=MUTED, cls="m"))
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            count = day["contributionCount"]
            color = HEAT[level_of(count, peak)]
            x = left + column * step
            y = top + day["weekday"] * step
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="3" fill="{color}">'
                f'<title>{day["date"]}: {count} contributions</title></rect>'
            )
    parts.append(text(40, 240, "Less", size=12, fill=MUTED))
    for index, color in enumerate(HEAT):
        parts.append(f'<rect x="{84 + index * 16}" y="230" width="12" height="12" rx="3" fill="{color}"/>')
    parts.append(text(170, 240, "More", size=12, fill=MUTED))
    parts.append(text(940, 118, "Current streak", size=14, fill=MUTED))
    parts.append(text(940, 156, f"{current} days", size=30, fill=TEAL, weight=700))
    parts.append(text(940, 196, "Longest streak", size=14, fill=MUTED))
    parts.append(text(940, 234, f"{longest} days", size=30, fill=VIOLET, weight=700))
    return svg(width, height, "Contribution heatmap", "".join(parts))


def languages(profile):
    repos = profile["repositories"]["nodes"]
    totals = {}
    for repo in repos:
        language = repo.get("primaryLanguage")
        if language:
            totals[language["name"]] = totals.get(language["name"], 0) + 1
    ranked = sorted(totals.items(), key=lambda item: (-item[1], item[0]))[:6]
    width, height = 580, 280
    parts = [
        panel(width, height),
        text(28, 44, "Languages", size=18, weight=700),
        text(28, 64, "by public repositories", size=13, fill=MUTED),
    ]
    if not ranked:
        parts.append(text(28, 118, "No public repositories yet", size=15, fill=MUTED))
    peak = ranked[0][1] if ranked else 1
    for index, (name, count) in enumerate(ranked):
        y = 110 + index * 28
        color = PALETTE[index % len(PALETTE)]
        bar = max(6, int(260 * count / peak))
        parts.append(
            f'<circle cx="34" cy="{y - 5}" r="6" fill="{color}"/>'
            + text(50, y, name, size=15)
            + f'<rect x="200" y="{y - 11}" width="260" height="10" rx="5" fill="{LINE}"/>'
            + f'<rect x="200" y="{y - 11}" width="{bar}" height="10" rx="5" fill="{color}"/>'
            + text(478, y, count, size=13, fill=MUTED, cls="m")
        )
    return svg(width, height, "Top languages", "".join(parts))


def featured(profile):
    pinned = [node for node in profile["pinnedItems"]["nodes"] if node and node.get("name")]
    if not pinned:
        pinned = sorted(profile["repositories"]["nodes"], key=lambda repo: -repo["stargazerCount"])[:6]
    width = 1200
    if not pinned:
        height = 130
        body = [
            panel(width, height),
            text(30, 44, "Featured work", size=22, weight=700),
            text(30, 84, "Pin repositories on your profile to feature them here.", size=15, fill=MUTED),
        ]
        return svg(width, height, "Featured work", "".join(body))
    rows = (len(pinned) + 1) // 2
    height = 86 + rows * 104 + (rows - 1) * 12 + 24
    parts = [
        panel(width, height),
        text(30, 44, "Featured work", size=22, weight=700),
        text(30, 66, "Refreshed nightly from GitHub", size=13, fill=MUTED),
    ]
    tile_w, tile_h, col_gap, row_gap = 560, 104, 20, 12
    for index, repo in enumerate(pinned):
        column, row = index % 2, index // 2
        x = 30 + column * (tile_w + col_gap)
        y = 86 + row * (tile_h + row_gap)
        parts.append(
            f'<rect x="{x}" y="{y}" width="{tile_w}" height="{tile_h}" rx="14" fill="{SURFACE_2}" stroke="{LINE}"/>'
            + text(x + 24, y + 32, clip(repo["name"], 40), size=18, fill=SKY, weight=700)
        )
        for n, line in enumerate(wrap(repo.get("description"), 66, 2)):
            parts.append(text(x + 24, y + 54 + n * 18, line, size=13.5, fill=MUTED))
        language = repo.get("primaryLanguage")
        footer = ""
        if language:
            footer = (
                f'<circle cx="{x + 30}" cy="{y + 86}" r="5" fill="{swatch(language["name"])}"/>'
                + text(x + 42, y + 90, language["name"], size=12, fill=MUTED, cls="m")
            )
        parts.append(
            footer
            + text(x + tile_w - 24, y + 90, f"★ {repo['stargazerCount']}", size=12, fill=MUTED, cls="m", anchor="end")
        )
    return svg(width, height, "Featured work", "".join(parts))


def main():
    OUT.mkdir(exist_ok=True)
    profile = fetch_profile() or empty_profile()
    cards = {
        "hero": hero(),
        "focus": focus(),
        "status": status(),
        "stats": stats(profile),
        "heatmap": heatmap(profile),
        "languages": languages(profile),
        "pinned": featured(profile),
    }
    for name, content in cards.items():
        (OUT / f"{name}.svg").write_text(content, encoding="utf-8")
    print(f"Rendered {len(cards)} cards to {OUT}/")


if __name__ == "__main__":
    main()
