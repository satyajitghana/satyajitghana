"""Draws the small badges at the foot of the profile, so no badge service is needed.

    uv run --with fonttools tools/badges.py path/to/Inter-Variable.ttf
"""
import sys
from pathlib import Path

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent.parent / "assets" / "badges"
BADGES = {"computer-vision": ("Computer vision", "#5fe0a0"), "competitive-programming": ("Competitive programming", "#f3a92c"),
          "c-cpp": ("C and C++", "#6aa5f8"), "python": ("Python", "#ffd45e"), "javascript": ("JavaScript", "#f0dc4e"),
          "haskell": ("Haskell", "#b08cf0"), "university": ("University work", "#f0989f")}
THEMES = {"dark": ("#161d24", "#2f3942", "#dbe3e0"), "light": ("#f4f7f5", "#d3dbd7", "#22302a")}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    font = instantiateVariableFont(TTFont(sys.argv[1]), {"wght": 560})
    glyphs, cmap, k = font.getGlyphSet(), font.getBestCmap(), 13 / font["head"].unitsPerEm
    for slug, (label, accent) in BADGES.items():
        d, x = "", 29.0
        for ch in label:
            g = glyphs[cmap[ord(ch)]]
            pen = SVGPathPen(glyphs, ntos=lambda v: f"{v:.1f}")
            g.draw(TransformPen(pen, (k, 0, 0, -k, x, 19.7)))
            d, x = d + pen.getCommands(), x + g.width * k
        w = round(x + 14)
        for name, (bg, edge, ink) in THEMES.items():
            (OUT / f"{slug}-{name}.svg").write_text(
                f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="30" viewBox="0 0 {w} 30" role="img" aria-label="{label}">'
                f'<rect x=".5" y=".5" width="{w - 1}" height="29" rx="14.5" fill="{bg}" stroke="{edge}"/>'
                f'<circle cx="17" cy="15" r="4" fill="{accent}"/><path fill="{ink}" d="{d}"/></svg>')


main()
