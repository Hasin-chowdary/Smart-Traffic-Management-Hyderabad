"""Vector diagram primitives for the project documentation.

Drawn with reportlab's shapes rather than embedded images so every diagram
stays sharp at any zoom and prints cleanly.

Coordinate origin is bottom-left, as reportlab uses.
"""
from __future__ import annotations

from reportlab.graphics.shapes import (Circle, Drawing, Ellipse, Line, Polygon,
                                       PolyLine, Rect, String)
from reportlab.lib import colors

INK = colors.HexColor("#131820")
BODY = colors.HexColor("#2f3742")
MUTED = colors.HexColor("#5c6674")
RULE = colors.HexColor("#9aa5b3")
AMBER = colors.HexColor("#a04d12")

FILL_PROC = colors.HexColor("#e7edf5")     # internal processing
FILL_EXT = colors.HexColor("#f7e9dc")      # external systems
FILL_STORE = colors.HexColor("#e6f0e9")    # data stores
FILL_UI = colors.HexColor("#eee7f2")       # presentation
WHITE = colors.white

FONT = "Helvetica"
FONT_B = "Helvetica-Bold"


def _wrap(text: str, width_pt: float, size: float) -> list[str]:
    """Greedy wrap using an approximate average glyph width."""
    per_char = size * 0.52
    max_chars = max(6, int(width_pt / per_char))
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def box(d, x, y, w, h, text, fill=FILL_PROC, size=8, bold=False, radius=3,
        stroke=RULE, text_colour=INK):
    d.add(Rect(x, y, w, h, rx=radius, ry=radius, fillColor=fill,
               strokeColor=stroke, strokeWidth=0.7))
    lines = _wrap(text, w - 8, size)
    total = len(lines) * (size + 2.2)
    ty = y + h / 2 + total / 2 - size
    for ln in lines:
        d.add(String(x + w / 2, ty, ln, fontName=FONT_B if bold else FONT,
                     fontSize=size, fillColor=text_colour, textAnchor="middle"))
        ty -= size + 2.2


def label(d, x, y, text, size=7, colour=MUTED, anchor="middle", bold=False):
    d.add(String(x, y, text, fontName=FONT_B if bold else FONT, fontSize=size,
                 fillColor=colour, textAnchor=anchor))


def arrow(d, x1, y1, x2, y2, text=None, size=6.5, dashed=False, colour=RULE,
          head=4.0, text_dx=0, text_dy=3):
    line = Line(x1, y1, x2, y2, strokeColor=colour, strokeWidth=0.8)
    if dashed:
        line.strokeDashArray = [2.5, 2.5]
    d.add(line)

    # Arrowhead, oriented along the segment.
    import math
    ang = math.atan2(y2 - y1, x2 - x1)
    for sign in (1, -1):
        a = ang + sign * math.radians(155)
        d.add(Line(x2, y2, x2 + head * math.cos(a), y2 + head * math.sin(a),
                   strokeColor=colour, strokeWidth=0.8))
    if text:
        d.add(String((x1 + x2) / 2 + text_dx, (y1 + y2) / 2 + text_dy, text,
                     fontName=FONT, fontSize=size, fillColor=MUTED,
                     textAnchor="middle"))


def diamond(d, cx, cy, w, h, text, fill=colors.HexColor("#fdf0e2"), size=7):
    d.add(Polygon([cx, cy + h / 2, cx + w / 2, cy, cx, cy - h / 2, cx - w / 2, cy],
                  fillColor=fill, strokeColor=RULE, strokeWidth=0.7))
    lines = _wrap(text, w - 14, size)
    ty = cy + len(lines) * (size + 1.6) / 2 - size
    for ln in lines:
        d.add(String(cx, ty, ln, fontName=FONT, fontSize=size, fillColor=INK,
                     textAnchor="middle"))
        ty -= size + 1.6


def oval(d, cx, cy, rx, ry, text, fill=FILL_UI, size=7.2):
    d.add(Ellipse(cx, cy, rx, ry, fillColor=fill, strokeColor=RULE, strokeWidth=0.7))
    lines = _wrap(text, rx * 1.75, size)
    ty = cy + len(lines) * (size + 1.6) / 2 - size
    for ln in lines:
        d.add(String(cx, ty, ln, fontName=FONT, fontSize=size, fillColor=INK,
                     textAnchor="middle"))
        ty -= size + 1.6


def actor(d, cx, y, name):
    """UML stick figure with its label underneath."""
    d.add(Circle(cx, y + 30, 5, fillColor=WHITE, strokeColor=BODY, strokeWidth=0.9))
    d.add(Line(cx, y + 25, cx, y + 11, strokeColor=BODY, strokeWidth=0.9))
    d.add(Line(cx - 8, y + 20, cx + 8, y + 20, strokeColor=BODY, strokeWidth=0.9))
    d.add(Line(cx, y + 11, cx - 7, y, strokeColor=BODY, strokeWidth=0.9))
    d.add(Line(cx, y + 11, cx + 7, y, strokeColor=BODY, strokeWidth=0.9))
    for i, ln in enumerate(_wrap(name, 74, 7.2)):
        d.add(String(cx, y - 9 - i * 8.5, ln, fontName=FONT_B, fontSize=7.2,
                     fillColor=INK, textAnchor="middle"))


def entity(d, x, y, w, title, rows, row_h=10.5, head_h=15):
    """ER entity: title bar over an attribute list. Returns its height."""
    h = head_h + len(rows) * row_h
    d.add(Rect(x, y - h + head_h, w, h, fillColor=WHITE, strokeColor=BODY,
               strokeWidth=0.9))
    d.add(Rect(x, y, w, head_h, fillColor=FILL_PROC, strokeColor=BODY,
               strokeWidth=0.9))
    d.add(String(x + w / 2, y + 4.6, title, fontName=FONT_B, fontSize=7.8,
                 fillColor=INK, textAnchor="middle"))
    ty = y - 7.4
    for r in rows:
        underline = r.startswith("*")
        text = r[1:] if underline else r
        d.add(String(x + 5, ty, text, fontName=FONT, fontSize=6.8, fillColor=BODY))
        if underline:
            wpx = len(text) * 3.5
            d.add(Line(x + 5, ty - 1.6, x + 5 + wpx, ty - 1.6,
                       strokeColor=BODY, strokeWidth=0.5))
        ty -= row_h
    return h


def lifeline(d, cx, top, bottom, name, fill=FILL_PROC, w=86, h=17):
    """Sequence-diagram participant box with its dashed lifeline."""
    box(d, cx - w / 2, top - h, w, h, name, fill=fill, size=7.2, bold=True)
    ln = Line(cx, top - h, cx, bottom, strokeColor=RULE, strokeWidth=0.6)
    ln.strokeDashArray = [3, 3]
    d.add(ln)


def activation(d, cx, y_top, y_bottom, w=7):
    d.add(Rect(cx - w / 2, y_bottom, w, y_top - y_bottom, fillColor=FILL_PROC,
               strokeColor=BODY, strokeWidth=0.6))


def rounded(d, cx, cy, w, h, text, fill=FILL_PROC, size=7.4):
    box(d, cx - w / 2, cy - h / 2, w, h, text, fill=fill, size=size, radius=h / 2)


def start_node(d, cx, cy, r=6.5, filled=True):
    d.add(Circle(cx, cy, r, fillColor=INK if filled else WHITE,
                 strokeColor=INK, strokeWidth=1.1))


def end_node(d, cx, cy, r=7.5):
    d.add(Circle(cx, cy, r, fillColor=WHITE, strokeColor=INK, strokeWidth=1.1))
    d.add(Circle(cx, cy, r - 3, fillColor=INK, strokeColor=INK))


def new(width=470, height=300):
    return Drawing(width, height)
