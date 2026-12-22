"""Refreshes the "latest writing" cards from ai.satyajit.si. Standard library only.

Writes card-{1..4}-{dark,light}.svg to the folder given as argv[1], and the matching links into README.md.
"""
import base64
import html
import json
import re
import sys
import textwrap
import urllib.request
from datetime import date
from pathlib import Path

SITE = "https://ai.satyajit.si"
RAW = "https://raw.githubusercontent.com/satyajitghana/satyajitghana/output"
README = Path(__file__).resolve().parent.parent / "README.md"
FONT = "Inter,-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
THEMES = {"dark": ("#f0f3f1", "#94a09a", "#2b333b"), "light": ("#15201b", "#5c6963", "#d8dedb")}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def card(a, thumb, ink, dim, edge):
    lines = textwrap.wrap(a["title"], 42)
    if len(lines) > 2:
        lines = [lines[0], textwrap.shorten(" ".join(lines[1:]), 40, placeholder="…")]
    title = "".join(f'<tspan x="1" dy="{0 if i == 0 else 27}">{html.escape(s)}</tspan>' for i, s in enumerate(lines))
    d = date.fromisoformat(a["date"])
    meta = f"{d.day} {d:%B %Y} · {int(a['readingTimeMins'])} min read"
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 332">
<clipPath id="c"><rect x="1" y="1" width="418" height="235" rx="12"/></clipPath>
<image clip-path="url(#c)" x="1" y="1" width="418" height="235" preserveAspectRatio="xMidYMid slice" href="data:image/jpeg;base64,{thumb}"/>
<rect x="1" y="1" width="418" height="235" rx="12" fill="none" stroke="{edge}"/>
<text y="266" fill="{ink}" font-family="{FONT}" font-size="18.5" font-weight="600" letter-spacing="-.2">{title}</text>
<text x="1" y="320" fill="{dim}" font-family="{FONT}" font-size="15">{meta}</text>
</svg>"""


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    arts = [a for a in json.loads(get(f"{SITE}/articles/cards.json")) if a.get("thumb")]
    # Many can share a date, so the highest-scored of the newest come first.
    arts.sort(key=lambda a: (a["date"], a.get("score") or 0), reverse=True)
    links = []
    for i, a in enumerate(arts[:4], 1):
        if not re.fullmatch(r"[a-z0-9-]+", a["slug"]):
            sys.exit(f"unexpected slug: {a['slug']!r}")
        thumb = base64.b64encode(get(a["thumb"])).decode()
        for name, colours in THEMES.items():
            (out / f"card-{i}-{name}.svg").write_text(card(a, thumb, *colours))
        links.append(
            f'<a href="{SITE}/articles/{a["slug"]}"><picture>'
            f'<source media="(prefers-color-scheme: dark)" srcset="{RAW}/card-{i}-dark.svg">'
            f'<img width="49%" src="{RAW}/card-{i}-light.svg" alt="{html.escape(a["title"])}"></picture></a>'
        )
    if len(links) < 4:
        sys.exit("fewer than four articles came back; leaving the page alone")
    text = README.read_text()
    new, n = re.subn(r"(<!-- writing:start -->\n).*?(<!-- writing:end -->)",
                     lambda m: m[1] + "\n".join(links) + "\n" + m[2], text, flags=re.S)
    if n != 1:
        sys.exit("writing markers not found in README.md")
    if new != text:
        README.write_text(new)


main()
