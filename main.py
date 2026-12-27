#!/usr/bin/env python3
"""REWIND RECORDS — a record shop whose building is a giant cassette tape.

Draws one portrait picture (600x800) of the shopfront to /output/entry.png.
Pure standard library: a small supersampling rasterizer (scanline polygon
fills, circle spans, thick stroked lines, a hand-defined geometric lettering
font) plus a zlib PNG writer, so it runs anywhere Python 3 does.
"""

import math
import os
import random
import struct
import sys
import zlib

W, H = 600, 800          # final picture size (portrait, per the brief)
SS = 3                   # supersampling factor for antialiased edges

# ---------------------------------------------------------------- palette
INK       = (0x23, 0x20, 0x4D)   # deep indigo, lettering / outlines
CREAM     = (0xFF, 0xF3, 0xDD)
SHELL     = (0xFF, 0x5A, 0x3C)   # cassette shell, coral red
SHELL_TOP = (0xFF, 0x7A, 0x52)
SHELL_SIDE= (0xC9, 0x3A, 0x28)
TEAL      = (0x0E, 0x7C, 0x7B)
MUSTARD   = (0xF2, 0xB3, 0x3D)
WINDOW_BG = (0x24, 0x1B, 0x33)   # dark cassette window
TAPE      = (0x4A, 0x2C, 0x20)   # magnetic tape brown
RIBBON    = (0x33, 0x20, 0x2E)
RIBBON_HI = (0x7A, 0x55, 0x6B)
GLASS_TOP = (0xFF, 0xD2, 0x7A)   # warm shop interior
GLASS_BOT = (0xFF, 0x9A, 0x4D)
DOOR      = (0x0B, 0x5E, 0x5D)
BRASS     = (0xF2, 0xB3, 0x3D)
MOON      = (0xFF, 0xE8, 0xC9)
MOON_GROOVE = (0xE8, 0xC9, 0x9A)
SHADOW    = (0x24, 0x17, 0x36)
SPILL     = (0x6E, 0x4A, 0x5E)   # lamplight pooled on the pavement
BULB_HALO = (0xFF, 0xCA, 0x7A)
BULB_CORE = (0xFF, 0xF2, 0xCF)
WOOD      = (0x8A, 0x5A, 0x33)
WOOD_DARK = (0x6B, 0x42, 0x24)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def gradient_at(stops, y):
    """Colour at height y from a list of (y, colour) stops."""
    if y <= stops[0][0]:
        return stops[0][1]
    for (y0, c0), (y1, c1) in zip(stops, stops[1:]):
        if y <= y1:
            return lerp(c0, c1, (y - y0) / (y1 - y0))
    return stops[-1][1]


# ---------------------------------------------------------------- canvas
class Canvas:
    """RGB pixel buffer at supersampled resolution; all coords in final px."""

    def __init__(self):
        self.w, self.h = W * SS, H * SS
        self.buf = bytearray(self.w * self.h * 3)

    def _span(self, y, x0, x1, colour):
        """Fill one supersampled scanline span [x0, x1)."""
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0:
            return
        row = y * self.w * 3
        self.buf[row + x0 * 3: row + x1 * 3] = bytes(colour) * (x1 - x0)

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(round(y0 * SS), round(y1 * SS)):
            self._span(y, round(x0 * SS), round(x1 * SS), colour)

    def vgradient(self, x0, y0, x1, y1, stops):
        for yy in range(round(y0 * SS), round(y1 * SS)):
            colour = gradient_at(stops, yy / SS)
            self._span(yy, round(x0 * SS), round(x1 * SS), colour)

    def poly(self, points, colour):
        """Scanline polygon fill (even-odd)."""
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        y_lo, y_hi = max(0, int(min(ys))), min(self.h - 1, int(max(ys)))
        n = len(pts)
        for y in range(y_lo, y_hi + 1):
            yc = y + 0.5
            nodes = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    nodes.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(y, round(nodes[i]), round(nodes[i + 1]), colour)

    def circle(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        for yy in range(round((cy - ry) * SS), round((cy + ry) * SS) + 1):
            t = (yy / SS - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, round((cx - dx) * SS), round((cx + dx) * SS), colour)

    def ring(self, cx, cy, r, width, colour):
        steps = max(24, int(r * 2))
        outer = [(cx + r * math.cos(2 * math.pi * i / steps),
                  cy + r * math.sin(2 * math.pi * i / steps)) for i in range(steps)]
        inner_r = r - width
        inner = [(cx + inner_r * math.cos(2 * math.pi * i / steps),
                  cy + inner_r * math.sin(2 * math.pi * i / steps))
                 for i in reversed(range(steps))]
        self.poly(outer + inner, colour)

    def rounded_rect(self, x0, y0, x1, y1, r, colour):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
            for i in range(9):
                a = math.radians(a0 + i * 11.25)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.poly(pts, colour)

    def line(self, x0, y0, x1, y1, width, colour):
        """Thick line with round caps."""
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], colour)
        self.circle(x0, y0, width / 2, colour)
        self.circle(x1, y1, width / 2, colour)

    def polyline(self, points, width, colour):
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            self.line(x0, y0, x1, y1, width, colour)

    def outline(self, points, width, colour):
        self.polyline(points + [points[0]], width, colour)

    def downsample(self):
        """Box-filter SS x SS blocks down to the final W x H image."""
        out = bytearray(W * H * 3)
        src, sw = self.buf, self.w * 3
        area = SS * SS
        for y in range(H):
            for x in range(W):
                r = g = b = 0
                base = (y * SS) * sw + x * SS * 3
                for dy in range(SS):
                    row = base + dy * sw
                    for dx in range(SS):
                        i = row + dx * 3
                        r += src[i]
                        g += src[i + 1]
                        b += src[i + 2]
                o = (y * W + x) * 3
                out[o] = r // area
                out[o + 1] = g // area
                out[o + 2] = b // area
        return bytes(out)


# ---------------------------------------------------------------- lettering
# Geometric stroke font on a 4 x 6 grid (y down); each glyph is polylines.
GLYPHS = {
    'A': [[(0, 6), (2, 0), (4, 6)], [(0.9, 4), (3.1, 4)]],
    'B': [[(0, 0), (0, 6)],
          [(0, 0), (2.6, 0), (3.7, 1.2), (3.7, 2.2), (2.6, 3), (0, 3)],
          [(0, 3), (2.9, 3), (3.9, 4.2), (3.9, 5.1), (2.9, 6), (0, 6)]],
    'C': [[(3.9, 1.2), (2.7, 0.1), (1.2, 0.1), (0.1, 1.6), (0.1, 4.4),
           (1.2, 5.9), (2.7, 5.9), (3.9, 4.8)]],
    'D': [[(0, 0), (0, 6)],
          [(0, 0), (2.2, 0), (3.9, 1.8), (3.9, 4.2), (2.2, 6), (0, 6)]],
    'E': [[(3.9, 0), (0, 0), (0, 6), (3.9, 6)], [(0, 3), (3.1, 3)]],
    'F': [[(3.9, 0), (0, 0), (0, 6)], [(0, 3), (3.1, 3)]],
    'G': [[(3.9, 1.2), (2.7, 0.1), (1.2, 0.1), (0.1, 1.6), (0.1, 4.4),
           (1.2, 5.9), (2.9, 5.9), (4, 4.9), (4, 3.5), (2.4, 3.5)]],
    'H': [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    'I': [[(2, 0), (2, 6)], [(0.7, 0), (3.3, 0)], [(0.7, 6), (3.3, 6)]],
    'J': [[(3.7, 0), (3.7, 4.6), (2.5, 6), (0.9, 6), (0.2, 4.8)]],
    'K': [[(0, 0), (0, 6)], [(3.9, 0), (0.3, 3.3)], [(1.3, 2.6), (3.9, 6)]],
    'L': [[(0, 0), (0, 6), (3.9, 6)]],
    'M': [[(0, 6), (0, 0), (2, 3.4), (4, 0), (4, 6)]],
    'N': [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    'O': [[(1.2, 0), (2.8, 0), (4, 1.4), (4, 4.6), (2.8, 6), (1.2, 6),
           (0, 4.6), (0, 1.4), (1.2, 0)]],
    'P': [[(0, 6), (0, 0), (2.9, 0), (4, 1.2), (4, 2.6), (2.9, 3.7), (0, 3.7)]],
    'Q': [[(1.2, 0), (2.8, 0), (4, 1.4), (4, 4.6), (2.8, 6), (1.2, 6),
           (0, 4.6), (0, 1.4), (1.2, 0)], [(2.6, 4.4), (4.2, 6.2)]],
    'R': [[(0, 6), (0, 0), (2.9, 0), (4, 1.2), (4, 2.6), (2.9, 3.7), (0, 3.7)],
          [(2.2, 3.7), (4, 6)]],
    'S': [[(3.9, 1.2), (2.7, 0.1), (1.1, 0.2), (0.2, 1.3), (0.6, 2.6),
           (3.4, 3.6), (3.9, 4.8), (2.8, 5.9), (1.2, 5.9), (0.1, 4.9)]],
    'T': [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    'U': [[(0, 0), (0, 4.4), (1.2, 6), (2.8, 6), (4, 4.4), (4, 0)]],
    'V': [[(0, 0), (2, 6), (4, 0)]],
    'W': [[(0, 0), (1, 6), (2, 2.2), (3, 6), (4, 0)]],
    'X': [[(0, 0), (4, 6)], [(4, 0), (0, 6)]],
    'Y': [[(0, 0), (2, 2.8), (4, 0)], [(2, 2.8), (2, 6)]],
    'Z': [[(0, 0), (4, 0), (0, 6), (4, 6)]],
    '0': [[(1.2, 0), (2.8, 0), (4, 1.4), (4, 4.6), (2.8, 6), (1.2, 6),
           (0, 4.6), (0, 1.4), (1.2, 0)]],
    '1': [[(1.1, 1.3), (2.6, 0), (2.6, 6)], [(0.8, 6), (3.7, 6)]],
    '2': [[(0.4, 1.4), (1.4, 0.1), (2.9, 0.1), (3.9, 1.3), (3.7, 2.8),
           (0.2, 6), (4, 6)]],
    '3': [[(0.4, 1), (1.6, 0), (3, 0.2), (3.8, 1.4), (2.8, 2.9), (1.6, 3)],
          [(2.8, 2.9), (3.9, 4.2), (3.2, 5.8), (1.4, 6), (0.3, 5)]],
    '4': [[(2.8, 6), (2.8, 0), (0, 4.2), (4, 4.2)]],
    '5': [[(3.9, 0), (0.4, 0), (0.2, 2.6), (2.6, 2.4), (3.9, 3.6),
           (3.6, 5.2), (2.2, 6), (0.4, 5.6)]],
    '6': [[(3.6, 1.2), (2.2, 0.1), (0.8, 1), (0.1, 3.4), (0.6, 5.4),
           (2, 6), (3.4, 5.5), (3.9, 4.2), (3, 3.1), (1.2, 3.2), (0.2, 4)]],
    '7': [[(0, 0), (4, 0), (1.6, 6)]],
    '8': [[(1.3, 0), (2.7, 0), (3.7, 1.1), (3.2, 2.6), (2, 3.1), (0.8, 2.6),
           (0.3, 1.1), (1.3, 0)],
          [(0.8, 2.6), (0.2, 4.6), (1.2, 6), (2.8, 6), (3.8, 4.6), (3.2, 2.6)]],
    '9': [[(0.4, 4.8), (1.8, 5.9), (3.2, 5), (3.9, 2.6), (3.4, 0.6),
           (2, 0), (0.6, 0.5), (0.1, 1.8), (1, 2.9), (2.8, 2.8), (3.8, 2)]],
    '&': [[(3.9, 5.9), (1.1, 3.1), (0.4, 1.7), (1.1, 0.2), (2.5, 0.3),
           (2.8, 1.7), (0.7, 4.3), (0.4, 5.6), (1.7, 6), (4, 3.3)]],
    '+': [[(2, 1.2), (2, 4.8)], [(0.4, 3), (3.6, 3)]],
    '.': [[(2, 5.7), (2, 5.9)]],
    ' ': [],
}


def text_width(text, height, tracking):
    scale = height / 6
    return len(text) * 4 * scale + max(0, len(text) - 1) * tracking


def draw_text(cv, text, cx, y_top, height, colour, tracking=None, weight=0.17):
    """Centred lettering; cx is the centre x, y_top the cap top."""
    if tracking is None:
        tracking = height * 0.22
    scale = height / 6
    x = cx - text_width(text, height, tracking) / 2
    width = height * weight
    for ch in text:
        for stroke in GLYPHS.get(ch.upper(), []):
            pts = [(x + gx * scale, y_top + gy * scale) for gx, gy in stroke]
            if len(pts) == 1:
                cv.circle(pts[0][0], pts[0][1], width / 2, colour)
            else:
                cv.polyline(pts, width, colour)
        x += 4 * scale + tracking


# ---------------------------------------------------------------- pieces
def draw_reel(cv, cx, cy, tape_r):
    """One cassette reel: wound tape ring, white spokes, hub."""
    cv.circle(cx, cy, tape_r, TAPE)
    cv.ring(cx, cy, tape_r, 2, (0x66, 0x44, 0x30))
    cv.circle(cx, cy, 26, CREAM)
    for k in range(6):                       # dark windows between spokes
        a = math.radians(k * 60 + 18)
        half = 0.34
        pts = []
        for r, da in ((13, -half), (23, -half * 0.8), (23, half * 0.8), (13, half)):
            pts.append((cx + r * math.cos(a + da), cy + r * math.sin(a + da)))
        cv.poly(pts, WINDOW_BG)
    cv.circle(cx, cy, 11, CREAM)
    cv.circle(cx, cy, 4.5, WINDOW_BG)
    for k in range(6):                       # hub teeth
        a = math.radians(k * 60)
        cv.circle(cx + 8 * math.cos(a), cy + 8 * math.sin(a), 2.2, WINDOW_BG)


def draw_note(cv, x, y, size, colour, tilt=-0.18):
    """A quaver: tilted elliptical head, stem, flag."""
    head = []
    for i in range(18):
        a = 2 * math.pi * i / 18
        px, py = size * 0.52 * math.cos(a), size * 0.38 * math.sin(a)
        head.append((x + px * math.cos(tilt) - py * math.sin(tilt),
                     y + px * math.sin(tilt) + py * math.cos(tilt)))
    cv.poly(head, colour)
    sx = x + size * 0.46
    cv.line(sx, y - size * 0.1, sx, y - size * 1.9, size * 0.16, colour)
    cv.poly([(sx, y - size * 1.9), (sx + size * 0.75, y - size * 1.55),
             (sx + size * 0.7, y - size * 0.95), (sx, y - size * 1.25)], colour)


def bezier(p0, p1, p2, p3, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] +
                    3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] +
                    3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


# ---------------------------------------------------------------- scene
def draw_scene(cv):
    # --- dusk sky
    cv.vgradient(0, 0, W, 648, [(0, (0x15, 0x0F, 0x38)),
                                 (300, (0x3D, 0x25, 0x66)),
                                 (520, (0x8A, 0x3D, 0x6E)),
                                 (648, (0xFF, 0x8A, 0x5C))])
    rng = random.Random(27)
    for _ in range(110):
        x, y = rng.uniform(6, W - 6), rng.uniform(8, 470)
        if math.hypot(x - 452, y - 128) < 100:
            continue
        shade = rng.choice([CREAM, (0xD9, 0xC8, 0xFF), (0xFF, 0xD9, 0xA0)])
        cv.circle(x, y, rng.uniform(0.9, 2.1), shade)

    # --- the moon is a vinyl record
    cv.circle(452, 128, 88, MOON)
    for r in (78, 67, 56):
        cv.ring(452, 128, r, 2.4, MOON_GROOVE)
    cv.circle(452, 128, 31, SHELL)
    cv.ring(452, 128, 31, 2.4, SHELL_SIDE)
    cv.circle(452, 128, 7, (0x2A, 0x1A, 0x56))

    draw_note(cv, 104, 168, 30, CREAM)
    draw_note(cv, 168, 104, 21, (0xFF, 0xD9, 0xA0), tilt=0.12)
    draw_note(cv, 66, 96, 15, (0xD9, 0xC8, 0xFF), tilt=-0.3)

    # --- pavement
    cv.vgradient(0, 648, W, H, [(648, (0x4A, 0x32, 0x60)),
                                 (800, (0x2A, 0x1C, 0x40))])
    cv.rect(0, 648, W, 658, (0x6B, 0x4A, 0x7A))          # curb
    for y in (694, 742):
        cv.rect(0, y, W, y + 3, (0x2C, 0x1F, 0x40))
    for bx in (-140, 20, 160, 300, 440, 580, 740):       # slab joints
        cv.line(bx, 800, 300 + (bx - 300) * 0.18, 650, 3, (0x2C, 0x1F, 0x40))
    cv.poly([(112, 660), (452, 660), (502, 734), (62, 734)], SPILL)
    cv.poly([(150, 662), (414, 662), (452, 716), (112, 716)],
            (0x7D, 0x57, 0x66))
    cv.ellipse(282, 666, 252, 18, SHADOW)

    # --- unspooled tape ribbon: out of the cassette, looping on the
    # pavement, then sweeping up to the door step like a red carpet
    ribbon = (bezier((176, 648), (104, 656), (82, 692), (124, 706)) +
              bezier((124, 706), (180, 722), (238, 706), (268, 682))[1:] +
              bezier((268, 682), (278, 674), (282, 670), (284, 664))[1:])
    cv.polyline([(x, y + 4) for x, y in ribbon], 15, SHADOW)
    cv.polyline(ribbon, 15, RIBBON)
    cv.polyline([(x, y - 3.5) for x, y in ribbon], 4, RIBBON_HI)

    # --- the building: a giant cassette, extruded up-right for depth
    bx0, by0, bx1, by1 = 64, 214, 500, 656
    cv.rounded_rect(bx0 + 24, by0 - 24, bx1 + 24, by1 - 24, 30, SHELL_SIDE)
    cv.poly([(bx0 + 30, by0), (bx0 + 54, by0 - 24), (bx1 + 6, by0 - 24),
             (bx1 - 18, by0)], SHELL_TOP)                 # top face
    cv.rounded_rect(bx0, by0, bx1, by1, 30, SHELL)
    cv.outline([(bx0 + 30, by0), (bx1 - 30, by0)], 3, SHELL_TOP)

    # shell screws
    for sx, sy in ((90, 240), (474, 240), (90, 630), (474, 630)):
        cv.circle(sx, sy, 8, SHELL_SIDE)
        cv.circle(sx, sy, 6.5, (0xE8, 0xD8, 0xC0))
        cv.line(sx - 4, sy, sx + 4, sy, 2.2, SHELL_SIDE)
        cv.line(sx, sy - 4, sx, sy + 4, 2.2, SHELL_SIDE)

    # --- label with the sign
    cv.rounded_rect(94, 244, 470, 486, 18, CREAM)
    for i, colour in enumerate((TEAL, MUSTARD, SHELL)):   # retro stripes
        cv.rect(112 + i * 118, 256, 112 + (i + 1) * 118 - 6, 266, colour)
    draw_text(cv, "REWIND", 282, 282, 66, INK, tracking=12, weight=0.19)
    draw_text(cv, "RECORDS & TAPES", 282, 360, 25, TEAL, tracking=5)

    # reel window: tape wound mostly onto the left reel
    cv.rounded_rect(140, 398, 424, 472, 14, WINDOW_BG)
    cv.rect(212, 418, 352, 452, TAPE)                     # tape between reels
    draw_reel(cv, 212, 435, 34)
    draw_reel(cv, 352, 435, 19)
    cv.outline([(154, 398), (410, 398)], 3, (0x4A, 0x3A, 0x66))

    # cassette's lower trapezoid, drawn around the shopfront
    cv.polyline([(150, 492), (414, 492), (448, 650)], 4, SHELL_SIDE)
    cv.polyline([(150, 492), (116, 650)], 4, SHELL_SIDE)

    # --- shopfront glazing with a warm interior
    cv.rect(100, 516, 464, 656, INK)
    cv.vgradient(108, 524, 456, 656, [(524, GLASS_TOP), (656, GLASS_BOT)])

    # left window: shelves of record sleeves
    for shelf_y in (572, 620):
        cv.rect(116, shelf_y, 232, shelf_y + 5, (0x5E, 0x2F, 0x3E))
        sleeve_colours = [TEAL, SHELL, MUSTARD, (0x7A, 0x4A, 0x9E),
                          (0x2E, 0x8A, 0x57), (0xE8, 0x5A, 0x8A)]
        for i, colour in enumerate(sleeve_colours):
            x = 120 + i * 19
            cv.rect(x, shelf_y - 34, x + 15, shelf_y, colour)
            cv.circle(x + 7.5, shelf_y - 17, 4.5, CREAM)
    # left window counter with a record player on it
    cv.rect(116, 640, 232, 656, (0x5E, 0x2F, 0x3E))
    cv.rect(140, 630, 196, 640, (0x3E, 0x24, 0x33))
    cv.ellipse(166, 630, 24, 5, (0x2A, 0x1E, 0x3E))
    cv.ellipse(166, 630, 8, 2, SHELL)
    cv.line(192, 632, 176, 628, 3, BRASS)
    cv.circle(212, 634, 6, BULB_HALO)                     # counter lamp
    cv.line(212, 640, 212, 652, 3, (0x3E, 0x24, 0x33))

    # right window: a big vinyl on display, hanging lamp, plant
    cv.circle(398, 578, 34, (0x2A, 0x1E, 0x3E))
    cv.ring(398, 578, 27, 2, (0x4A, 0x3A, 0x66))
    cv.circle(398, 578, 12, TEAL)
    cv.circle(398, 578, 3.5, CREAM)
    cv.line(348, 524, 348, 548, 3, INK)
    cv.circle(348, 556, 10, BULB_HALO)
    cv.circle(348, 556, 5, BULB_CORE)
    cv.poly([(424, 656), (452, 656), (446, 626), (430, 626)], TEAL)   # pot
    for dx, dy in ((-12, -34), (0, -44), (12, -34), (-6, -26), (7, -27)):
        cv.line(438, 628, 438 + dx, 628 + dy, 5, (0x2E, 0x8A, 0x57))
        cv.circle(438 + dx, 628 + dy, 6, (0x3E, 0xA8, 0x6B))

    # mullions
    for mx in (100, 232, 324, 456):
        cv.rect(mx, 516, mx + 8, 656, INK)
    cv.rect(100, 516, 464, 524, INK)

    # --- door, centre, with the number in a roundel above it
    cv.rect(240, 524, 324, 656, DOOR)
    cv.rounded_rect(254, 538, 310, 596, 8, GLASS_TOP)
    cv.circle(282, 567, 15, (0x2A, 0x1E, 0x3E))           # vinyl in door glass
    cv.circle(282, 567, 5.5, SHELL)
    cv.rect(254, 612, 310, 620, BRASS)                    # mail slot
    cv.circle(312, 600, 5, BRASS)                         # knob
    cv.rect(240, 640, 324, 656, (0x08, 0x45, 0x44))       # kick plate
    cv.poly([(232, 656), (332, 656), (340, 668), (224, 668)],
            (0x8A, 0x6B, 0x8E))                            # door step

    # string lights sagging across the band above the glazing
    for (x0, x1) in ((78, 282), (282, 486)):
        pts = bezier((x0, 494), (x0 + (x1 - x0) * 0.33, 516),
                     (x0 + (x1 - x0) * 0.66, 516), (x1, 494), steps=48)
        cv.polyline(pts, 2.2, INK)
        for i in range(2, len(pts) - 2, 6):
            bx, by = pts[i]
            cv.circle(bx, by + 6, 7, BULB_HALO)
            cv.circle(bx, by + 6, 3.6, BULB_CORE)

    cv.circle(282, 512, 28, INK)
    cv.circle(282, 512, 24.5, CREAM)
    draw_text(cv, "27", 282, 497, 30, INK, tracking=4, weight=0.2)

    # --- props on the pavement: crate of records, OPEN board
    for i, colour in enumerate([MUSTARD, TEAL, SHELL, (0x7A, 0x4A, 0x9E)]):
        x = 412 + i * 13
        cv.poly([(x, 626), (x + 11, 622), (x + 13, 592), (x + 2, 596)], colour)
    cv.rect(406, 622, 466, 668, WOOD)
    for y in (634, 648):
        cv.rect(406, y, 466, y + 3, WOOD_DARK)
    cv.rect(406, 622, 466, 628, WOOD_DARK)

    cv.poly([(104, 674), (118, 612), (132, 612), (122, 674)], WOOD_DARK)
    cv.poly([(158, 674), (144, 612), (130, 612), (138, 674)], WOOD)
    cv.rounded_rect(104, 612, 158, 664, 5, CREAM)
    cv.outline([(109, 617), (153, 617), (153, 659), (109, 659)], 2.5, INK)
    draw_text(cv, "OPEN", 131, 624, 18, INK, tracking=2.5)
    draw_note(cv, 127, 656, 8, TEAL)


# ---------------------------------------------------------------- output
def write_png(path, pixels):
    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += pixels[y * stride:(y + 1) * stride]
    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main(argv):
    out = argv[1] if len(argv) > 1 else "/output/entry.png"
    cv = Canvas()
    draw_scene(cv)
    size = write_png(out, cv.downsample())
    print(f"wrote {out}: {W}x{H} PNG, {size} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
