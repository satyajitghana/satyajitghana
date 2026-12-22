"""Draws assets/banner-{dark,light}.svg: a bow-tied cat as a turning laser scan.

    uv run --with numpy --with fonttools --with contourpy tools/banner.py path/to/Inter-Variable.ttf

The cat is a signed distance field, sliced at even heights the way a spinning scanner sees it. The turn is real 3D, done
with CSS alone: for points sharing a depth z, a yaw is one affine transform, so each depth gets a group that slides by
z*tan(yaw) inside a parent that applies the shared part of the matrix. Points that the turn hides or reveals fade in time.
"""
import sys
from collections import defaultdict
from math import cos, radians, sin, tan
from pathlib import Path

import numpy as np
from contourpy import contour_generator
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent.parent / "assets"
W, H = 1200, 460
CX, CY, S = 890, 214, 121
PITCH = radians(15)
YAW = {"head": radians(24), "body": radians(9)}
ROW, ARC, ZSTEP = 0.0375, 0.030, 0.05
rng = np.random.default_rng(7)


# --- the cat -------------------------------------------------------------------------------------------------------
def ball(p, c, r):
    q = (p - np.array(c)) / np.array(r)
    k0 = np.linalg.norm(q, axis=-1)
    k1 = np.linalg.norm(q / np.array(r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-9)


def join(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def cut(a, b, k):
    return -join(-a, b, k)


def ear(p, s, scale=1.0, dz=0.0):
    t = np.clip((p[..., 1] - 0.86) / 0.80, -0.3, 1.0)
    cx, cz = s * (0.57 + 0.20 * t), -0.04 + 0.05 * t + dz
    w = scale * (0.40 * (1 - np.clip(t, 0, 1) ** 1.35) + 0.015)
    th = scale * (0.20 * (1 - np.clip(t, 0, 1)) + 0.015)
    k = np.sqrt(((p[..., 0] - cx) / w) ** 2 + ((p[..., 2] - cz) / th) ** 2)
    return np.maximum(np.maximum((k - 1) * np.minimum(w, th), p[..., 1] - 1.66), 0.72 - p[..., 1])


def head(p):
    d = ball(p, (0, 0.40, -0.02), (1.0, 0.80, 0.84))
    for s in (-1, 1):
        d = join(d, ball(p, (s * 0.45, 0.06, 0.20), (0.56, 0.47, 0.54)), 0.22)
        d = join(d, ball(p, (s * 0.15, 0.07, 0.80), (0.21, 0.165, 0.19)), 0.10)
        d = cut(d, ball(p, (s * 0.40, 0.47, 0.99), (0.25, 0.23, 0.24)), 0.12)
        d = join(d, cut(ear(p, s), ear(p, s, 0.74, 0.13), 0.03), 0.10)
    d = join(d, ball(p, (0, 0.27, 0.80), (0.12, 0.22, 0.14)), 0.12)
    return join(d, ball(p, (0, -0.13, 0.66), (0.22, 0.15, 0.20)), 0.12)


def torso(p):
    d = ball(p, (0, -0.72, -0.10), (0.64, 0.60, 0.52))
    d = join(d, ball(p, (0, -1.72, 0.02), (0.86, 1.05, 0.76)), 0.35)
    for s in (-1, 1):
        d = join(d, ball(p, (s * 0.55, -2.0, 0.05), (0.52, 0.95, 0.58)), 0.25)
    return d


def bow(p):
    x, y, z = np.abs(p[..., 0]), p[..., 1] + 0.80, p[..., 2]
    t = np.clip((x - 0.06) / 0.62, 0, 1)
    hh = 0.07 + 0.30 * t**0.95
    zz = 0.70 - 0.30 * t**1.6 + 0.035 * np.sin(y / hh * 5.5) * (1 - 0.5 * t)
    k = ((y / hh) ** 4 + ((z - zz) / (0.085 + 0.04 * t)) ** 4) ** 0.25
    wing = np.maximum((k - 1) * 0.085, x - 0.74 + 0.07 * np.cos(y * 9))
    return np.minimum(wing, ball(p, (0, -0.80, 0.74), (0.125, 0.145, 0.13)))


def normal(f, p, e=0.012):
    g = np.stack([f(p + e * a) - f(p - e * a) for a in np.eye(3)], -1)
    return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)


def scan(f, y0, y1):
    """Points along the outline of the solid at each scan height, evenly spaced."""
    ax = np.linspace(-1.45, 1.45, 200)
    X, Z = np.meshgrid(ax, ax)
    rows = []
    for y in np.arange(y0, y1, ROW):
        P = np.stack([X, np.full_like(X, y), Z], -1)
        for line in contour_generator(ax, ax, f(P)).lines(0.0):
            s = np.r_[0, np.cumsum(np.hypot(*np.diff(line, axis=0).T))]
            if s[-1] < 0.05:
                continue
            u = np.arange(rng.random() * ARC, s[-1], ARC)
            u = u + rng.normal(0, 0.2 * ARC, len(u))
            x, z = np.interp(u, s, line[:, 0]), np.interp(u, s, line[:, 1])
            rows.append(np.stack([x, y + rng.normal(0, 0.0028, len(u)), z, np.full(len(u), round((1.7 - y) / ROW))], -1))
    return np.concatenate(rows)


def visible(p, n, solids, yaw):
    """Is each point in view when the model is turned by yaw? March from the point towards the camera."""
    v = np.array([-sin(yaw) * cos(PITCH), sin(PITCH), cos(yaw) * cos(PITCH)])
    ok = n @ v > 0.06
    for t in np.linspace(0.06, 2.0, 40):
        q = p + n * 0.02 + v * t
        for f in solids:
            ok &= f(q) > -0.004
    return ok


# --- drawing -------------------------------------------------------------------------------------------------------
def ramp(stops, n):
    c = np.array([[int(s[i:i + 2], 16) for i in (1, 3, 5)] for s in stops], float)
    x = np.linspace(0, len(stops) - 1, n)
    return ["#%02x%02x%02x" % tuple(int(round(np.interp(v, range(len(stops)), c[:, k]))) for k in range(3)) for v in x]


THEMES = {
    "dark": dict(ink="#f0f3f1", dim="#94a09a", beam="#7dffbd", glow=".16",
                 fur=ramp(["#232c36", "#4b5966", "#8495a3", "#c3ced6", "#ffffff"], 11), rim="#58c9a0",
                 bow=ramp(["#0f4a31", "#23895c", "#4fcf90", "#b4f7d3"], 8), ear=ramp(["#5a3a42", "#b77c83", "#f0b9bb"], 5),
                 nose="#f0989f", line="#141a21", mouth="#05070a", iris=("#ffe28a", "#f3a92c", "#8a4a08"), pupil="#07090c", whisker="#cfd8de"),
    "light": dict(ink="#15201b", dim="#5c6963", beam="#0fae67", glow=".10",
                  fur=ramp(["#12181d", "#34404a", "#5b6974", "#82909b", "#a5b1ba"], 11), rim="#3b8f73",
                  bow=ramp(["#0b3a26", "#176b46", "#27955f", "#55c38c"], 8), ear=ramp(["#8c565e", "#cf8a90", "#eab0b2"], 5),
                  nose="#dd7680", line="#10161a", mouth="#10161a", iris=("#ffd873", "#ee9f1f", "#8a4a08"), pupil="#0a0d10", whisker="#6d7a84"),
}


def mix(a, b, t):
    v = [round(int(a[i:i + 2], 16) * (1 - t) + int(b[i:i + 2], 16) * t) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(v)


def shade(p, n, solids):
    unit = lambda *v: np.array(v) / np.linalg.norm(v)
    key = np.clip(n @ unit(-0.55, 0.62, 0.62), 0, 1)
    fill = np.clip(n @ unit(0.5, 0.1, 0.8), 0, 1)
    near = np.clip(np.min([f(p + n * 0.22) for f in solids], 0) / 0.22, 0, 1)  # corners under the chin and bow go dark
    lit = (0.10 + 0.78 * key**1.15 + 0.20 * fill) * (0.35 + 0.65 * near)
    rim = np.clip(n @ unit(0.95, 0.15, -0.12), 0, 1) ** 2.6 * near * np.clip((p[:, 0] - 0.3) / 0.3, 0, 1)
    muzzle = np.exp(-((p[:, 0] / 0.34) ** 2 + ((p[:, 1] - 0.06) / 0.20) ** 2)) * (p[:, 2] > 0.6)
    lit = lit + 0.22 * muzzle
    return np.clip(lit + rng.normal(0, 0.035, len(p)), 0, 1), rim


def model():
    solids = [head, torso, bow]
    out = []
    for part, f, y0, y1, kind in (("body", torso, -2.02, -0.30, "fur"), ("body", bow, -1.2, -0.4, "bow"), ("head", head, -0.45, 1.66, "fur")):
        q = scan(f, y0, y1)
        p, row = q[:, :3], q[:, 3].astype(int)
        n = normal(f, p)
        seen = np.stack([visible(p, n, solids, a) for a in (-YAW[part], 0, YAW[part])], -1)
        lit, rim = shade(p, n, solids)
        for i in np.flatnonzero(seen.any(1)):
            x, y, z = p[i]
            fade = float(np.clip((y + 2.02) / 0.85, 0, 1)) if part == "body" else 1.0
            if rng.random() > 0.12 + 0.88 * fade**0.8:  # the scan thins out towards the bottom
                continue
            k = kind
            if part == "head":
                if z > 0.5 and np.hypot(abs(x) - 0.40, y - 0.475) < 0.205:
                    continue  # the eyes are drawn on their own
                if z > 0.8 and abs(x) < 0.075 and 0.17 < y < 0.26:
                    continue  # and so is the nose
                if y > 0.98 and n[i][2] > 0.1 and min(float(ear(p[i], s, 0.80, 0.13)) for s in (-1, 1)) < 0:
                    k = "ear"
            out.append(dict(part=part, x=x, y=y, z=z, k=k, lit=lit[i] * (0.5 + 0.5 * fade), rim=rim[i] * fade,
                            seen=tuple(bool(v) for v in seen[i]), row=int(row[i])))
    return out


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


def at(x, y, z):  # the depth term of the pitch is baked in here; the rest is in the parent matrix
    return round(float(x * S), 1), round(float(-(y - z * tan(PITCH)) * S), 1)


def iris(r):
    d = ""
    for a in np.linspace(0, 2 * np.pi, 30, endpoint=False):
        a += rng.uniform(-0.05, 0.05)
        i, o = r * rng.uniform(0.5, 0.62), r * rng.uniform(0.78, 0.9)
        d += f"M{i * cos(a):.1f} {i * sin(a):.1f}L{o * cos(a):.1f} {o * sin(a):.1f}"
    return d


def face(c):
    """Eyes, nose and mouth, as (depth, svg)."""
    r, eyes = 0.196 * S, ""
    for s in (-1, 1):
        x, y = at(s * 0.40, 0.475, 0.80)
        eyes += f"""<g transform="translate({x} {y})"><g class="b"><ellipse rx="{r * 1.08:.1f}" ry="{r * 1.06:.1f}" fill="{c['line']}"/>
<circle r="{r * .93:.1f}" fill="url(#i)"/><path d="{iris(r)}" stroke="{c['iris'][2]}" stroke-width=".7" stroke-opacity=".5"/>
<ellipse class="p" rx="{r * .43:.1f}" ry="{r * .54:.1f}" fill="{c['pupil']}"/>
<ellipse cy="{-r * .62:.1f}" rx="{r * .82:.1f}" ry="{r * .40:.1f}" fill="{c['pupil']}" fill-opacity=".22"/>
<circle cx="{-r * .30:.1f}" cy="{-r * .36:.1f}" r="{r * .19:.1f}" fill="#fff"/><circle cx="{r * .30:.1f}" cy="{r * .36:.1f}" r="{r * .09:.1f}" fill="#fff" fill-opacity=".7"/></g></g>"""
    x, y = at(0, 0.215, 0.98)
    u = 0.082 * S
    nose = (f'<path fill="{c["nose"]}" d="M{x - u:.1f} {y - u * .45:.1f}q{u:.1f} {-u * .5:.1f} {2 * u:.1f} 0'
            f'q{u * .1:.1f} {u * .75:.1f} {-u:.1f} {u * 1.2:.1f}q{-u * 1.1:.1f} {-u * .45:.1f} {-u:.1f} {-u * 1.2:.1f}z"/>')
    x, y = at(0, 0.14, 0.96)
    m = 0.15 * S
    d = "".join(f"M{x} {y + m * .42:.1f}q{s * m * .35:.1f} {m * .5:.1f} {s * m:.1f} {m * .18:.1f}" for s in (-1, 1))
    return [(0.80, eyes), (0.98, nose), (0.96, f'<path stroke="{c["mouth"]}" stroke-width="2.6" d="M{x} {y:.1f}v{m * .42:.1f}{d}"/>')]


def dots(ps):
    """One round dot per point. Relative moves keep the file small."""
    d, px, py = "", 0.0, 0.0
    for i, (x, y) in enumerate(ps):
        dx, dy = round(x - px, 1), round(y - py, 1)
        d += f"{'M' if i == 0 else 'm'}{dx:g} {dy:g}h0"
        px, py = px + dx, py + dy
    return d


# Which of (turned left, straight on, turned right) a point is seen in, to the class that fades it.
FADES = {(True, True, True): "", (False, True, True): "l0", (True, True, False): "r0", (True, False, False): "l1",
         (False, False, True): "r1", (False, True, False): "", (True, False, True): ""}


def draw(name, c, pts, fonts):
    parts = {}
    for part in ("body", "head"):
        layers, beams = defaultdict(lambda: defaultdict(list)), defaultdict(lambda: defaultdict(list))
        for q in (q for q in pts if q["part"] == part):
            iz, tone = round(q["z"] / ZSTEP), c[q["k"]]
            col = tone[min(len(tone) - 1, int(q["lit"] * len(tone)))]
            if q["k"] == "fur" and q["rim"] > 0.12:
                col = mix(col, c["rim"], min(4, int(q["rim"] * 6)) / 4)
            w = {"fur": 2.35, "bow": 2.6, "ear": 2.2}[q["k"]] + round(q["lit"] * 2) * 0.2
            xy = at(q["x"], q["y"], q["z"])
            layers[iz][(FADES[q["seen"]], col, round(w, 2))].append(xy)
            if q["row"] % 3 == 0 and q["seen"][1]:
                beams[iz][q["row"]].append(xy)
        art = defaultdict(str)
        if part == "head":
            for z, svg in face(c):
                art[round(z / ZSTEP)] += svg
            for s in (-1, 1):
                for up in (0.20, 0.02, -0.15):
                    for t in np.linspace(0, 1, 34):
                        z = 0.86 - 0.42 * t
                        xy = at(s * (0.30 + 1.05 * t), 0.06 + up * t + 0.10 * t * (1 - t) - 0.05 * t * t, z)
                        layers[round(z / ZSTEP)][("", c["whisker"], round(1.7 - 1.0 * t, 1))].append(xy)
        body = []
        for iz in sorted(set(layers) | set(art)):
            by_fade = defaultdict(str)
            for (fade, col, w), ps in sorted(layers[iz].items()):
                by_fade[fade] += f'<path stroke="{col}" stroke-width="{w:g}" d="{dots(ps)}"/>'
            inner = "".join(f'<g class="{k}">{v}</g>' if k else v for k, v in by_fade.items())
            inner += "".join(f'<path class="k" style="animation-delay:{r * 0.034 - 7:.2f}s" d="{dots(ps)}"/>' for r, ps in sorted(beams[iz].items()))
            body.append(f'<g class="z" style="--a:{iz * ZSTEP * tan(YAW[part]) * S:.1f}px">{inner}{art[iz]}</g>')
        parts[part] = "".join(body)
    m = lambda a: f"matrix({cos(a):.4f},{sin(a) * sin(PITCH):.4f},0,{cos(PITCH):.4f},0,0)"
    turn = "".join(f"@keyframes {n}{{0%{{transform:{m(-a)};animation-timing-function:cubic-bezier(.36,0,.68,.5)}}"
                   f"50%{{transform:{m(0)};animation-timing-function:cubic-bezier(.32,.5,.64,1)}}100%{{transform:{m(a)}}}}}"
                   for n, a in (("hd", YAW["head"]), ("bd", YAW["body"])))
    bold, reg = fonts
    ease = "6s cubic-bezier(.37,0,.63,1) infinite alternate"
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" aria-label="Satyajit Ghana. Machines that see &amp; think. Beside it, a cat in a green bow tie drawn as a turning laser scan.">
<style>
.z{{animation:z {ease}}}@keyframes z{{from{{transform:translateX(calc(var(--a)*-1))}}to{{transform:translateX(var(--a))}}}}
.hd,.bd{{transform:{m(0)};animation:hd 6s infinite alternate}}.bd{{animation-name:bd}}{turn}
.l0,.l1,.r0,.r1{{animation:l0 {ease}}}.l1{{opacity:0;animation-name:l1}}.r0{{animation-name:r0}}.r1{{opacity:0;animation-name:r1}}
@keyframes l0{{0%,15%{{opacity:0}}45%,100%{{opacity:1}}}}@keyframes r0{{0%,55%{{opacity:1}}85%,100%{{opacity:0}}}}
@keyframes l1{{0%,15%{{opacity:1}}45%,100%{{opacity:0}}}}@keyframes r1{{0%,55%{{opacity:0}}85%,100%{{opacity:1}}}}
.k{{stroke:{c['beam']};stroke-width:2.9;opacity:0;animation:k 7s linear infinite}}@keyframes k{{0%{{opacity:0}}1%{{opacity:1}}9%,100%{{opacity:0}}}}
.b{{animation:b 6.8s linear infinite}}@keyframes b{{0%,92.5%,96.5%,100%{{transform:scaleY(1)}}94.5%{{transform:scaleY(.05)}}}}
.p{{animation:p {ease}}}@keyframes p{{from{{transform:translateX(-2.6px)}}to{{transform:translateX(2.6px)}}}}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}}}
</style>
<defs><radialGradient id="i"><stop offset=".3" stop-color="{c['iris'][0]}"/><stop offset=".72" stop-color="{c['iris'][1]}"/><stop offset="1" stop-color="{c['iris'][2]}"/></radialGradient>
<radialGradient id="g"><stop stop-color="{c['rim']}" stop-opacity="{c['glow']}"/><stop offset="1" stop-color="{c['rim']}" stop-opacity="0"/></radialGradient></defs>
<path fill="{c['ink']}" d="{text(bold, 'Satyajit', 24, 180, 116, -0.035)}{text(bold, 'Ghana', 24, 292, 116, -0.035)}"/>
<path fill="{c['dim']}" d="{text(reg, 'Machines that', 30, 358, 34, -0.01)}{text(reg, 'see & think', 30, 402, 34, -0.01)}"/>
<ellipse cx="{CX}" cy="{CY + 10}" rx="290" ry="225" fill="url(#g)"/>
<g transform="translate({CX} {CY})" fill="none" stroke-linecap="round"><g class="bd">{parts['body']}</g><g class="hd">{parts['head']}</g></g>
</svg>"""
    (OUT / f"banner-{name}.svg").write_text(svg)
    print(name, len(pts), "points", len(svg) // 1024, "KB")


if __name__ == "__main__":
    mk = lambda w: instantiateVariableFont(TTFont(sys.argv[1]), {"wght": w})
    fonts, pts = (mk(650), mk(420)), model()
    for name, theme in THEMES.items():
        draw(name, theme, pts, fonts)
