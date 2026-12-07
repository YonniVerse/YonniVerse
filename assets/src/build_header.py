"""Builds assets/header-dark.svg and assets/header-light.svg.

Text is converted to outlines so the header looks the same on every OS:
GitHub serves README images through a proxy that cannot load web fonts.

Requires: pip install fonttools uharfbuzz
Fonts: Inter Display and JetBrains Mono (paths below, Debian packages
fonts-inter and fonts-jetbrains-mono).

Run from the repo root: python assets/src/build_header.py
"""

from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

INTER = "/usr/share/fonts/opentype/inter/InterDisplay-Medium.otf"
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Regular.ttf"

W, H = 1200, 400

# Antsiranana, Madagascar
LAT, LON = 12.28, 49.29  # degrees south, degrees east

# Map window drawn on the right side of the header.
MAP_X0, MAP_X1 = 800, 1140
MAP_Y0, MAP_Y1 = 70, 330
LON0, LON1 = 49.0, 49.6
LAT0, LAT1 = 12.0, 12.45

THEMES = {
    "dark": {
        "ink": "#e6edf3",
        "muted": "#7d8590",
        "line": "#30363d",
        "faint": "#21262d",
        "accent": "#ff6b3d",
    },
    "light": {
        "ink": "#1f2328",
        "muted": "#656d76",
        "line": "#d0d7de",
        "faint": "#eaeef2",
        "accent": "#d9481c",
    },
}


class Font:
    def __init__(self, path):
        self.tt = TTFont(path)
        self.glyphs = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.upm = self.tt["head"].unitsPerEm
        blob = hb.Blob.from_file_path(path)
        self.hb_font = hb.Font(hb.Face(blob))

    def shape(self, text, tracking=0.0):
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, {"kern": True, "liga": False, "calt": False})
        out, x = [], 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            out.append((self.order[info.codepoint], x + pos.x_offset))
            x += pos.x_advance + tracking * self.upm
        return out, x

    def path(self, text, x, y, size, tracking=0.0, anchor="start"):
        scale = size / self.upm
        glyphs, width = self.shape(text, tracking)
        width -= tracking * self.upm
        if anchor == "end":
            x -= width * scale
        pen = SVGPathPen(self.glyphs, ntos=lambda v: f"{v:.1f}".rstrip("0").rstrip("."))
        for name, gx in glyphs:
            t = TransformPen(pen, (scale, 0, 0, -scale, x + gx * scale, y))
            self.glyphs[name].draw(t)
        return pen.getCommands()


def to_xy(lat, lon):
    x = MAP_X0 + (lon - LON0) / (LON1 - LON0) * (MAP_X1 - MAP_X0)
    y = MAP_Y0 + (lat - LAT0) / (LAT1 - LAT0) * (MAP_Y1 - MAP_Y0)
    return round(x, 1), round(y, 1)


def build(theme, inter, mono):
    c = THEMES[theme]
    parts = []

    # Name and role, left column.
    parts.append(f'<path fill="{c["ink"]}" d="{inter.path("Yonni Tinogny", 2, 200, 84, tracking=-0.02)}"/>')
    parts.append(f'<rect x="6" y="236" width="56" height="2" fill="{c["accent"]}"/>')
    parts.append(f'<path fill="{c["muted"]}" d="{mono.path("Full-stack / AI, data & machine learning", 6, 288, 20)}"/>')

    # Graticule: a line every 0.05 degree, a stronger one every 0.25.
    lines = []
    steps = 12
    for i in range(steps + 1):
        lon = LON0 + i * (LON1 - LON0) / steps
        x, _ = to_xy(LAT0, lon)
        major = abs((lon * 4) - round(lon * 4)) < 1e-6
        lines.append((x, MAP_Y0, x, MAP_Y1, major))
    steps = 9
    for i in range(steps + 1):
        lat = LAT0 + i * (LAT1 - LAT0) / steps
        _, y = to_xy(lat, LON0)
        major = abs((lat * 4) - round(lat * 4)) < 1e-6
        lines.append((MAP_X0, y, MAP_X1, y, major))
    # The grid fades out toward its edges and leaves room for the label.
    px, py = to_xy(LAT, LON)
    cx, cy = (MAP_X0 + MAP_X1) / 2, (MAP_Y0 + MAP_Y1) / 2
    parts.append(
        "<defs>"
        f'<radialGradient id="fade" cx="{px}" cy="{py}" r="250" gradientUnits="userSpaceOnUse">'
        '<stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#fff"/>'
        '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>'
        f'<mask id="grid"><rect width="{W}" height="{H}" fill="url(#fade)"/>'
        f'<rect x="{px + 8}" y="{py - 26}" width="150" height="50" rx="4" fill="#000"/></mask>'
        "</defs>"
    )
    grid = []
    for x1, y1, x2, y2, major in lines:
        stroke = c["line"] if major else c["faint"]
        grid.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}"/>')
    parts.append(f'<g mask="url(#grid)" stroke-width="1" shape-rendering="crispEdges">{"".join(grid)}</g>')

    # Axis labels on the major lines.
    for lon, label in ((49.0, "49°00′E"), (49.25, "49°15′E"), (49.5, "49°30′E")):
        x, _ = to_xy(LAT0, lon)
        parts.append(f'<path fill="{c["muted"]}" d="{mono.path(label, x + 6, MAP_Y1 + 24, 12)}"/>')
    for lat, label in ((12.0, "12°00′S"), (12.25, "12°15′S")):
        _, y = to_xy(lat, LON0)
        parts.append(f'<path fill="{c["muted"]}" d="{mono.path(label, MAP_X0 - 12, y + 4, 12, anchor="end")}"/>')

    # The point itself.
    parts.append(f'<circle class="ring" cx="{px}" cy="{py}" r="6" fill="none" stroke="{c["accent"]}" stroke-width="1.5"/>')
    parts.append(f'<circle cx="{px}" cy="{py}" r="5" fill="{c["accent"]}"/>')
    parts.append(f'<path fill="{c["ink"]}" d="{mono.path("Antsiranana", px + 16, py - 6, 15)}"/>')
    parts.append(f'<path fill="{c["muted"]}" d="{mono.path("12.28°S 49.29°E", px + 16, py + 16, 13)}"/>')

    style = (
        "<style>"
        ".ring{transform-box:fill-box;transform-origin:center;"
        "animation:ring 3.2s cubic-bezier(.22,1,.36,1) infinite}"
        "@keyframes ring{0%{transform:scale(1);opacity:.9}100%{transform:scale(4.5);opacity:0}}"
        "@media (prefers-reduced-motion:reduce){.ring{animation:none;opacity:0}}"
        "</style>"
    )
    title = "<title>Yonni Tinogny, full-stack, AI, data and machine learning, Antsiranana, Madagascar</title>"
    body = "".join(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" role="img">{title}{style}{body}</svg>\n'
    )


def main():
    inter, mono = Font(INTER), Font(MONO)
    out = Path(__file__).resolve().parent.parent
    for theme in THEMES:
        (out / f"header-{theme}.svg").write_text(build(theme, inter, mono), encoding="utf-8")


if __name__ == "__main__":
    main()
