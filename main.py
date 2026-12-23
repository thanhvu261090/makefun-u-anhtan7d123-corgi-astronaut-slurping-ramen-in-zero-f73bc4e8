#!/usr/bin/env python3
"""Corgi astronaut slurping ramen in zero gravity.

Pure-stdlib procedural illustration: a tiny anti-aliased rasteriser
(ellipses, capsules, polygons) draws the scene, then a hand-rolled
PNG encoder (zlib + struct) writes entry.png.
"""
import math
import os
import struct
import zlib

W = H = 1024


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, color, a):
        if a <= 0 or x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        if a > 1:
            a = 1.0
        i = (y * self.w + x) * 3
        r, g, b = color
        self.px[i] = clamp(self.px[i] * (1 - a) + r * a)
        self.px[i + 1] = clamp(self.px[i + 1] * (1 - a) + g * a)
        self.px[i + 2] = clamp(self.px[i + 2] * (1 - a) + b * a)

    def gradient(self, top, bottom):
        for y in range(self.h):
            t = y / (self.h - 1)
            c = tuple(top[i] + (bottom[i] - top[i]) * t for i in range(3))
            row = bytes(clamp(v) for v in c) * self.w
            self.px[y * self.w * 3:(y + 1) * self.w * 3] = row

    def ellipse(self, cx, cy, rx, ry, color, a=1.0, rot=0.0, clip=None):
        cosr, sinr = math.cos(rot), math.sin(rot)
        ext = max(rx, ry) + 2
        for y in range(int(cy - ext), int(cy + ext) + 1):
            for x in range(int(cx - ext), int(cx + ext) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * cosr + dy * sinr) / rx
                v = (-dx * sinr + dy * cosr) / ry
                d = math.sqrt(u * u + v * v)
                edge = min(rx, ry)
                cover = 0.5 + (1.0 - d) * edge
                if cover > 0:
                    if clip and not clip(x, y):
                        continue
                    self.blend(x, y, color, a * min(1.0, cover))

    def circle(self, cx, cy, r, color, a=1.0, clip=None):
        self.ellipse(cx, cy, r, r, color, a, clip=clip)

    def ring(self, cx, cy, r, width, color, a=1.0):
        ext = r + width
        for y in range(int(cy - ext), int(cy + ext) + 1):
            for x in range(int(cx - ext), int(cx + ext) + 1):
                d = abs(math.hypot(x - cx, y - cy) - r)
                cover = 0.5 + width / 2 - d
                if cover > 0:
                    self.blend(x, y, color, a * min(1.0, cover))

    def arc(self, cx, cy, r, width, start, end, color, a=1.0):
        ext = r + width
        for y in range(int(cy - ext), int(cy + ext) + 1):
            for x in range(int(cx - ext), int(cx + ext) + 1):
                ang = math.degrees(math.atan2(y - cy, x - cx)) % 360
                if start <= end:
                    inside = start <= ang <= end
                else:
                    inside = ang >= start or ang <= end
                if not inside:
                    continue
                d = abs(math.hypot(x - cx, y - cy) - r)
                cover = 0.5 + width / 2 - d
                if cover > 0:
                    self.blend(x, y, color, a * min(1.0, cover))

    def capsule(self, x1, y1, x2, y2, width, color, a=1.0):
        ext = width / 2 + 2
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1
        for y in range(int(min(y1, y2) - ext), int(max(y1, y2) + ext) + 1):
            for x in range(int(min(x1, x2) - ext), int(max(x1, x2) + ext) + 1):
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
                d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
                cover = 0.5 + width / 2 - d
                if cover > 0:
                    self.blend(x, y, color, a * min(1.0, cover))

    def polygon(self, pts, color, a=1.0):
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            for x in range(int(min(xs)), int(max(xs)) + 1):
                inside = False
                j = len(pts) - 1
                for i in range(len(pts)):
                    xi, yi = pts[i]
                    xj, yj = pts[j]
                    if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                        inside = not inside
                    j = i
                if inside:
                    self.blend(x, y, color, a)

    def rect(self, x1, y1, x2, y2, color, a=1.0):
        for y in range(max(0, int(y1)), min(self.h, int(y2))):
            for x in range(max(0, int(x1)), min(self.w, int(x2))):
                self.blend(x, y, color, a)

    def curve(self, pts, width, color, a=1.0):
        # Catmull-Rom through pts, drawn as short capsules.
        p = [pts[0]] + list(pts) + [pts[-1]]
        prev = None
        for i in range(len(p) - 3):
            for s in range(25):
                t = s / 25
                x = 0.5 * ((2 * p[i + 1][0]) + (-p[i][0] + p[i + 2][0]) * t
                           + (2 * p[i][0] - 5 * p[i + 1][0] + 4 * p[i + 2][0] - p[i + 3][0]) * t * t
                           + (-p[i][0] + 3 * p[i + 1][0] - 3 * p[i + 2][0] + p[i + 3][0]) * t ** 3)
                y = 0.5 * ((2 * p[i + 1][1]) + (-p[i][1] + p[i + 2][1]) * t
                           + (2 * p[i][1] - 5 * p[i + 1][1] + 4 * p[i + 2][1] - p[i + 3][1]) * t * t
                           + (-p[i][1] + 3 * p[i + 1][1] - 3 * p[i + 2][1] + p[i + 3][1]) * t ** 3)
                if prev:
                    self.capsule(prev[0], prev[1], x, y, width, color, a)
                prev = (x, y)

    def sparkle(self, cx, cy, r, color, a=1.0):
        self.polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
                      (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
                      (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
                      (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], color, a)


# 5x7 bitmap font for the caption letters we need.
FONT = {
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "-": ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
}


def draw_text(c, text, cx, cy, scale, color):
    w = len(text) * 6 * scale - scale
    x0 = cx - w / 2
    for n, ch in enumerate(text):
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    c.rect(x0 + (n * 6 + gx) * scale, cy + gy * scale,
                           x0 + (n * 6 + gx + 1) * scale,
                           cy + (gy + 1) * scale, color)


def draw(c):
    ink = (43, 32, 54)
    # --- cabin wall ---
    c.gradient((38, 74, 104), (18, 34, 62))
    for x in range(0, 1024, 256):  # wall panels
        c.capsule(x, 0, x, 1024, 4, (24, 52, 80), 0.8)
    for y in (170, 850):
        c.capsule(0, y, 1024, y, 4, (24, 52, 80), 0.8)
    for x in range(32, 1024, 128):  # rivets
        for y in (32, 992):
            c.circle(x, y, 7, (120, 165, 190))
            c.circle(x - 2, y - 2, 3, (205, 230, 242))
    # little control panel, top right
    c.rect(838, 58, 978, 168, (26, 56, 84))
    c.rect(838, 58, 978, 168, (26, 56, 84))
    for i, col in enumerate([(255, 107, 107), (255, 209, 102), (106, 232, 160)]):
        c.circle(872 + i * 42, 92, 13, col)
        c.circle(868 + i * 42, 88, 4, (255, 255, 255), 0.85)
    c.rect(858, 126, 958, 140, (90, 200, 220))
    c.rect(858, 148, 922, 158, (255, 209, 102))

    # --- round window with Earth ---
    wx, wy, wr = 308, 352, 252
    c.circle(wx, wy, wr + 34, (16, 28, 48))           # shadow rim
    c.circle(wx, wy, wr + 26, (168, 188, 204))        # metal rim
    c.circle(wx, wy, wr + 12, (110, 138, 162))
    clip = lambda x, y: (x - wx) ** 2 + (y - wy) ** 2 <= wr * wr
    c.circle(wx, wy, wr, (8, 18, 52))                 # space
    stars = [(150, 190), (250, 140), (420, 180), (480, 300), (140, 330),
             (200, 470), (460, 450), (340, 150), (110, 260), (500, 210)]
    for sx, sy in stars:
        c.circle(sx, sy, 4, (255, 255, 255), clip=clip)
    c.sparkle(452, 168, 20, (255, 240, 180), 0.95)
    # Earth: big blue limb rising from the bottom of the window
    c.ellipse(wx + 10, wy + 330, 330, 300, (46, 132, 222), clip=clip)
    c.ellipse(wx - 60, wy + 300, 300, 270, (70, 162, 240), 0.75, clip=clip)
    land = (86, 196, 128)
    c.ellipse(wx - 110, wy + 210, 92, 46, land, 0.95, rot=-0.4, clip=clip)
    c.ellipse(wx + 120, wy + 260, 78, 40, land, 0.95, rot=0.3, clip=clip)
    c.ellipse(wx + 10, wy + 330, 60, 30, (120, 214, 150), 0.9, rot=-0.2, clip=clip)
    for cx, cy, rx, ry in [(wx - 150, wy + 140, 64, 19), (wx + 80, wy + 175, 78, 21),
                           (wx - 40, wy + 265, 92, 22), (wx + 175, wy + 120, 48, 15),
                           (wx - 190, wy + 225, 52, 16)]:
        c.ellipse(cx, cy, rx, ry, (255, 255, 255), 0.92, clip=clip)
        c.ellipse(cx + rx * 0.4, cy - ry * 0.7, rx * 0.55, ry * 0.9,
                  (255, 255, 255), 0.92, clip=clip)
    c.arc(wx, wy, wr - 6, 10, 200, 320, (170, 225, 255), 0.55)  # glass shine
    for k in range(12):  # rim bolts
        ang = k * math.pi / 6
        bx, by = wx + (wr + 19) * math.cos(ang), wy + (wr + 19) * math.sin(ang)
        c.circle(bx, by, 9, (86, 112, 136))
        c.circle(bx - 3, by - 3, 3.5, (220, 238, 248))

    # --- floating crumbs / droplets everywhere (zero-g!) ---
    for x, y, r, col in [(120, 700, 10, (255, 183, 77)), (180, 790, 7, (106, 232, 160)),
                         (905, 300, 9, (255, 183, 77)), (955, 520, 7, (255, 140, 140)),
                         (700, 150, 8, (140, 220, 255)), (90, 560, 6, (140, 220, 255))]:
        c.circle(x, y, r, col, 0.9)
        c.circle(x - r * 0.35, y - r * 0.35, r * 0.35, (255, 255, 255), 0.9)
    c.sparkle(140, 860, 18, (255, 240, 180))
    c.sparkle(940, 760, 15, (255, 240, 180))
    c.sparkle(620, 105, 14, (255, 255, 255), 0.9)

    # ================= CORGI ASTRONAUT =================
    # tail wagging out of the suit, right side
    c.ellipse(838, 660, 62, 34, (238, 148, 62), rot=-0.7)
    c.ellipse(862, 638, 30, 18, (255, 246, 232), rot=-0.7)
    # backpack
    c.ellipse(806, 540, 74, 128, (196, 214, 228), rot=0.25)
    c.ellipse(820, 470, 40, 58, (150, 178, 200), rot=0.25)
    c.circle(838, 420, 12, (255, 107, 107))
    # legs kicked out happily (white suit, orange paws)
    c.capsule(600, 760, 500, 860, 86, (245, 248, 252))
    c.capsule(720, 770, 800, 878, 86, (245, 248, 252))
    c.ellipse(482, 878, 52, 38, (238, 148, 62), rot=0.5)
    c.ellipse(818, 894, 52, 38, (238, 148, 62), rot=-0.5)
    for tx, ty in [(458, 862), (478, 850), (842, 876), (822, 864)]:
        c.circle(tx, ty, 11, (255, 246, 232))
    # body: chubby white spacesuit
    c.ellipse(662, 650, 178, 168, (245, 248, 252), rot=0.12)
    c.ellipse(612, 700, 128, 118, (224, 234, 244), 0.8, rot=0.12)  # shading
    c.ellipse(662, 668, 104, 96, (255, 255, 255))                    # belly
    # chest control box with buttons + mission patch (below the neck ring)
    c.rect(612, 630, 724, 706, (210, 226, 240))
    for i, col in enumerate([(255, 107, 107), (255, 209, 102), (106, 232, 160)]):
        c.circle(638 + i * 32, 654, 11, col)
    c.rect(628, 678, 708, 690, (90, 200, 220))
    c.circle(756, 668, 30, (255, 107, 107))          # patch
    c.circle(756, 668, 23, (70, 162, 240))
    c.sparkle(756, 668, 13, (255, 240, 180))
    c.capsule(540, 740, 786, 726, 20, (255, 176, 66))  # belt
    c.rect(646, 716, 682, 750, (255, 209, 102))

    # left arm reaching for the ramen cup
    c.capsule(540, 620, 428, 700, 74, (245, 248, 252))
    c.circle(420, 706, 40, (238, 148, 62))
    # right arm up holding chopsticks
    c.capsule(780, 600, 872, 478, 74, (245, 248, 252))
    c.circle(878, 466, 42, (238, 148, 62))
    for tx, ty in [(856, 440), (884, 432), (904, 452)]:
        c.circle(tx, ty, 12, (255, 246, 232))

    # --- head ---
    hx, hy = 652, 392
    # big upright corgi ears (behind helmet ring, poking up)
    c.polygon([(hx - 128, hy - 78), (hx - 168, hy - 238), (hx - 52, hy - 150)], (238, 148, 62))
    c.polygon([(hx - 118, hy - 104), (hx - 142, hy - 202), (hx - 72, hy - 140)], (255, 183, 165))
    c.polygon([(hx + 128, hy - 78), (hx + 172, hy - 240), (hx + 52, hy - 150)], (238, 148, 62))
    c.polygon([(hx + 118, hy - 104), (hx + 146, hy - 204), (hx + 72, hy - 140)], (255, 183, 165))
    c.ellipse(hx, hy, 168, 152, (244, 160, 74))                 # orange head
    c.ellipse(hx, hy + 66, 118, 92, (255, 246, 232))            # white muzzle/cheeks
    c.ellipse(hx, hy - 96, 44, 62, (255, 246, 232))             # forehead blaze
    c.ellipse(hx - 118, hy + 52, 34, 22, (255, 150, 150), 0.65)  # blush
    c.ellipse(hx + 118, hy + 52, 34, 22, (255, 150, 150), 0.65)
    # happy closed-ish eyes with sparkle
    for ex in (hx - 72, hx + 72):
        c.ellipse(ex, hy - 22, 21, 27, ink)
        c.circle(ex + 7, hy - 33, 7, (255, 255, 255))
        c.circle(ex - 6, hy - 12, 3.5, (255, 255, 255))
    c.arc(hx - 72, hy - 58, 30, 9, 200, 335, ink)   # brows raised in delight
    c.arc(hx + 72, hy - 58, 30, 9, 205, 340, ink)
    # nose + big open slurping mouth + tongue
    c.ellipse(hx, hy + 40, 30, 21, ink)
    c.ellipse(hx - 9, hy + 33, 10, 6, (255, 255, 255), 0.75)
    c.ellipse(hx + 6, hy + 104, 58, 44, (122, 44, 58))          # open mouth
    c.ellipse(hx + 10, hy + 126, 42, 26, (255, 122, 150))       # tongue
    c.capsule(hx + 10, hy + 108, hx + 10, hy + 140, 5, (232, 90, 120))
    c.arc(hx - 66, hy + 58, 30, 7, 20, 110, ink)                # smile creases
    c.arc(hx + 78, hy + 58, 30, 7, 70, 160, ink)

    # helmet bubble: pale glass + bright rim + highlight
    c.circle(hx, hy - 6, 216, (190, 230, 255), 0.14)
    c.ring(hx, hy - 6, 216, 13, (205, 232, 248), 0.95)
    c.ring(hx, hy - 6, 216, 4, (255, 255, 255), 0.9)
    c.arc(hx, hy - 6, 188, 16, 195, 262, (255, 255, 255), 0.75)
    c.arc(hx, hy - 6, 196, 8, 285, 322, (255, 255, 255), 0.45)
    c.ellipse(hx, hy + 196, 120, 30, (196, 214, 228))           # neck ring
    c.ellipse(hx, hy + 188, 120, 26, (226, 238, 248))

    # ================= RAMEN =================
    # chopsticks from right paw down to the noodles
    c.capsule(902, 420, 716, 560, 13, (146, 92, 52))
    c.capsule(880, 448, 700, 596, 13, (170, 110, 62))
    # cup in left paw, tilted, label + steam-free zero-g broth dome
    cupx, cupy = 392, 742
    c.polygon([(cupx - 104, cupy - 66), (cupx + 104, cupy - 66),
               (cupx + 74, cupy + 118), (cupx - 74, cupy + 118)], (255, 107, 107))
    c.polygon([(cupx - 104, cupy - 66), (cupx - 30, cupy - 66),
               (cupx - 44, cupy + 118), (cupx - 74, cupy + 118)], (232, 80, 88))
    c.ellipse(cupx, cupy - 66, 104, 30, (255, 246, 232))        # rim
    c.ellipse(cupx, cupy - 68, 88, 24, (255, 190, 92))          # broth
    for nx, ny in [(-44, -72), (0, -62), (44, -74), (-20, -58), (26, -58)]:
        c.arc(cupx + nx, cupy + ny, 17, 7, 180, 360, (255, 224, 140))
    c.circle(cupx, cupy + 28, 42, (255, 246, 232))              # label badge
    c.circle(cupx, cupy + 28, 42, (255, 246, 232))
    c.arc(cupx, cupy + 22, 24, 9, 180, 360, (255, 140, 66))     # noodle swirl logo
    c.arc(cupx, cupy + 38, 16, 8, 0, 180, (255, 140, 66))
    c.capsule(cupx - 58, cupy + 92, cupx + 58, cupy + 92, 10, (255, 246, 232))
    # paw gripping cup front
    c.ellipse(cupx + 66, cupy + 34, 40, 34, (238, 148, 62), rot=-0.4)
    for tx, ty in [(cupx + 44, cupy + 12), (cupx + 66, cupy + 4), (cupx + 88, cupy + 12)]:
        c.circle(tx, ty, 11, (255, 246, 232))

    # escaping noodles: golden spirals from cup + chopsticks to the mouth
    noodle = (255, 214, 110)
    noodle_dark = (240, 178, 72)
    c.curve([(cupx + 30, cupy - 80), (470, 590), (520, 640), (560, 540),
             (620, 560), (648, 505)], 13, noodle_dark)
    c.curve([(cupx + 30, cupy - 80), (470, 590), (520, 640), (560, 540),
             (620, 560), (648, 505)], 8, noodle)
    c.curve([(712, 572), (640, 600), (600, 530), (656, 500)], 13, noodle_dark)
    c.curve([(712, 572), (640, 600), (600, 530), (656, 500)], 8, noodle)
    c.curve([(700, 592), (760, 640), (820, 600), (806, 540)], 11, noodle_dark)
    c.curve([(700, 592), (760, 640), (820, 600), (806, 540)], 7, noodle)
    # a runaway noodle loop + floating toppings
    c.ring(300, 560, 34, 9, noodle)
    c.ring(880, 660, 26, 8, noodle)
    for x, y, r, col in [(350, 500, 13, (106, 232, 160)), (520, 430, 12, (255, 140, 66)),
                         (790, 380, 11, (255, 140, 140)), (250, 640, 11, (255, 209, 102)),
                         (600, 640, 10, (140, 220, 255)), (470, 500, 9, (140, 220, 255))]:
        c.circle(x, y, r, col, 0.95)
        c.circle(x - r * 0.35, y - r * 0.35, r * 0.35, (255, 255, 255), 0.95)
    # broth droplets orbiting the mouth
    for x, y, r in [(560, 470, 9), (740, 460, 8), (580, 560, 7), (730, 545, 6)]:
        c.circle(x, y, r, (255, 190, 92), 0.95)
        c.circle(x - 3, y - 3, 3, (255, 255, 255), 0.95)

    # caption banner
    c.rect(232, 928, 792, 990, (255, 209, 102))
    c.rect(232, 928, 792, 938, (255, 176, 66))
    draw_text(c, "ZERO-G SLURP!", 512, 940, 6, ink)


def write_png(path, c):
    raw = bytearray()
    for y in range(c.h):
        raw.append(0)
        raw += c.px[y * c.w * 3:(y + 1) * c.w * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", c.w, c.h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    canvas = Canvas(W, H)
    draw(canvas)
    path = os.path.join(out_dir, "entry.png")
    write_png(path, canvas)
    print(path)


if __name__ == "__main__":
    main()
