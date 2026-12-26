"""Small SVG drawing kit for the guide.

Every text is measured with a real font before it is written. If a label does
not fit inside its box, drawing fails, so overflow never reaches the reader.
"""
from __future__ import annotations

import html
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

INK, MUTED, LINE, GRID = "#191919", "#5c5c5c", "#8a8a8a", "#e4e4e4"
# name: (fill, stroke)
TONES = {
    "blue": ("#e3eefb", "#257de0"),
    "orange": ("#fdeadf", "#e0601f"),
    "aqua": ("#dcf5ef", "#009a7c"),
    "yellow": ("#fdf1d6", "#c98a00"),
    "violet": ("#e9e4fb", "#6a4ce2"),
    "red": ("#fce3e3", "#d93a3b"),
    "green": ("#ddf1e0", "#008a17"),
    "gray": ("#f2f2f2", "#8a8a8a"),
    "white": ("#ffffff", "#8a8a8a"),
}
# Solid colours for chart marks.
SERIES = {"blue": "#257de0", "orange": "#f47230", "aqua": "#00b894", "gray": "#b9b9b9"}

FONT_DIRS = [
    Path("/System/Library/Fonts/Supplemental"),
    Path("/usr/share/fonts/truetype/liberation"),
    Path("C:/Windows/Fonts"),
]
FONT_FILES = {
    False: ("Arial.ttf", "LiberationSans-Regular.ttf", "arial.ttf"),
    True: ("Arial Bold.ttf", "LiberationSans-Bold.ttf", "arialbd.ttf"),
}


@lru_cache(maxsize=None)
def _font(bold: bool) -> ImageFont.FreeTypeFont:
    for folder in FONT_DIRS:
        for name in FONT_FILES[bold]:
            if (folder / name).exists():
                return ImageFont.truetype(str(folder / name), 100)
    raise SystemExit("No Arial or Liberation Sans font found to measure text")


def width(text: str, size: float, bold: bool = False) -> float:
    return _font(bold).getlength(text) * size / 100


def wrap(text: str, size: float, limit: float, bold: bool = False) -> list[str]:
    lines: list[str] = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            trial = f"{line} {word}".strip()
            if width(trial, size, bold) <= limit or not line:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


class Drawing:
    def __init__(self, name: str, w: int, h: int, desc: str):
        self.name, self.w, self.h, self.desc = name, w, h, desc
        self.parts: list[str] = []

    # --- basic marks -----------------------------------------------------
    def raw(self, svg: str) -> None:
        self.parts.append(svg)

    def rect(self, x, y, w, h, fill, stroke="none", r=0, dash="", sw=1.5):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r}" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>'
        )

    def text(self, x, y, s, size=13, color=INK, bold=False, anchor="middle"):
        tw = width(s, size, bold)
        left = {"middle": x - tw / 2, "start": x, "end": x - tw}[anchor]
        if left < 2 or left + tw > self.w - 2:
            raise ValueError(f"{self.name}: text leaves the canvas: {s!r}")
        weight = ' font-weight="700"' if bold else ""
        self.raw(
            f'<text x="{x:g}" y="{y:g}" font-size="{size:g}" fill="{color}" '
            f'text-anchor="{anchor}"{weight}>{html.escape(s)}</text>'
        )

    def para(self, x, y, s, limit, size=13, color=INK, bold=False, anchor="middle", lead=1.3):
        for i, line in enumerate(wrap(s, size, limit, bold)):
            self.text(x, y + i * size * lead, line, size, color, bold, anchor)

    # --- composed marks --------------------------------------------------
    def box(self, x, y, w, h, title, sub="", tone="blue", size=14, subsize=12, r=8, dash=""):
        fill, stroke = TONES[tone]
        self.rect(x, y, w, h, fill, stroke, r, dash)
        pad = 8
        head = wrap(title, size, w - 2 * pad, True) if title else []
        body = wrap(sub, subsize, w - 2 * pad) if sub else []
        for line in head:
            if width(line, size, True) > w - 2 * pad + 0.5:
                raise ValueError(f"{self.name}: word too wide in box: {line!r}")
        for line in body:
            if width(line, subsize) > w - 2 * pad + 0.5:
                raise ValueError(f"{self.name}: word too wide in box: {line!r}")
        lh, bh, gap = size * 1.25, subsize * 1.3, 4 if head and body else 0
        total = len(head) * lh + gap + len(body) * bh
        if total > h - 6:
            raise ValueError(f"{self.name}: text too tall ({total:.0f}>{h - 6}) in {title!r}")
        cy = y + (h - total) / 2
        for i, line in enumerate(head):
            self.text(x + w / 2, cy + size * 0.95 + i * lh, line, size, INK, True)
        cy += len(head) * lh + gap
        for i, line in enumerate(body):
            self.text(x + w / 2, cy + subsize * 0.95 + i * bh, line, subsize, MUTED)

    def group(self, x, y, w, h, title, tone="gray"):
        """A dashed container with its title in the top left corner."""
        _, stroke = TONES[tone]
        self.rect(x, y, w, h, "#fcfcfc", stroke, 10, "5 4", 1.2)
        self.text(x + 12, y + 19, title, 12.5, INK, True, "start")

    def arrow(self, *points, label="", tone=None, dash="", both=False, lx=None, ly=None, size=12):
        """A poly-line arrow. The label sits on a white plate at (lx, ly)."""
        color = TONES[tone][1] if tone else "#555555"
        d = "M" + " L".join(f"{px:g} {py:g}" for px, py in points)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        start = f' marker-start="url(#h-{color[1:]})"' if both else ""
        self.raw(
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.8"{da}'
            f'{start} marker-end="url(#h-{color[1:]})"/>'
        )
        if label:
            (x1, y1), (x2, y2) = points[0], points[-1]
            cx = lx if lx is not None else (x1 + x2) / 2
            cy = ly if ly is not None else (y1 + y2) / 2
            lines = label.split("\n")
            tw = max(width(s, size) for s in lines)
            th = len(lines) * size * 1.25
            self.rect(cx - tw / 2 - 3, cy - th / 2 - 1, tw + 6, th + 2, "#ffffff", r=3)
            for i, s in enumerate(lines):
                self.text(cx, cy - th / 2 + size * 0.98 + i * size * 1.25, s, size, MUTED)

    def line(self, x1, y1, x2, y2, color=LINE, sw=1.2, dash=""):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        self.raw(
            f'<line x1="{x1:g}" y1="{y1:g}" x2="{x2:g}" y2="{y2:g}" '
            f'stroke="{color}" stroke-width="{sw}"{da}/>'
        )

    def dot(self, x, y, r=5, color=SERIES["blue"]):
        self.raw(f'<circle cx="{x:g}" cy="{y:g}" r="{r}" fill="{color}" stroke="#fff" stroke-width="2"/>')

    # --- output ----------------------------------------------------------
    def save(self, folder: Path) -> None:
        colors = {"#555555", *(s for _, s in TONES.values())}
        body = "\n".join(self.parts)
        heads = "".join(
            f'<marker id="h-{c[1:]}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" '
            f'markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="{c}"/></marker>'
            for c in sorted(colors)
            if f"#h-{c[1:]}" in body
        )
        (folder / f"{self.name}.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" '
            f'width="{self.w}" height="{self.h}" role="img" '
            f'font-family="Arial, Helvetica, \'Liberation Sans\', sans-serif">\n'
            f"<title>{html.escape(self.desc)}</title>\n<defs>{heads}</defs>\n"
            f'<rect width="{self.w}" height="{self.h}" rx="10" fill="#ffffff"/>\n{body}\n</svg>\n',
            encoding="utf-8",
        )
