"""Render independent, public-only GitHub profile cards using the official API."""
import datetime as dt
import json
import os
import pathlib
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from html import escape

OWNER = "Autthawigorn"
OUT = pathlib.Path("profile")
COLORS = {
    "Swift": "#F05138", "Dart": "#00B4AB", "JavaScript": "#F1E05A",
    "TypeScript": "#3178C6", "Svelte": "#FF9C52", "Python": "#3572A5", "Dockerfile": "#6F8B9A",
    "HTML": "#E34C26", "CSS": "#563D7C", "Ruby": "#701516",
    "Shell": "#89E051", "Kotlin": "#A97BFF", "C++": "#F34B7D",
    "Objective-C": "#438EFF", "Java": "#B07219", "C": "#555555",
}
THEMES = {
    "light": ("#FFFFFF", "#24292F", "#57606A", "#D0D7DE", "#0969DA"),
    "dark": ("#0D1117", "#E6EDF3", "#8B949E", "#30363D", "#58A6FF"),
}


def api(path, *args):
    return json.loads(subprocess.check_output(
        ["gh", "api", path, *args], text=True, timeout=60))


def repos(owner):
    pages = api(f"users/{owner}/repos?type=owner&per_page=100", "--paginate", "--slurp")
    return [r for page in pages for r in page
            if r.get("private") is False and r.get("visibility", "public") == "public"
            and r["owner"]["login"].casefold() == owner.casefold()]


def search_count(kind, query):
    result = api(f"search/{kind}", "-X", "GET", "-f", f"q={query}", "-f", "per_page=1")
    if result.get("incomplete_results"):
        raise RuntimeError(f"Incomplete public {kind} results; keeping previous cards")
    return result["total_count"]


def collect(owner, today):
    since = (today - dt.timedelta(days=365)).isoformat()
    public = repos(owner)
    own = [r for r in public if not r["fork"]]
    languages = Counter()
    for repo in own:
        if repo["name"].casefold() == owner.casefold():
            continue  # profile generator code is not a product
        result = api(f"repos/{repo['full_name']}/languages")
        languages.update({k: v for k, v in result.items() if isinstance(v, int) and v > 0})
    public_user = api(f"users/{owner}")
    q = f"author:{owner} is:public"
    stats = [
        ("Public repositories", len(public)),
        ("Stars earned", sum(r["stargazers_count"] for r in public)),
        ("Commits · 365 days", search_count("commits", f"{q} committer-date:>={since}")),
        ("Pull requests · 365 days", search_count("issues", f"{q} is:pr created:>={since}")),
        ("Issues · 365 days", search_count("issues", f"{q} is:issue created:>={since}")),
        ("Followers", public_user["followers"]),
    ]
    return stats, sorted(languages.items(), key=lambda p: (-p[1], p[0]))


def txt(x, y, val, fill, size=12, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{fill}" font-size="{size}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(val))}</text>')


def frame(title, subtitle, theme, today, body):
    bg, fg, muted, border, accent = THEMES[theme]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="360" height="222" '
            f'viewBox="0 0 360 222" role="img" aria-label="{escape(title)}">'
            f'<title>{escape(title)}</title>'
            f'<desc>{escape(subtitle)}</desc>'
            f'<rect x=".5" y=".5" width="359" height="221" rx="8" fill="{bg}" stroke="{border}"/>'
            f'<g font-family="Arial,Helvetica,sans-serif">'
            + txt(16, 28, title, fg, 16, 700) + txt(16, 45, subtitle, muted, 10)
            + f'<path d="M16 56H344" stroke="{border}"/>'
            + body + f'<path d="M16 194H344" stroke="{border}"/>'
            + txt(16, 211, f"Updated {today.isoformat()} · GitHub API", muted, 10)
            + '</g></svg>\n')


def stats_card(stats, theme, today):
    _, fg, muted, _, accent = THEMES[theme]
    body = ""
    for i, (label, value) in enumerate(stats):
        x, y = 16 + 172 * (i % 2), 76 + 43 * (i // 2)
        body += txt(x, y, label, muted, 10) + txt(x, y + 21, f"{value:,}", fg, 20, 700)
    return frame("GitHub activity", "Public data only · rolling year where noted", theme, today, body)


def languages_card(items, theme, today):
    _, fg, muted, border, accent = THEMES[theme]
    total = sum(v for _, v in items)
    top = items[:7]
    if len(items) > 7:
        top = top + [("Other", sum(v for _, v in items[7:]))]
    body = ""
    if not total:
        body = txt(16, 96, "No public source languages found.", muted, 12)
    else:
        x = 16
        body += f'<rect x="16" y="68" width="328" height="12" rx="3" fill="{border}"/>'
        for i, (lang, count) in enumerate(top):
            width = 328 * count / total
            color = COLORS.get(lang, ["#A371F7", "#39C5CF", "#DB6D28", "#8B949E"][i % 4])
            body += f'<rect x="{x:.3f}" y="68" width="{width:.3f}" height="12" fill="{color}"/>'
            x += width
            lx, ly = 16 + 172 * (i % 2), 100 + 25 * (i // 2)
            body += f'<circle cx="{lx+4}" cy="{ly-4}" r="4" fill="{color}"/>'
            name = lang if len(lang) <= 17 else lang[:16] + "…"
            body += txt(lx+12, ly, name, fg, 11, 600)
            body += txt(lx+155, ly, f"{100*count/total:.1f}%", muted, 11, anchor="end")
    return frame("Top languages", "Public, owned, non-fork repositories · source bytes", theme, today, body)


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    stats, langs = collect(OWNER, today)
    print(dict(stats))
    print("Public source languages:", langs)
    cards = {}
    for theme in THEMES:
        cards[f"stats-{theme}.svg"] = stats_card(stats, theme, today)
        cards[f"languages-{theme}.svg"] = languages_card(langs, theme, today)
    # Validate every output before writing any. Existing cards remain on API errors.
    for markup in cards.values():
        ET.fromstring(markup)
    OUT.mkdir(exist_ok=True)
    for name, markup in cards.items():
        temp = OUT / (name + ".tmp")
        temp.write_text(markup, encoding="utf-8")
        os.replace(temp, OUT / name)


if __name__ == "__main__":
    main()
