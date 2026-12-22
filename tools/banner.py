"""Draws assets/banner-{dark,light}.svg: a bow-tied cat as a slowly turning point cloud.

    uv run --with numpy --with fonttools tools/banner.py path/to/Inter-Variable.ttf

Points are sorted into depth layers and each layer slides sideways in proportion to its depth, which reads as a turn.
"""
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent.parent / "assets"
W, H = 1200, 460
CX, CY, S = 905, 204, 122  # cat origin and scale
SWAY = 0.19  # sine of the largest turn
rng = np.random.default_rng(4)


def ellipsoid(x, y, c, r):
    q = 1 - ((x - c[0]) / r[0]) ** 2 - ((y - c[1]) / r[1]) ** 2
    return np.where(q > 0, c[2] + r[2] * np.sqrt(np.maximum(q, 0)), -np.inf)


def ear(x, y, s):
    a, b, tip = np.array([s * 0.30, 0.98]), np.array([s * 0.93, 0.62]), np.array([s * 0.84, 1.62])
    d = (b[1] - tip[1]) * (a[0] - tip[0]) + (tip[0] - b[0]) * (a[1] - tip[1])
    l1 = ((b[1] - tip[1]) * (x - tip[0]) + (tip[0] - b[0]) * (y - tip[1])) / d
    l2 = ((tip[1] - a[1]) * (x - tip[0]) + (a[0] - tip[0]) * (y - tip[1])) / d
    l3 = 1 - l1 - l2
    m = np.minimum(np.minimum(l1, l2), l3)
    return np.where(m > 0, 0.02 + 0.22 * (l1 + l2) - 0.5 * np.minimum(m, 0.18), -np.inf), m


def bow(x, y):
    u = np.abs(x)
    half = 0.10 + 0.27 * np.clip((u - 0.10) / 0.56, 0, 1) ** 0.8
    wing = (u > 0.10) & (u < 0.68 - 0.04 * np.cos(9 * (y + 0.86))) & (np.abs(y + 0.86) < half)
    z = np.where(wing, 0.78 + 0.16 * np.sqrt(np.maximum(1 - ((y + 0.86) / half) ** 2, 0)) - 0.10 * u, -np.inf)
    return np.maximum(z, ellipsoid(x, y, (0, -0.86, 0.80), (0.13, 0.14, 0.20)))


def surface(x, y):
    parts = [
        ellipsoid(x, y, (0, 0.38, 0), (1.02, 0.86, 0.80)),
        ellipsoid(x, y, (-0.40, 0.02, 0.10), (0.60, 0.52, 0.66)),
        ellipsoid(x, y, (0.40, 0.02, 0.10), (0.60, 0.52, 0.66)),
        ellipsoid(x, y, (-0.15, 0.06, 0.62), (0.22, 0.17, 0.30)),
        ellipsoid(x, y, (0.15, 0.06, 0.62), (0.22, 0.17, 0.30)),
        ellipsoid(x, y, (0, -2.05, -0.15), (1.08, 1.50, 0.62)),
    ]
    el, ml = ear(x, y, -1)
    er, mr = ear(x, y, 1)
    b = bow(x, y)
    z = np.max(np.stack(parts + [el, er, b]), 0)
    kind = np.full(x.shape, "fur", dtype=object)
    kind[(z == b) & np.isfinite(b)] = "bow"
    inner = ((ml > 0.13) | (mr > 0.13)) & (y > 0.95)
    kind[inner & (kind == "fur")] = "ear"
    for s in (-1, 1):
        r = np.hypot((x - s * 0.40) / 1.08, y - 0.50)
        kind[r < 0.205] = "rim"
        kind[r < 0.180] = "eye"
        kind[np.hypot((x - s * 0.385) / 0.92, y - 0.505) < 0.098] = "pupil"
        kind[np.hypot(x - s * 0.385 + 0.035, y - 0.545) < 0.028] = "glint"
    kind[(np.abs(x) < 0.085 * np.clip((y - 0.14) / 0.10, 0, 1)) & (y > 0.14) & (y < 0.25)] = "nose"
    mouth = (np.abs(y - 0.085 + 0.075 * np.sin(np.clip(np.abs(x) / 0.21, 0, 1) * np.pi)) < 0.013) & (np.abs(x) < 0.21)
    kind[mouth | ((np.abs(x) < 0.011) & (y > 0.08) & (y < 0.15))] = "line"
    return np.where(np.isfinite(z), np.maximum(z, 0.0), z), kind


def cloud():
    np.seterr(invalid="ignore")  # -inf marks a ray that hits nothing
    pts = []
    for y in np.arange(-1.98, 1.66, 0.037):  # scan rows
        n = 128
        x = np.linspace(-1.3, 1.3, n) + rng.uniform(-0.006, 0.006, n)
        yy = np.full(n, y) + rng.uniform(-0.004, 0.004, n)
        z, k = surface(x, yy)
        e = 0.01
        zx = (surface(x + e, yy)[0] - surface(x - e, yy)[0]) / (2 * e)
        zy = (surface(x, yy + e)[0] - surface(x, yy - e)[0]) / (2 * e)
        for i in np.flatnonzero(np.isfinite(z)):
            g = np.array([-zx[i], -zy[i], 1.0])
            g = g / np.linalg.norm(g) if np.all(np.isfinite(g)) else np.array([0, 0, 0.0])
            lit = max(0.0, float(g @ np.array([-0.42, 0.50, 0.757])))
            fade = np.clip((y + 1.98) / 0.75, 0, 1)
            if rng.random() > 0.25 + 0.75 * fade:  # the scan thins out towards the bottom
                continue
            pts.append((x[i], yy[i], z[i], k[i], lit * (0.35 + 0.65 * fade)))
            if k[i] == "bow" and abs(x[i]) > 0.42:  # fur behind the wing tips, uncovered as the cat turns
                back = max(ellipsoid(x[i], yy[i], (0, -2.05, -0.15), (1.08, 1.50, 0.62)), 0.0)
                if (x[i] / 1.08) ** 2 + ((yy[i] + 2.05) / 1.50) ** 2 < 1:
                    pts.append((x[i], yy[i], back, "fur", 0.45))
    for s in (-1, 1):  # whiskers
        for j, (dy, up) in enumerate(((0.08, 0.16), (0.02, 0.0), (-0.04, -0.15))):
            for t in np.linspace(0, 1, 26):
                pts.append((s * (0.36 + 1.02 * t), dy + up * t - 0.10 * t * t, 0.80 - 0.35 * t, "whisker", 1 - t))
    return pts


def text(font, s, x, y, size, track=0.0):
    glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
    k, out = size / font["head"].unitsPerEm, []
    for ch in s:
        g = glyphs[cmap[ord(ch)]]
        pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        g.draw(TransformPen(pen, (k, 0, 0, -k, x, y)))
        out.append(pen.getCommands())
        x += g.width * k + track * size
    return "".join(out)


THEMES = {
    "dark": dict(ink="#f0f3f1", dim="#94a09a", beam="#5fe0a0", fur=["#46505a", "#66727d", "#8d9aa5", "#b7c2ca", "#e4ebef"],
                 bow=["#2c7a55", "#3fa873", "#68d79d"], ear="#c08f93", nose="#e79aa0", line="#2f373d", rim="#1d2328",
                 eye="#f2b441", pupil="#0d1117", glint="#ffffff", whisker="#aeb9c1"),
    "light": dict(ink="#15201b", dim="#5c6963", beam="#1f9d63", fur=["#39434c", "#56626c", "#75828d", "#95a1ab", "#b3bdc5"],
                  bow=["#17633f", "#22895a", "#37ad76"], ear="#c98a90", nose="#d9737c", line="#1c2429", rim="#20282e",
                  eye="#e39a14", pupil="#12181c", glint="#ffffff", whisker="#7b8791"),
}


def draw(name, c, pts, fonts):
    layers = defaultdict(lambda: defaultdict(list))
    for x, y, z, k, lit in pts:
        if k == "fur":
            key = (c["fur"][min(4, int(lit * 5.2))], 2.5)
        elif k == "bow":
            key = (c["bow"][min(2, int(lit * 3.1))], 2.8)
        else:
            key = (c[k], {"eye": 3.3, "pupil": 3.7, "glint": 3.4, "rim": 3.0, "whisker": 1.5, "nose": 3.2}.get(k, 2.6))
        blink = k in ("eye", "pupil", "glint")
        layers[round(z * 9)][(blink, *key)].append((round(CX + x * S, 1), round(CY - y * S + z * 6, 1)))
    body = []
    for lz in sorted(layers):
        plain, eyes = [], []
        for (blink, col, w), ps in layers[lz].items():
            d = "".join(f"M{px:g} {py:g}h0" for px, py in ps)
            (eyes if blink else plain).append(f'<path stroke="{col}" stroke-width="{w}" d="{d}"/>')
        amp = SWAY * lz / 9 * S
        inner = "".join(plain) + (f'<g class="b">{"".join(eyes)}</g>' if eyes else "")
        body.append(f'<g class="s" style="--a:{amp:.1f}px">{inner}</g>')
    bold, reg = fonts
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Satyajit Ghana. AI agents, reality capture and 3D deep learning. Beside it, a cat in a green bow tie drawn as a turning laser scan.">
<style>
.s{{animation:s 5s cubic-bezier(.37,0,.63,1) infinite alternate}}
@keyframes s{{from{{transform:translateX(calc(var(--a)*-1))}}to{{transform:translateX(var(--a))}}}}
.b{{transform-origin:0 {CY - 0.5 * S + 5:.0f}px;animation:b 6.5s linear infinite}}
@keyframes b{{0%,93%,97%,100%{{transform:scaleY(1)}}95%{{transform:scaleY(.06)}}}}
.l{{animation:l 7s cubic-bezier(.45,0,.55,1) infinite alternate}}
@keyframes l{{from{{transform:translateY(0)}}to{{transform:translateY(420px)}}}}
@media (prefers-reduced-motion:reduce){{.s,.b,.l{{animation:none}}.l{{opacity:0}}}}
</style>
<defs><linearGradient id="g"><stop stop-color="{c['beam']}" stop-opacity="0"/><stop offset=".5" stop-color="{c['beam']}" stop-opacity=".75"/><stop offset="1" stop-color="{c['beam']}" stop-opacity="0"/></linearGradient></defs>
<path fill="{c['ink']}" d="{text(bold, 'Satyajit', 24, 180, 116, -0.035)}{text(bold, 'Ghana', 24, 292, 116, -0.035)}"/>
<path fill="{c['dim']}" d="{text(reg, 'AI agents, reality capture', 30, 358, 34, -0.01)}{text(reg, 'and 3D deep learning', 30, 402, 34, -0.01)}"/>
<g fill="none" stroke-linecap="round">{''.join(body)}</g>
<rect class="l" x="700" y="16" width="410" height="1.6" fill="url(#g)"/>
</svg>"""
    (OUT / f"banner-{name}.svg").write_text(svg)
    print(name, len(pts), "points", len(svg) // 1024, "KB")


if __name__ == "__main__":
    mk = lambda w: instantiateVariableFont(TTFont(sys.argv[1]), {"wght": w})
    fonts, pts = (mk(650), mk(420)), cloud()
    for name, theme in THEMES.items():
        draw(name, theme, pts, fonts)
