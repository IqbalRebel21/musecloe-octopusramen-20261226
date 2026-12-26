#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot.

A focused octopus chef in a hachimaki headband runs a busy ramen kitchen:
all eight arms work at once around one huge steaming pot -- chopsticks
lifting noodles, a ladle pouring broth, a halved egg, a shower of spring
onion, a fan, a lifted pot lid, a serving bowl and the service bell --
under noren curtains and warm paper lanterns.

Pure Python standard library: a small scanline rasteriser (span fills for
polygons / ellipses / discs, tapered Catmull-Rom tentacles) renders the
scene supersampled at 2048x2048, box-downsamples it and encodes a
1024x1024 PNG with zlib/struct.  No Pillow, no third-party package, no
network, fully deterministic: the output is byte-identical every run.
"""

import math
import os
import struct
import zlib

SS = 2                 # supersampling factor
W = 1024 * SS          # internal canvas
H = 1024 * SS

# ---------------------------------------------------------------- palette
INK = (74, 26, 34)          # dark maroon outline
BG_TOP = (34, 30, 62)       # deep indigo wall
BG_BOT = (96, 46, 42)       # warm brown low wall
GLOW1 = (88, 52, 58)
GLOW2 = (112, 64, 56)
NOREN = (38, 52, 96)
NOREN_D = (28, 40, 76)
CREAM = (255, 243, 222)
LANTERN = (255, 166, 66)
LANTERN_HI = (255, 205, 110)
LANTERN_D = (226, 110, 44)
SKIN = (242, 112, 78)       # octopus coral
SKIN_D = (214, 84, 62)
SKIN_HI = (255, 152, 112)
SUCKER = (255, 205, 178)
CHEEK = (255, 140, 130)
COAT = (250, 246, 238)
COAT_D = (222, 214, 198)
SCARF = (206, 44, 52)
WOOD = (150, 96, 58)
WOOD_D = (112, 68, 40)
WOOD_L = (184, 126, 76)
POT = (70, 76, 92)
POT_D = (48, 52, 68)
POT_HI = (128, 138, 162)
BROTH = (255, 176, 72)
BROTH_HI = (255, 208, 116)
NOODLE = (255, 222, 140)
NOODLE_D = (240, 196, 102)
BOWL = (246, 248, 252)
BOWL_BLUE = (44, 84, 160)
EGG_W = (255, 252, 244)
YOLK = (255, 158, 36)
GREEN = (84, 196, 96)
GREEN_D = (46, 150, 70)
NORI = (30, 52, 44)
STEAM = (232, 214, 196)
SWEAT = (150, 216, 255)
BELL = (255, 196, 64)
BELL_D = (214, 148, 36)


# ---------------------------------------------------------------- raster
class Canvas:
    def __init__(self):
        self.buf = bytearray(W * H * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        i = (y * W + x0) * 3
        self.buf[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)

    def rect(self, x, y, w, h, col):
        x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
        for yy in range(y, y + h):
            self.span(yy, x, x + w, col)

    def ellipse(self, cx, cy, rx, ry, col):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(y, int(cx - dx), int(cx + dx), col)

    def disc(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def polygon(self, pts, col):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i]), int(xs[i + 1]), col)

    def thick(self, pts, w0, w1, col):
        """Tapered stroke along a Catmull-Rom curve through pts."""
        if len(pts) == 2:
            pts = [pts[0], pts[0], pts[1], pts[1]]
        else:
            pts = [pts[0]] + list(pts) + [pts[-1]]
        samples = []
        for i in range(len(pts) - 3):
            p0, p1, p2, p3 = pts[i:i + 4]
            steps = 26
            for s in range(steps):
                t = s / steps
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                           (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
                           (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                           (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
                           (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                samples.append((x, y))
        samples.append(pts[-2])
        total = max(1, len(samples) - 1)
        for i, (x, y) in enumerate(samples):
            r = (w0 + (w1 - w0) * i / total) / 2.0
            self.disc(x, y, r, col)
        return samples

    def outlined(self, pts, w0, w1, col, outline=INK, ow=7):
        self.thick(pts, w0 + ow * 2, w1 + ow * 2, outline)
        return self.thick(pts, w0, w1, col)


def arc_pts(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cy + ry * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]


def steam_curl(cv, x, y, hgt, lean, col=STEAM, w=15):
    """Steam as one soft wavy ribbon that thins as it rises."""
    pts = []
    for i in range(9):
        t = i / 8
        pts.append((x + lean * t + 24 * math.sin(t * 5.0), y - hgt * t))
    cv.thick(pts, w * 1.5, w * 0.55, col)


# ---------------------------------------------------------------- pieces
def bowl(cv, cx, cy, r, broth=True):
    """Ramen bowl: rim at cy, body below."""
    cv.polygon(arc_pts(cx, cy, r, r * 0.78, 0, math.pi) +
               [(cx - r, cy)], INK)
    cv.polygon(arc_pts(cx, cy - 4, r - 6, r * 0.78 - 6, 0, math.pi) +
               [(cx - r + 6, cy - 4)], BOWL)
    cv.polygon(arc_pts(cx, cy - 16, r - 6, r * 0.34, 0, math.pi) +
               [(cx - r + 6, cy - 16)], BOWL_BLUE)
    cv.ellipse(cx, cy, r, r * 0.30, INK)
    cv.ellipse(cx, cy, r - 6, r * 0.30 - 5, BOWL)
    if broth:
        cv.ellipse(cx, cy, r - 16, r * 0.30 - 12, BROTH)
        cv.ellipse(cx - r * 0.3, cy - 3, r * 0.34, r * 0.11, BROTH_HI)
    cv.rect(cx - r * 0.34, cy + r * 0.72, r * 0.68, 12, INK)
    cv.rect(cx - r * 0.30, cy + r * 0.72, r * 0.60, 8, BOWL_BLUE)


def egg_half(cv, cx, cy, r, tilt=0.0):
    cv.ellipse(cx, cy, r + 5, r * 0.78 + 5, INK)
    cv.ellipse(cx, cy, r, r * 0.78, EGG_W)
    cv.ellipse(cx + tilt, cy, r * 0.46, r * 0.40, YOLK)
    cv.ellipse(cx + tilt - r * 0.14, cy - r * 0.14, r * 0.15, r * 0.12,
               (255, 196, 96))


def lantern(cv, cx, cy):
    cv.thick([(cx, 0), (cx, cy - 96)], 5, 5, INK)
    cv.ellipse(cx, cy, 74, 92, INK)
    cv.ellipse(cx, cy, 67, 85, LANTERN)
    cv.ellipse(cx - 18, cy - 22, 34, 52, LANTERN_HI)
    for dx in (-46, -23, 0, 23, 46):
        pts = [(cx + dx * math.sin(a), cy - 82 * math.cos(a))
               for a in [i * math.pi / 14 for i in range(15)]]
        cv.thick(pts, 4, 4, LANTERN_D)
    cv.rect(cx - 30, cy - 102, 60, 16, INK)
    cv.rect(cx - 30, cy + 86, 60, 16, INK)
    cv.thick([(cx, cy + 102), (cx, cy + 132)], 6, 6, SCARF)
    cv.disc(cx, cy + 140, 11, SCARF)


def arm(cv, pts, w0=64, w1=34):
    """One tentacle arm with outline, suckers and a pale tip pad."""
    samples = cv.outlined(pts, w0, w1, SKIN)
    for i in range(14, len(samples) - 6, 13):
        x, y = samples[i]
        r = (w0 + (w1 - w0) * i / len(samples)) * 0.11
        cv.disc(x, y + r * 1.6, r, SUCKER)
    x, y = samples[-1]
    cv.disc(x, y, w1 * 0.34, SKIN_HI)
    return samples[-1]


# ---------------------------------------------------------------- scene
def draw(cv):
    # background: warm vertical gradient + central kitchen glow
    for y in range(1024):
        t = y / 1023
        col = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t)
                    for i in range(3))
        cv.rect(0, y, 1024, 1, col)
    cv.ellipse(512, 580, 500, 460, GLOW1)
    for x in range(64, 1024, 128):                     # wall panel seams
        cv.rect(x, 120, 4, 720, (52, 38, 66))

    # noren curtains across the top
    for i in range(5):
        x = 8 + i * 204
        col = NOREN if i % 2 == 0 else NOREN_D
        cv.rect(x, 0, 196, 128, INK)
        cv.rect(x + 4, 0, 188, 122, col)
        cv.ellipse(x + 98, 62, 34, 34, CREAM)
        cv.ellipse(x + 98, 62, 24, 24, col)
        cv.disc(x + 98, 62, 9, CREAM)

    lantern(cv, 104, 252)
    lantern(cv, 920, 252)

    # ---------------- eight arms (behind coat/head)
    tips = {}
    tips['chop'] = arm(cv, [(372, 560), (250, 470), (196, 330)], 62, 32)
    tips['ladle'] = arm(cv, [(348, 620), (220, 610), (152, 548)], 62, 32)
    tips['egg'] = arm(cv, [(352, 690), (262, 730), (222, 700)], 60, 32)
    tips['onion'] = arm(cv, [(400, 730), (340, 772), (322, 716)], 58, 30)
    tips['fan'] = arm(cv, [(652, 560), (766, 472), (816, 344)], 62, 32)
    tips['lid'] = arm(cv, [(676, 620), (806, 612), (876, 548)], 62, 32)
    tips['serve'] = arm(cv, [(672, 690), (766, 736), (812, 706)], 60, 32)
    tips['bell'] = arm(cv, [(624, 740), (700, 806), (772, 792)], 58, 30)

    # ---------------- chef coat torso
    cv.polygon([(368, 548), (656, 548), (700, 852), (324, 852)], INK)
    cv.polygon([(378, 556), (646, 556), (688, 846), (336, 846)], COAT)
    cv.polygon([(512, 556), (646, 556), (688, 846), (512, 846)], COAT_D)
    cv.polygon([(452, 548), (572, 548), (512, 648)], SCARF)
    cv.polygon([(452, 548), (572, 548), (512, 600)], (232, 70, 78))
    for by in (676, 736, 796):
        cv.disc(512, by, 10, INK)
        cv.disc(512, by, 6, WOOD_L)
    cv.thick([(512, 648), (512, 846)], 5, 5, COAT_D)
    # dark apron over the coat, with a pocket of spare chopsticks
    cv.polygon([(404, 716), (620, 716), (644, 846), (380, 846)], INK)
    cv.polygon([(412, 724), (612, 724), (634, 846), (390, 846)],
               (52, 66, 110))
    cv.rect(404, 716, 216, 14, (38, 50, 88))
    cv.rect(552, 772, 62, 56, (38, 50, 88))
    cv.rect(552, 772, 62, 10, CREAM)
    cv.thick([(572, 776), (562, 726)], 7, 5, WOOD_D)
    cv.thick([(592, 776), (590, 722)], 7, 5, WOOD)
    # towel over the left shoulder
    cv.polygon([(392, 566), (446, 556), (452, 668), (402, 676)], INK)
    cv.polygon([(398, 572), (440, 564), (446, 660), (408, 668)],
               (150, 196, 220))
    cv.rect(402, 636, 42, 10, BOWL_BLUE)

    # ---------------- head
    cv.ellipse(512, 392, 212, 196, INK)
    cv.ellipse(512, 392, 202, 186, SKIN)
    cv.ellipse(512, 512, 168, 84, SKIN_D)
    cv.ellipse(512, 470, 196, 118, SKIN)
    cv.ellipse(424, 300, 92, 58, SKIN_HI)
    for sx, sy, sr in ((356, 420, 15), (664, 396, 18), (636, 300, 11),
                       (388, 322, 10)):
        cv.disc(sx, sy, sr, SKIN_D)
    cv.ellipse(388, 478, 40, 24, CHEEK)
    cv.ellipse(636, 478, 40, 24, CHEEK)
    for ex in (438, 586):                              # focused eyes
        cv.ellipse(ex, 424, 46, 54, INK)
        cv.ellipse(ex, 424, 40, 48, (255, 255, 255))
        cv.disc(ex + (8 if ex < 512 else -8), 440, 21, (36, 24, 30))
        cv.disc(ex + (2 if ex < 512 else -14), 430, 7, (255, 255, 255))
    cv.thick([(392, 356), (446, 378), (486, 372)], 17, 13, INK)   # brows
    cv.thick([(632, 356), (578, 378), (538, 372)], 17, 13, INK)
    cv.ellipse(512, 508, 34, 26, INK)                  # mouth
    cv.ellipse(512, 502, 27, 19, (128, 36, 44))
    cv.ellipse(512, 514, 17, 9, (240, 120, 130))
    for sx, sy, s in ((292, 322, 17), (736, 300, 20), (268, 428, 13),
                      (762, 420, 14)):                 # sweat drops
        cv.polygon([(sx, sy - s * 1.7), (sx - s * 0.8, sy + s * 0.6),
                    (sx + s * 0.8, sy + s * 0.6)], SWEAT)
        cv.disc(sx, sy + s * 0.45, s * 0.78, SWEAT)
        cv.disc(sx - s * 0.25, sy + s * 0.2, s * 0.22, (255, 255, 255))

    # headband (hachimaki) with flying tails
    cv.polygon([(706, 252), (806, 206), (822, 244), (720, 292)], INK)
    cv.polygon([(710, 256), (798, 216), (810, 242), (722, 284)], COAT)
    cv.polygon([(714, 292), (812, 292), (800, 332), (712, 322)], INK)
    cv.polygon([(716, 296), (802, 296), (792, 324), (714, 316)], COAT_D)
    cv.polygon([(318, 238), (706, 238), (714, 308), (310, 308)], INK)
    cv.polygon([(326, 246), (698, 246), (704, 300), (320, 300)], COAT)
    cv.disc(512, 273, 37, SCARF)
    cv.ellipse(500, 260, 13, 9, (240, 110, 110))

    # ---------------- counter
    cv.rect(0, 836, 1024, 188, WOOD_D)
    for x in range(0, 1024, 128):
        cv.rect(x, 872, 5, 152, (92, 54, 32))
    cv.rect(0, 830, 1024, 16, INK)
    cv.rect(0, 834, 1024, 34, WOOD_L)
    cv.rect(0, 862, 1024, 8, WOOD)
    for i in range(4):                                 # cloth strips
        x = 70 + i * 250
        col = NOREN if i % 2 == 0 else NOREN_D
        cv.rect(x, 884, 150, 96, col)
        cv.ellipse(x + 75, 932, 26, 26, CREAM)
        cv.ellipse(x + 75, 932, 17, 17, col)

    # ---------------- big pot, front centre
    cv.ellipse(512, 852, 262, 60, GLOW2)
    cv.polygon([(330, 806), (694, 806), (668, 968), (356, 968)], INK)
    cv.polygon([(342, 812), (682, 812), (658, 958), (366, 958)], POT)
    cv.polygon([(342, 812), (470, 812), (452, 958), (366, 958)], POT_HI)
    cv.rect(330, 856, 364, 14, POT_D)
    cv.rect(338, 912, 348, 12, POT_D)
    for hx in (306, 718):
        cv.ellipse(hx, 852, 30, 22, INK)
        cv.ellipse(hx, 852, 19, 12, WOOD_L)
    cv.ellipse(512, 806, 196, 46, INK)
    cv.ellipse(512, 806, 186, 40, POT_D)
    cv.ellipse(512, 804, 172, 34, BROTH)
    cv.ellipse(452, 796, 84, 18, BROTH_HI)
    egg_half(cv, 428, 800, 34)
    cv.ellipse(596, 798, 40, 17, (196, 120, 84))       # chashu
    cv.ellipse(596, 798, 26, 10, (226, 160, 112))
    cv.ellipse(596, 798, 12, 5, (196, 120, 84))
    for gx, gy in ((512, 812), (548, 818), (478, 820), (640, 812)):
        cv.disc(gx, gy, 9, GREEN)
        cv.disc(gx, gy, 4, GREEN_D)
    for nx in (392, 512, 632):
        cv.thick(arc_pts(nx, 806, 30, 9, math.pi, 2 * math.pi, 16),
                 7, 7, NOODLE)
    cv.rect(352, 966, 320, 20, INK)                    # burner bar
    cv.rect(352, 966, 320, 7, POT_D)
    for fx in (392, 462, 532, 602):                    # flames
        cv.polygon([(fx - 20, 968), (fx, 928), (fx + 20, 968)], LANTERN_D)
        cv.polygon([(fx - 11, 968), (fx, 944), (fx + 11, 968)], LANTERN)

    # left counter bowl (receives ladle + egg)
    bowl(cv, 196, 826, 104)
    egg_half(cv, 158, 818, 30)
    cv.polygon([(232, 790), (268, 782), (264, 824), (228, 828)], NORI)
    for gx, gy in ((206, 830), (228, 822), (188, 836)):
        cv.disc(gx, gy, 8, GREEN)

    # ---------------- tools at the eight tips
    # 1 chopsticks lifting a curtain of noodles (top-left)
    tx, ty = tips['chop']
    cv.polygon([(tx - 8, ty + 10), (352, 196), (362, 210), (tx + 6, ty + 22)],
               INK)
    cv.polygon([(tx - 4, ty + 12), (350, 200), (356, 208), (tx + 4, ty + 20)],
               WOOD_D)
    cv.polygon([(tx + 12, ty - 6), (372, 228), (378, 242), (tx + 22, ty + 4)],
               INK)
    cv.polygon([(tx + 15, ty - 2), (368, 230), (372, 238), (tx + 20, ty + 2)],
               WOOD)
    for i in range(8):
        nx = 306 + i * 9
        pts = [(nx + 7 * math.sin((j / 6) * 4.4 + i), 222 + j * 28)
               for j in range(7)]
        cv.thick(pts, 8, 6, NOODLE if i % 2 == 0 else NOODLE_D)
    cv.ellipse(338, 224, 42, 15, NOODLE)
    steam_curl(cv, 300, 452, 76, -34, w=11)

    # 2 ladle pouring broth into the left bowl
    tx, ty = tips['ladle']
    cv.outlined([(tx, ty), (196, 512), (228, 500)], 15, 13, WOOD_D, ow=3)
    cv.ellipse(244, 496, 46, 30, INK)
    cv.ellipse(244, 492, 40, 25, POT_HI)
    cv.ellipse(244, 490, 32, 18, BROTH)
    cv.thick([(266, 512), (258, 620), (252, 760)], 13, 9, BROTH)
    cv.thick([(266, 512), (258, 620), (252, 760)], 5, 4, BROTH_HI)
    cv.disc(252, 786, 15, BROTH_HI)
    cv.disc(228, 800, 9, BROTH)
    cv.disc(274, 802, 8, BROTH)

    # 3 halved egg held over the bowl, clear of the broth stream
    tx, ty = tips['egg']
    egg_half(cv, tx - 16, ty - 30, 52, tilt=6)

    # 4 spring-onion shower into the pot
    tx, ty = tips['onion']
    for i, (dx, dy) in enumerate(((14, 26), (36, 44), (2, 58), (48, 70),
                                  (22, 88), (58, 96), (8, 112), (34, 124))):
        cv.disc(tx + dx, ty + dy, 10, GREEN if i % 2 == 0 else GREEN_D)
        cv.disc(tx + dx, ty + dy, 4, CREAM)
    cv.disc(tx, ty - 8, 17, GREEN)
    cv.disc(tx - 14, ty + 2, 13, GREEN_D)
    cv.disc(tx + 14, ty + 2, 13, GREEN)

    # 5 fan blowing the steam sideways
    tx, ty = tips['fan']
    cv.polygon([(tx, ty)] + arc_pts(tx, ty, 108, 108,
                                    -math.pi * 0.92, -math.pi * 0.08, 24), INK)
    cv.polygon([(tx, ty)] + arc_pts(tx, ty, 99, 99,
                                    -math.pi * 0.90, -math.pi * 0.10, 24),
               (255, 236, 200))
    for k in range(7):
        a = -math.pi * (0.88 - k * 0.125)
        cv.thick([(tx, ty), (tx + 94 * math.cos(a), ty + 94 * math.sin(a))],
                 5, 4, WOOD)
    cv.disc(tx + 2, ty - 54, 23, SCARF)

    # 6 lifted pot lid with a steam burst
    tx, ty = tips['lid']
    steam_curl(cv, tx - 30, ty + 66, 110, 34, w=14)
    steam_curl(cv, tx + 26, ty + 72, 130, 48, w=12)
    cv.ellipse(tx, ty - 6, 92, 34, INK)
    cv.ellipse(tx, ty - 12, 84, 30, POT_HI)
    cv.ellipse(tx - 24, ty - 22, 36, 13, (190, 200, 220))
    cv.disc(tx, ty - 40, 17, INK)
    cv.disc(tx, ty - 42, 12, WOOD_L)
    for dx, dy in ((-58, 34), (-20, 52), (24, 48), (60, 30)):
        cv.disc(tx + dx, ty + dy, 8, BROTH_HI)

    # 7 serving bowl held out to the right
    tx, ty = tips['serve']
    bowl(cv, tx + 6, ty - 46, 98)
    egg_half(cv, tx - 26, ty - 54, 30)
    cv.polygon([(tx + 44, ty - 92), (tx + 80, ty - 84), (tx + 76, ty - 44),
                (tx + 40, ty - 48)], NORI)
    for gx in (tx + 16, tx + 36):
        cv.disc(gx, ty - 46, 8, GREEN)
    steam_curl(cv, tx - 6, ty - 96, 96, 26, w=12)

    # 8 service bell, just rung
    bx, by = 862, 838
    cv.ellipse(bx, by, 58, 15, INK)
    cv.polygon(arc_pts(bx, by - 4, 52, 48, math.pi, 2 * math.pi) +
               [(bx + 52, by - 4)], INK)
    cv.polygon(arc_pts(bx, by - 6, 45, 42, math.pi, 2 * math.pi) +
               [(bx + 45, by - 6)], BELL)
    cv.ellipse(bx - 16, by - 34, 14, 10, (255, 226, 140))
    cv.disc(bx, by - 54, 11, BELL_D)
    for r in (70, 94):
        cv.thick(arc_pts(bx, by - 22, r, r * 0.82,
                         -math.pi * 0.40, -math.pi * 0.14, 16), 7, 5, BELL)

    # steam from the big pot, puffing up past the coat, clear of the face
    steam_curl(cv, 384, 782, 168, -52, w=16)
    steam_curl(cv, 640, 782, 182, 58, w=16)
    steam_curl(cv, 512, 788, 104, 14, w=13)


# ---------------------------------------------------------------- output
def downsample(buf):
    """Box-downsample the 2048x2048 buffer to 1024x1024 RGB rows."""
    rows = []
    stride = W * 3
    for y in range(1024):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(1024 * 3)
        for x in range(1024):
            i = top + x * 6
            j = bot + x * 6
            o = x * 3
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3]) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] +
                          buf[j + 4]) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] +
                          buf[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw(cv)
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    folder = os.path.dirname(os.path.abspath(out))
    os.makedirs(folder, exist_ok=True)
    size = write_png(out, downsample(cv.buf))
    print(f"wrote {out} ({size} bytes, 1024x1024)")


if __name__ == "__main__":
    main()
