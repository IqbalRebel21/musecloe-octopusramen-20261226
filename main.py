#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A focused octopus chef in a hachimaki headband runs a busy ramen kitchen:
one arm lifts the pot lid, one raises noodles with chopsticks, one ladles
broth, one fans the steam, one serves a bowl, one sprinkles spring onion,
one holds a halved egg and one rings the service bell.

Pure standard library: a small scanline rasteriser renders the scene at
twice the final size, box-downsamples it and writes a 1024x1024 PNG.
No Pillow or any other third-party package is needed, so the picture is
identical wherever the program runs.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W = 1024 * SS               # internal canvas width
H = 1024 * SS               # internal canvas height
OUT_W = 1024
OUT_H = 1024

# ---------------------------------------------------------------- palette
INK = (62, 32, 28)          # warm dark outline
CREAM = (255, 243, 214)
WALL_TOP = (250, 205, 140)
WALL_BOT = (238, 154, 92)
NOREN = (38, 54, 96)
NOREN_D = (28, 40, 74)
LAMP = (255, 166, 66)
LAMP_D = (232, 116, 44)
TEAL = (38, 166, 154)
TEAL_D = (24, 122, 116)
TEAL_L = (96, 205, 190)
SUCKER = (255, 226, 196)
PINK = (255, 138, 150)
BROTH = (245, 158, 52)
BROTH_L = (255, 196, 96)
NOODLE = (255, 214, 110)
NOODLE_D = (238, 178, 72)
WOOD = (146, 84, 48)
WOOD_D = (112, 60, 34)
WOOD_L = (186, 118, 66)
STEEL = (196, 202, 210)
STEEL_D = (128, 138, 152)
RED = (206, 52, 44)
GREEN = (74, 168, 74)
GREEN_D = (46, 128, 58)
WHITE = (255, 252, 244)
YOLK = (255, 176, 32)
BRASS = (232, 178, 64)
Nori = (34, 58, 48)


class Canvas:
    """RGB framebuffer with scanline-span primitives (solid + alpha)."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        self._tabs = {}

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(col) * n
        else:
            # per-channel lookup tables keep alpha blending at C speed
            key = (col, alpha)
            tabs = self._tabs.get(key)
            if tabs is None:
                a = alpha / 255.0
                ia = 1.0 - a
                tabs = tuple(bytes(int(ch * a + v * ia) for v in range(256))
                             for ch in col)
                self._tabs[key] = tabs
            px = self.px
            end = base + n * 3
            for k in range(3):
                px[base + k:end:3] = bytes(px[base + k:end:3]).translate(
                    tabs[k])

    def rect(self, x, y, w, h, col, alpha=255):
        for yy in range(int(y), int(y + h)):
            self.span(yy, int(x), int(x + w) - 1, col, alpha)

    def disc(self, cx, cy, r, col, alpha=255):
        if r <= 0:
            return
        y0 = int(math.floor(cy - r))
        y1 = int(math.ceil(cy + r))
        for y in range(y0, y1 + 1):
            dy = y - cy
            if abs(dy) > r:
                continue
            dx = math.sqrt(r * r - dy * dy)
            self.span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)),
                      col, alpha)

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        if rx <= 0 or ry <= 0:
            return
        y0 = int(math.floor(cy - ry))
        y1 = int(math.ceil(cy + ry))
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, int(math.ceil(cx - dx)), int(math.floor(cx + dx)),
                      col, alpha)

    def ellipse_arc(self, cx, cy, rx, ry, a0, a1, col, alpha=255):
        """Filled ellipse sector between angles a0..a1 (radians, y down)."""
        pts = [(cx, cy)]
        steps = 72
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polygon(pts, col, alpha)

    def polygon(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        y0 = int(math.floor(min(ys)))
        y1 = int(math.ceil(max(ys)))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if yy1 == yy2:
                    continue
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(math.ceil(xs[i])), int(math.floor(xs[i + 1])),
                          col, alpha)

    def thick_line(self, pts, r0, r1, col, alpha=255):
        """Polyline stamped with discs, radius easing r0 -> r1."""
        # total length for radius interpolation
        segs = []
        total = 0.0
        for i in range(len(pts) - 1):
            d = math.hypot(pts[i + 1][0] - pts[i][0],
                           pts[i + 1][1] - pts[i][1])
            segs.append(d)
            total += d
        done = 0.0
        for i, d in enumerate(segs):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(d / 3))
            for s in range(steps + 1):
                t = s / steps
                gt = (done + d * t) / total if total else 0
                r = r0 + (r1 - r0) * gt
                self.disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r,
                          col, alpha)
            done += d


def bez(p0, p1, p2, p3, n=40):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
             + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
        y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
             + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
        pts.append((x, y))
    return pts


def catmull(pts, n=26):
    """Smooth curve through control points."""
    ext = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(len(ext) - 3):
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        for s in range(n):
            t = s / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3)
                for k in (0, 1)))
    out.append(pts[-1])
    return out


# All scene coordinates are authored in a 1024 space and scaled by SS.
def P(x, y):
    return (x * SS, y * SS)


def PTS(pts):
    return [(x * SS, y * SS) for x, y in pts]


def draw_tentacle(c, pts, r_base=34, r_tip=15):
    """Outlined, shaded tentacle with suckers along its lower side."""
    curve = catmull(pts)
    c.thick_line(PTS(curve), (r_base + 7) * SS, (r_tip + 7) * SS, INK)
    c.thick_line(PTS(curve), r_base * SS, r_tip * SS, TEAL)
    # soft top light: thinner, offset up-left
    light = [(x - 6, y - 9) for x, y in curve]
    c.thick_line(PTS(light), (r_base - 13) * SS, max(4, r_tip - 7) * SS,
                 TEAL_L, alpha=110)
    # suckers: cream dots stepped along the curve, offset downward
    total = len(curve)
    for i in range(8, total - 4, 13):
        t = i / total
        r = r_base + (r_tip - r_base) * t
        x, y = curve[i]
        c.disc((x + 2) * SS, (y + r * 0.45) * SS, max(4.0, r * 0.26) * SS,
               SUCKER, alpha=200)
        c.disc((x + 2) * SS, (y + r * 0.45) * SS, max(1.8, r * 0.12) * SS,
               TEAL_D, alpha=130)


def steam(c, x, y, scale=1.0, alpha=150, lean=26):
    """One rising S-curve wisp of steam."""
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((x + lean * math.sin(t * math.pi * 1.6) * scale
                    + 18 * t * scale,
                    y - 150 * t * scale))
    for wdt, a in ((26, alpha // 3), (17, alpha // 2), (10, alpha)):
        c.thick_line(PTS(pts), wdt * scale * SS, wdt * 0.55 * scale * SS,
                     WHITE, alpha=a)


def bowl(c, cx, cy, rx, depth, broth=True, toppings=True):
    """Ramen bowl: rim at cy, body hanging depth below. Returns rim ry."""
    ry = rx * 0.30
    # body (lower half of a wide ellipse), outlined
    c.ellipse_arc(cx * SS, cy * SS, (rx + 7) * SS, (depth + 7) * SS,
                  0, math.pi, INK)
    c.ellipse_arc(cx * SS, cy * SS, rx * SS, depth * SS, 0, math.pi, RED)
    # darker belly band + white stripe near the foot
    c.ellipse_arc(cx * SS, (cy + depth * 0.30) * SS, rx * 0.86 * SS,
                  depth * 0.70 * SS, 0, math.pi, (168, 38, 34))
    c.ellipse_arc(cx * SS, (cy + depth * 0.62) * SS, rx * 0.62 * SS,
                  depth * 0.38 * SS, 0, math.pi, CREAM)
    # foot
    c.rect((cx - rx * 0.34) * SS, (cy + depth - 6) * SS,
           rx * 0.68 * SS, 16 * SS, INK)
    c.rect((cx - rx * 0.30) * SS, (cy + depth - 4) * SS,
           rx * 0.60 * SS, 11 * SS, RED)
    # rim + broth surface
    c.ellipse(cx * SS, cy * SS, (rx + 7) * SS, (ry + 6) * SS, INK)
    c.ellipse(cx * SS, cy * SS, rx * SS, ry * SS, CREAM)
    if broth:
        c.ellipse(cx * SS, cy * SS, (rx - 13) * SS, (ry - 7) * SS, BROTH)
        c.ellipse((cx - rx * 0.25) * SS, (cy - ry * 0.25) * SS,
                  rx * 0.45 * SS, ry * 0.45 * SS, BROTH_L, alpha=170)
        # noodle swirls on the surface
        for k, (ox, oy, rr) in enumerate(((-0.42, 0.05, 0.30),
                                          (0.05, 0.28, 0.34),
                                          (0.48, -0.02, 0.26))):
            pts = []
            for i in range(37):
                a = i / 36 * math.pi * 4.2
                rad = rr * rx * (1 - i / 60)
                pts.append((cx + ox * rx + rad * math.cos(a),
                            cy + oy * ry + rad * 0.34 * math.sin(a)))
            c.thick_line(PTS(pts), 5.5 * SS, 4.5 * SS,
                         NOODLE if k % 2 == 0 else NOODLE_D)
    if toppings:
        # narutomaki: white disc, pink spiral
        nx, ny = cx + rx * 0.52, cy - ry * 0.30
        c.disc(nx * SS, ny * SS, rx * 0.17 * SS, INK)
        c.disc(nx * SS, ny * SS, rx * 0.15 * SS, WHITE)
        pts = []
        for i in range(31):
            a = i / 30 * math.pi * 3.6
            rad = rx * 0.11 * (1 - i / 42)
            pts.append((nx + rad * math.cos(a), ny + rad * math.sin(a)))
        c.thick_line(PTS(pts), 4.5 * SS, 3.5 * SS, PINK)
        # halved egg
        ex, ey = cx - rx * 0.55, cy - ry * 0.28
        c.ellipse(ex * SS, ey * SS, rx * 0.20 * SS, rx * 0.15 * SS, INK)
        c.ellipse(ex * SS, ey * SS, rx * 0.18 * SS, rx * 0.13 * SS, WHITE)
        c.disc(ex * SS, ey * SS, rx * 0.085 * SS, YOLK)
        # nori sheet standing at the back
        c.polygon(PTS([(cx - rx * 0.18, cy - ry * 0.4),
                       (cx + rx * 0.10, cy - ry * 0.5),
                       (cx + rx * 0.16, cy - ry * 0.5 - rx * 0.42),
                       (cx - rx * 0.10, cy - ry * 0.4 - rx * 0.42)]), Nori)
        # spring onion flecks
        flecks = [(-0.2, 0.35), (0.22, 0.42), (-0.62, 0.3), (0.7, 0.28),
                  (0.0, -0.1), (-0.35, -0.25), (0.38, 0.12)]
        for ox, oy in flecks:
            c.disc((cx + ox * rx) * SS, (cy + oy * ry) * SS, 6 * SS, GREEN)
            c.disc((cx + ox * rx) * SS, (cy + oy * ry) * SS, 3 * SS, CREAM)
    return ry


def render():
    c = Canvas(W, H)

    # ---------------------------------------------------------- background
    for y in range(1024):
        t = y / 1024
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        c.rect(0, y * SS, W, SS, col)
    # warm radial glow behind the chef
    for r, a in ((470, 26), (380, 34), (300, 42)):
        c.disc(512 * SS, 470 * SS, r * SS, (255, 226, 160), alpha=a)

    # back shelf with jars (silhouettes, low contrast = depth, not clutter)
    c.rect(36 * SS, 348 * SS, 250 * SS, 14 * SS, WOOD_D, alpha=200)
    c.rect(738 * SS, 348 * SS, 250 * SS, 14 * SS, WOOD_D, alpha=200)
    jars = [(70, 52, 78, (176, 84, 52)), (140, 40, 62, (92, 128, 96)),
            (205, 46, 88, (206, 140, 64)), (770, 46, 84, (150, 72, 84)),
            (840, 38, 60, (92, 128, 96)), (905, 52, 76, (206, 140, 64))]
    for jx, jw, jh, col in jars:
        c.rect(jx * SS, (348 - jh) * SS, jw * SS, jh * SS, col, alpha=215)
        c.rect((jx - 3) * SS, (348 - jh - 12) * SS, (jw + 6) * SS, 13 * SS,
               WOOD_D, alpha=230)
        c.rect((jx + 7) * SS, (348 - jh + 12) * SS, 9 * SS,
               (jh - 24) * SS, WHITE, alpha=70)

    # noren curtain across the top
    panels = 5
    pw = 1024 / panels
    for i in range(panels):
        x = i * pw
        sway = 10 if i % 2 else -6
        c.polygon(PTS([(x + 4, -6), (x + pw - 4, -6),
                       (x + pw - 10 + sway, 128), (x + 10 + sway, 138)]),
                  NOREN if i % 2 == 0 else NOREN_D)
        c.disc((x + pw / 2 + sway * 0.4) * SS, 62 * SS, 34 * SS, CREAM)
        c.disc((x + pw / 2 + sway * 0.4) * SS, 62 * SS, 24 * SS,
               NOREN if i % 2 == 0 else NOREN_D)
        c.disc((x + pw / 2 + sway * 0.4) * SS, 62 * SS, 12 * SS, RED)
    c.rect(0, 0, W, 10 * SS, WOOD_D)

    # paper lanterns with glow
    for lx in (128, 896):
        for r, a in ((150, 30), (110, 42), (80, 55)):
            c.disc(lx * SS, 238 * SS, r * SS, (255, 190, 90), alpha=a)
        c.thick_line(PTS([(lx, 128), (lx, 168)]), 4 * SS, 4 * SS, INK)
        c.ellipse(lx * SS, 238 * SS, 66 * SS, 72 * SS, INK)
        c.ellipse(lx * SS, 238 * SS, 60 * SS, 66 * SS, LAMP)
        for k in (-0.62, -0.32, 0.0, 0.32, 0.62):
            pts = [(lx + 60 * k * math.cos(a), 238 + 66 * math.sin(a))
                   for a in [math.radians(d) for d in range(-80, 81, 10)]]
            c.thick_line(PTS(pts), 3.5 * SS, 3.5 * SS, LAMP_D, alpha=200)
        c.ellipse(lx * SS, 232 * SS, 30 * SS, 40 * SS, (255, 214, 140),
                  alpha=200)
        c.rect((lx - 20) * SS, 162 * SS, 40 * SS, 14 * SS, INK)
        c.rect((lx - 20) * SS, 300 * SS, 40 * SS, 14 * SS, INK)
        c.thick_line(PTS([(lx, 314), (lx, 344)]), 4 * SS, 4 * SS, RED)
        c.disc(lx * SS, 352 * SS, 9 * SS, RED)

    # ------------------------------------------------- rear tentacles first
    # (1) lifts the pot lid, steam bursting out
    draw_tentacle(c, [(392, 540), (300, 440), (238, 378), (206, 352)],
                  r_base=36, r_tip=17)
    # (4) fans the steam with a paper fan
    draw_tentacle(c, [(632, 530), (742, 462), (812, 414), (846, 394)],
                  r_base=34, r_tip=16)

    # ------------------------------------------------------------ the chef
    # happi coat / apron below the head: indigo V collar over cream apron
    c.polygon(PTS([(372, 586), (652, 586), (700, 760), (324, 760)]), INK)
    c.polygon(PTS([(384, 594), (640, 594), (684, 756), (340, 756)]), CREAM)
    c.polygon(PTS([(384, 594), (512, 692), (452, 594)]), NOREN)
    c.polygon(PTS([(640, 594), (512, 692), (572, 594)]), NOREN_D)
    c.polygon(PTS([(452, 594), (512, 692), (572, 594)]), WHITE)
    c.rect(356 * SS, 700 * SS, 312 * SS, 14 * SS, RED)

    # head
    hx, hy, hrx, hry = 512, 436, 196, 212
    c.ellipse(hx * SS, hy * SS, (hrx + 8) * SS, (hry + 8) * SS, INK)
    c.ellipse(hx * SS, hy * SS, hrx * SS, hry * SS, TEAL)
    # belly shading low on the head, highlight high-left
    c.ellipse((hx + 40) * SS, (hy + 118) * SS, 168 * SS, 96 * SS, TEAL_D,
              alpha=120)
    c.ellipse((hx - 78) * SS, (hy - 96) * SS, 92 * SS, 58 * SS, TEAL_L,
              alpha=150)
    # spots
    for sx, sy, sr in ((392, 330, 15), (438, 292, 11), (618, 318, 13),
                       (656, 386, 10), (366, 420, 10)):
        c.disc(sx * SS, sy * SS, sr * SS, TEAL_D, alpha=150)

    # hachimaki headband: slim arc hugging the forehead, red disc, knot
    arc = []
    for i in range(41):
        a = math.radians(180 - i * 180 / 40)
        arc.append((hx + (hrx - 2) * math.cos(a),
                    hy - 118 - 72 * math.sin(a)))
    c.thick_line(PTS(arc), 30 * SS, 30 * SS, INK)
    c.thick_line(PTS(arc), 24 * SS, 24 * SS, WHITE)
    c.thick_line(PTS([(x, y + 16) for x, y in arc]), 6 * SS, 6 * SS,
                 (226, 214, 196))
    c.disc(hx * SS, (hy - 190) * SS, 24 * SS, RED)
    c.disc((hx - 7) * SS, (hy - 197) * SS, 8 * SS, (240, 120, 108))
    # knot + two short tails flying to the right
    c.disc((hx + hrx - 8) * SS, (hy - 118) * SS, 20 * SS, INK)
    c.disc((hx + hrx - 8) * SS, (hy - 118) * SS, 14 * SS, WHITE)
    tail1 = bez((hx + hrx - 2, hy - 126), (hx + hrx + 48, hy - 146),
                (hx + hrx + 72, hy - 118), (hx + hrx + 64, hy - 82))
    tail2 = bez((hx + hrx - 4, hy - 108), (hx + hrx + 40, hy - 90),
                (hx + hrx + 58, hy - 52), (hx + hrx + 38, hy - 16))
    for tail in (tail1, tail2):
        c.thick_line(PTS(tail), 17 * SS, 10 * SS, INK)
        c.thick_line(PTS(tail), 12 * SS, 6 * SS, WHITE)

    # face: focused brows, eyes locked on the noodles, small "o" mouth
    for ex, sgn in ((442, -1), (582, 1)):
        c.ellipse(ex * SS, 472 * SS, 40 * SS, 44 * SS, INK)
        c.ellipse(ex * SS, 472 * SS, 34 * SS, 38 * SS, WHITE)
        # pupils glance left, toward the lifted noodles
        c.disc((ex - 13) * SS, 462 * SS, 17 * SS, INK)
        c.disc((ex - 19) * SS, 455 * SS, 6 * SS, WHITE)
        # determined brow, angled down toward the nose
        brow = [(ex - 46, 412), (ex + 34, 438)] if sgn < 0 \
            else [(ex + 46, 412), (ex - 34, 438)]
        c.thick_line(PTS(brow), 11 * SS, 11 * SS, INK)
    # cheeks
    c.ellipse(398 * SS, 538 * SS, 34 * SS, 20 * SS, PINK, alpha=170)
    c.ellipse(626 * SS, 538 * SS, 34 * SS, 20 * SS, PINK, alpha=170)
    # mouth: small concentrated "o" with tongue
    c.disc(512 * SS, 548 * SS, 21 * SS, INK)
    c.disc(512 * SS, 548 * SS, 15 * SS, (120, 40, 44))
    c.ellipse(512 * SS, 556 * SS, 10 * SS, 7 * SS, PINK)
    # sweat drops flying off from the effort
    for sx, sy, sr in ((268, 300, 13), (316, 248, 10), (756, 262, 11)):
        c.polygon(PTS([(sx, sy - sr * 1.7), (sx - sr, sy + sr * 0.5),
                       (sx + sr, sy + sr * 0.5)]), (120, 196, 240))
        c.disc(sx * SS, (sy + sr * 0.35) * SS, sr * 0.92 * SS,
               (120, 196, 240))
        c.disc((sx - sr * 0.3) * SS, (sy + sr * 0.1) * SS, sr * 0.3 * SS,
               WHITE, alpha=220)

    # ------------------------------------------------------------- counter
    c.rect(0, 742 * SS, W, (1024 - 742) * SS, WOOD)
    c.rect(0, 700 * SS, W, 46 * SS, (222, 166, 104))  # counter top
    c.rect(0, 700 * SS, W, 9 * SS, (240, 196, 138))
    c.rect(0, 742 * SS, W, 7 * SS, WOOD_D)
    for i in range(9):                                # front planks
        x = 64 + i * 112
        c.rect(x * SS, 756 * SS, 6 * SS, 268 * SS, WOOD_D, alpha=170)
    for i in range(5):                                # wood grain
        gy = 800 + i * 46
        pts = [(x, gy + 7 * math.sin(x / 130 + i)) for x in range(0, 1025, 64)]
        c.thick_line(PTS(pts), 3.5 * SS, 3.5 * SS, WOOD_D, alpha=110)
    # soft shadows grounding pot and bowls on the counter
    for sx, sy, srx in ((252, 856, 190), (148, 1006, 112), (512, 988, 132),
                        (796, 956, 168), (688, 972, 62)):
        c.ellipse(sx * SS, sy * SS, srx * SS, 15 * SS, (70, 36, 20),
                  alpha=62)

    # ------------------------------------------------------- the big pot
    px, py = 252, 648
    # burner flames under the pot
    for fx, fh, col in ((176, 44, (244, 120, 40)), (220, 58, (250, 160, 48)),
                        (266, 66, (255, 196, 72)), (312, 52, (250, 160, 48)),
                        (348, 40, (244, 120, 40))):
        c.polygon(PTS([(fx - 20, 838), (fx, 838 - fh), (fx + 20, 838)]), col)
    c.rect(140 * SS, 830 * SS, 224 * SS, 20 * SS, INK)
    # pot body
    c.polygon(PTS([(px - 158, py), (px + 158, py), (px + 138, py + 178),
                   (px - 138, py + 178)]), INK)
    c.polygon(PTS([(px - 150, py + 4), (px + 150, py + 4),
                   (px + 131, py + 170), (px - 131, py + 170)]), STEEL_D)
    c.polygon(PTS([(px - 150, py + 4), (px - 58, py + 4),
                   (px - 70, py + 170), (px - 131, py + 170)]), STEEL)
    c.rect((px - 150) * SS, (py + 118) * SS, 300 * SS, 12 * SS, INK,
           alpha=90)
    # side handles
    for sgn in (-1, 1):
        pts = bez((px + sgn * 148, py + 34), (px + sgn * 196, py + 44),
                  (px + sgn * 196, py + 96), (px + sgn * 142, py + 104))
        c.thick_line(PTS(pts), 11 * SS, 11 * SS, INK)
    # boiling broth surface with bubbles
    c.ellipse(px * SS, py * SS, 164 * SS, 44 * SS, INK)
    c.ellipse(px * SS, py * SS, 156 * SS, 38 * SS, STEEL)
    c.ellipse(px * SS, py * SS, 142 * SS, 32 * SS, BROTH)
    c.ellipse((px - 40) * SS, (py - 8) * SS, 70 * SS, 16 * SS, BROTH_L,
              alpha=180)
    for bx, by, br in ((196, 640, 13), (258, 656, 16), (318, 638, 12),
                       (228, 630, 9), (292, 652, 9)):
        c.disc(bx * SS, by * SS, br * SS, BROTH_L)
        c.disc((bx - br * 0.3) * SS, (by - br * 0.3) * SS, br * 0.35 * SS,
               CREAM)
    # lifted lid, tilted, dripping
    lid = []
    for i in range(41):
        a = i / 40 * math.pi * 2
        lx = 186 + 108 * math.cos(a)
        ly = 330 + 30 * math.sin(a) - 26 * math.cos(a)
        lid.append((lx, ly))
    c.polygon(PTS([(x, y + 7) for x, y in lid]), INK)
    c.polygon(PTS(lid), STEEL)
    c.polygon(PTS([(x * 0.55 + 186 * 0.45, y * 0.55 + 330 * 0.45)
                   for x, y in lid]), STEEL_D, alpha=120)
    c.disc(212 * SS, 306 * SS, 17 * SS, INK)
    c.disc(212 * SS, 303 * SS, 12 * SS, WOOD_D)
    for dx, dy in ((120, 392), (168, 412), (248, 398)):
        c.disc(dx * SS, dy * SS, 7 * SS, BROTH_L, alpha=230)

    # steam over pot and bowls (behind front tentacles, above pot)
    steam(c, 196, 612, 1.15, alpha=165, lean=34)
    steam(c, 312, 606, 0.95, alpha=145, lean=-30)
    steam(c, 556, 826, 0.66, alpha=125)
    steam(c, 792, 756, 0.9, alpha=150, lean=-26)

    # (5) serving tentacle slides behind the big bowl, curling out right
    draw_tentacle(c, [(668, 716), (820, 772), (936, 848), (918, 930),
                      (862, 940)], r_base=26, r_tip=12)

    # ------------------------------------------------ bowls on the counter
    bowl(c, 148, 918, 96, 74)                 # front-left bowl
    bowl(c, 512, 884, 118, 88)                # centre bowl being ladled
    bowl(c, 796, 824, 152, 112)               # big served bowl, right

    # chopsticks resting on the centre bowl
    c.thick_line(PTS([(566, 838), (668, 790)]), 6 * SS, 4 * SS, WOOD_D)
    c.thick_line(PTS([(574, 852), (676, 806)]), 6 * SS, 4 * SS, WOOD_D)

    # ------------------------------------------- front tentacles and tools
    # (2) chopsticks lifting a wavy curtain of noodles from the pot
    draw_tentacle(c, [(366, 640), (272, 552), (248, 458), (286, 398)],
                  r_base=35, r_tip=16)
    for k in range(10):
        nx = 252 + k * 9
        sway = 15 * math.sin(k * 1.7)
        drop = 612 + (k * 37) % 44          # uneven strand lengths
        pts = [(nx + sway * math.sin((y - 392) / 54 + k * 1.3), y)
               for y in range(396, drop, 16)]
        c.thick_line(PTS(pts), 6.5 * SS, 6.0 * SS,
                     NOODLE if k % 2 == 0 else NOODLE_D)
    for dx, dy in ((272, 648), (318, 630), (296, 668)):
        c.disc(dx * SS, dy * SS, 6 * SS, BROTH_L, alpha=230)
    # noodle bundle clump at the chopstick tips, sticks to the tentacle tip
    c.ellipse(294 * SS, 398 * SS, 42 * SS, 19 * SS, NOODLE)
    c.thick_line(PTS([(288, 404), (340, 336)]), 7 * SS, 4.5 * SS, WOOD_D)
    c.thick_line(PTS([(300, 414), (352, 350)]), 7 * SS, 4.5 * SS, WOOD_D)
    c.disc(286 * SS, 398 * SS, 17 * SS, TEAL)   # tip gripping the sticks
    c.disc(286 * SS, 398 * SS, 17 * SS, TEAL)

    # (3) ladle pouring broth into the centre bowl
    draw_tentacle(c, [(396, 688), (452, 716), (492, 756)], r_base=33,
                  r_tip=16)
    c.thick_line(PTS([(492, 756), (448, 800)]), 8 * SS, 8 * SS, STEEL_D)
    c.ellipse(438 * SS, 812 * SS, 40 * SS, 24 * SS, INK)
    c.ellipse(438 * SS, 808 * SS, 35 * SS, 20 * SS, STEEL)
    c.ellipse(438 * SS, 806 * SS, 28 * SS, 15 * SS, BROTH)
    # pouring stream
    pts = [(452 + 10 * math.sin(y / 26), y) for y in range(826, 876, 8)]
    c.thick_line(PTS(pts), 7 * SS, 5 * SS, BROTH_L, alpha=235)
    c.disc(458 * SS, 880 * SS, 12 * SS, BROTH_L, alpha=200)

    # (7) holds a halved egg over the front-left bowl
    draw_tentacle(c, [(420, 712), (330, 806), (262, 850), (228, 856)],
                  r_base=31, r_tip=15)
    c.ellipse(206 * SS, 868 * SS, 34 * SS, 26 * SS, INK)
    c.ellipse(206 * SS, 866 * SS, 29 * SS, 22 * SS, WHITE)
    c.disc(206 * SS, 866 * SS, 14 * SS, YOLK)
    c.disc(201 * SS, 861 * SS, 5 * SS, (255, 214, 110))

    # (6) sprinkles spring onion over the big bowl, tip right above it
    draw_tentacle(c, [(656, 568), (796, 556), (828, 640), (784, 700)],
                  r_base=27, r_tip=13)
    for i, (gx, gy) in enumerate(((752, 742), (780, 758), (738, 774),
                                  (796, 784), (762, 800), (726, 754),
                                  (788, 732))):
        c.disc(gx * SS, gy * SS, 8 * SS, GREEN if i % 2 else GREEN_D)
        c.disc(gx * SS, gy * SS, 3.5 * SS, CREAM)

    # (8) rings the service bell
    draw_tentacle(c, [(620, 720), (592, 828), (618, 902), (648, 920)],
                  r_base=27, r_tip=13)
    c.ellipse(688 * SS, 952 * SS, 52 * SS, 16 * SS, INK)
    c.ellipse_arc(688 * SS, 952 * SS, 46 * SS, 44 * SS, math.pi,
                  math.pi * 2, INK)
    c.ellipse_arc(688 * SS, 950 * SS, 40 * SS, 38 * SS, math.pi,
                  math.pi * 2, BRASS)
    c.ellipse(672 * SS, 930 * SS, 14 * SS, 18 * SS, (255, 226, 140),
               alpha=220)
    c.disc(688 * SS, 904 * SS, 10 * SS, INK)
    # bell "ding" marks
    for a_deg in (-52, -90, -128):
        a = math.radians(a_deg)
        x1, y1 = 688 + 62 * math.cos(a), 938 + 62 * math.sin(a)
        x2, y2 = 688 + 84 * math.cos(a), 938 + 84 * math.sin(a)
        c.thick_line(PTS([(x1, y1), (x2, y2)]), 6 * SS, 6 * SS, BRASS)

    # (4) the paper fan itself, mid-swoosh, with motion arcs
    fan_cx, fan_cy = 876, 318
    for rr, a in ((104, 80), (88, 105)):
        pts = [(fan_cx + rr * math.cos(math.radians(d)),
                fan_cy + rr * math.sin(math.radians(d)))
               for d in range(128, 188, 8)]
        c.thick_line(PTS(pts), 6 * SS, 6 * SS, WHITE, alpha=a)
    c.disc(fan_cx * SS, fan_cy * SS, 74 * SS, INK)
    c.disc(fan_cx * SS, fan_cy * SS, 68 * SS, CREAM)
    c.disc(fan_cx * SS, fan_cy * SS, 51 * SS, (255, 226, 178))
    for d in range(0, 360, 30):
        a = math.radians(d)
        c.thick_line(PTS([(fan_cx, fan_cy),
                          (fan_cx + 65 * math.cos(a),
                           fan_cy + 65 * math.sin(a))]),
                     3.5 * SS, 3.5 * SS, WOOD_L, alpha=200)
    c.disc(fan_cx * SS, fan_cy * SS, 27 * SS, RED)
    c.disc(fan_cx * SS, fan_cy * SS, 17 * SS, CREAM)
    c.disc(fan_cx * SS, fan_cy * SS, 8 * SS, RED)
    c.thick_line(PTS([(fan_cx - 24, fan_cy + 58), (846, 392)]),
                 10 * SS, 10 * SS, WOOD_D)

    # foreground steam wisps drifting across the counter
    steam(c, 386, 880, 0.62, alpha=105, lean=20)
    steam(c, 640, 846, 0.58, alpha=95, lean=-18)

    # gentle vignette to seat the warm light
    for i in range(26):
        a = int(3.2 * (26 - i))
        c.rect(0, i * SS, W, SS, (90, 40, 20), alpha=a)
        c.rect(0, (1023 - i) * SS, W, SS, (90, 40, 20), alpha=a)
        c.rect(i * SS, 0, SS, H, (90, 40, 20), alpha=a)
        c.rect((1023 - i) * SS, 0, SS, H, (90, 40, 20), alpha=a)

    return c


def downsample(c):
    """Box-downsample the supersampled canvas to OUT_W x OUT_H RGB rows."""
    rows = []
    src = c.px
    sw = c.w
    for y in range(OUT_H):
        row = bytearray(OUT_W * 3)
        base0 = (2 * y) * sw * 3
        base1 = (2 * y + 1) * sw * 3
        for x in range(OUT_W):
            i0 = base0 + 6 * x
            i1 = base1 + 6 * x
            o = 3 * x
            row[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            row[o + 1] = (src[i0 + 1] + src[i0 + 4]
                          + src[i1 + 1] + src[i1 + 4]) >> 2
            row[o + 2] = (src[i0 + 2] + src[i0 + 5]
                          + src[i1 + 2] + src[i1 + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", OUT_W, OUT_H,
                                        8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    canvas = render()
    rows = downsample(canvas)
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    folder = os.path.dirname(out)
    if folder:
        os.makedirs(folder, exist_ok=True)
    try:
        size = write_png(out, rows)
    except OSError:
        out = "entry.png"
        size = write_png(out, rows)
    print(f"wrote {out} {OUT_W}x{OUT_H} {size} bytes")


if __name__ == "__main__":
    main()
