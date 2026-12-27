#!/usr/bin/env python3
"""Eight Arms, One Ramen Pot -- final poster rewrite.

One huge octopus chef fills the frame, hachimaki tied tight, running a
ramen counter with all eight arms at once: chopsticks lifting a curtain
of noodles, a ladle pouring broth, a halved egg, a shower of spring
onion, a fan, a lifted pot lid, a serving bowl and the service bell --
around one giant steaming pot, under indigo noren and warm lanterns.

Final-round composition (round 2 scored 43.7%, far outside paid): the
dark muddy wall and flat wide head are gone.  The wall is bright warm
cream so the coral chef pops at thumbnail size, the head is tall and
round, and every one of the eight arms spreads radially ABOVE the
counter with an oversized tool, so the "eight arms" joke reads in
three seconds.  One focus, no empty corners, no text.

Pure Python standard library: a small scanline rasteriser (span fills
for polygons / ellipses / discs, tapered Catmull-Rom tentacles)
renders supersampled at 2048x2048, box-downsamples and encodes a
1024x1024 PNG with zlib/struct.  No Pillow (the grader does not
guarantee it), no network, deterministic byte-identical output.
"""

import math
import os
import struct
import zlib

SS = 2
W = 1024 * SS
H = 1024 * SS

# ---------------------------------------------------------------- palette
INK = (66, 24, 30)
WALL_T = (255, 224, 178)     # warm cream wall, bright for thumbnail pop
WALL_B = (248, 186, 128)
PANEL = (240, 168, 108)
NOREN = (36, 58, 120)        # indigo curtains contrast the coral skin
NOREN_D = (27, 44, 96)
CREAM = (255, 246, 226)
LANTERN = (255, 150, 52)
LANTERN_HI = (255, 204, 104)
LANTERN_D = (222, 98, 38)
SKIN = (246, 104, 66)
SKIN_D = (216, 76, 52)
SKIN_HI = (255, 154, 110)
SUCKER = (255, 208, 182)
CHEEK = (255, 138, 126)
COAT = (252, 248, 240)
COAT_D = (224, 214, 196)
SCARF = (206, 40, 50)
WOOD = (158, 100, 58)
WOOD_D = (116, 70, 40)
WOOD_L = (196, 138, 84)
POT = (84, 92, 112)
POT_D = (54, 60, 78)
POT_HI = (150, 162, 188)
BROTH = (255, 172, 64)
BROTH_HI = (255, 210, 118)
NOODLE = (255, 224, 142)
NOODLE_D = (242, 198, 102)
BOWL = (248, 250, 253)
BOWL_BLUE = (42, 84, 164)
EGG_W = (255, 252, 244)
YOLK = (255, 156, 32)
GREEN = (76, 196, 92)
GREEN_D = (40, 148, 66)
NORI = (28, 50, 42)
STEAM = (255, 250, 240)
SWEAT = (140, 212, 255)
BELL = (255, 198, 62)
BELL_D = (214, 148, 34)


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
            for s in range(26):
                t = s / 26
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


def steam_curl(cv, x, y, hgt, lean, w=17):
    pts = [(x + lean * (i / 8) + 26 * math.sin((i / 8) * 5.0),
            y - hgt * (i / 8)) for i in range(9)]
    cv.thick(pts, w * 1.6, w * 0.55, STEAM)


# ---------------------------------------------------------------- pieces
def bowl(cv, cx, cy, r):
    """Ramen bowl: rim at cy, body below, broth + toppings inside."""
    cv.polygon(arc_pts(cx, cy, r, r * 0.80, 0, math.pi) + [(cx - r, cy)], INK)
    cv.polygon(arc_pts(cx, cy - 4, r - 7, r * 0.80 - 7, 0, math.pi) +
               [(cx - r + 7, cy - 4)], BOWL)
    cv.polygon(arc_pts(cx, cy - 18, r - 7, r * 0.36, 0, math.pi) +
               [(cx - r + 7, cy - 18)], BOWL_BLUE)
    cv.ellipse(cx, cy, r, r * 0.31, INK)
    cv.ellipse(cx, cy, r - 7, r * 0.31 - 6, BOWL)
    cv.ellipse(cx, cy, r - 18, r * 0.31 - 13, BROTH)
    cv.ellipse(cx - r * 0.3, cy - 3, r * 0.34, r * 0.11, BROTH_HI)
    cv.rect(cx - r * 0.34, cy + r * 0.74, r * 0.68, 13, INK)
    cv.rect(cx - r * 0.30, cy + r * 0.74, r * 0.60, 9, BOWL_BLUE)


def egg_half(cv, cx, cy, r):
    cv.ellipse(cx, cy, r + 6, r * 0.80 + 6, INK)
    cv.ellipse(cx, cy, r, r * 0.80, EGG_W)
    cv.ellipse(cx, cy, r * 0.48, r * 0.42, YOLK)
    cv.ellipse(cx - r * 0.15, cy - r * 0.15, r * 0.16, r * 0.13,
               (255, 198, 98))


def lantern(cv, cx, cy):
    cv.thick([(cx, 108), (cx, cy - 100)], 6, 6, INK)
    cv.ellipse(cx, cy, 80, 100, INK)
    cv.ellipse(cx, cy, 72, 92, LANTERN)
    cv.ellipse(cx - 20, cy - 24, 36, 56, LANTERN_HI)
    for dx in (-50, -25, 0, 25, 50):
        pts = [(cx + dx * math.sin(a), cy - 88 * math.cos(a))
               for a in [i * math.pi / 14 for i in range(15)]]
        cv.thick(pts, 4, 4, LANTERN_D)
    cv.rect(cx - 32, cy - 110, 64, 17, INK)
    cv.rect(cx - 32, cy + 93, 64, 17, INK)
    cv.thick([(cx, cy + 110), (cx, cy + 142)], 7, 7, SCARF)
    cv.disc(cx, cy + 152, 12, SCARF)


def arm(cv, pts, w0=72, w1=38):
    """One tentacle arm: thick, outlined, suckers, pale tip pad."""
    samples = cv.outlined(pts, w0, w1, SKIN, ow=8)
    for i in range(16, len(samples) - 8, 14):
        x, y = samples[i]
        r = (w0 + (w1 - w0) * i / len(samples)) * 0.12
        cv.disc(x, y + r * 1.7, r, SUCKER)
    x, y = samples[-1]
    cv.disc(x, y, w1 * 0.36, SKIN_HI)
    return samples[-1]


# ---------------------------------------------------------------- scene
def draw(cv):
    # bright warm wall -- the coral chef must pop at thumbnail size
    for y in range(1024):
        t = y / 1023
        col = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t)
                    for i in range(3))
        cv.rect(0, y, 1024, 1, col)
    cv.ellipse(512, 470, 520, 470, (255, 236, 196))   # kitchen glow
    for x in range(0, 1024, 170):                      # wall panels
        cv.rect(x, 118, 5, 690, PANEL)
    cv.rect(0, 560, 1024, 6, PANEL)

    # indigo noren across the top, plain cream disc on each flap
    for i in range(5):
        x = 4 + i * 205
        col = NOREN if i % 2 == 0 else NOREN_D
        cv.rect(x, 0, 200, 118, INK)
        cv.rect(x + 5, 0, 190, 112, col)
        cv.disc(x + 100, 56, 30, CREAM)
        cv.disc(x + 100, 56, 19, col)
    lantern(cv, 96, 268)
    lantern(cv, 928, 268)

    # ---- eight arms, radial, every tip ABOVE the counter (y < 800)
    tips = {}
    tips['chop'] = arm(cv, [(360, 470), (238, 372), (196, 238)])
    tips['ladle'] = arm(cv, [(338, 560), (196, 540), (128, 468)])
    tips['egg'] = arm(cv, [(344, 648), (224, 668), (162, 612)])
    tips['onion'] = arm(cv, [(392, 716), (292, 748), (272, 676)], 68, 36)
    tips['fan'] = arm(cv, [(664, 470), (786, 372), (828, 238)])
    tips['lid'] = arm(cv, [(686, 560), (828, 540), (896, 468)])
    tips['serve'] = arm(cv, [(680, 648), (800, 668), (862, 612)])
    tips['bell'] = arm(cv, [(632, 716), (748, 786), (856, 768)], 68, 36)

    # ---- chef coat torso
    cv.polygon([(362, 576), (662, 576), (706, 812), (318, 812)], INK)
    cv.polygon([(374, 586), (650, 586), (692, 806), (332, 806)], COAT)
    cv.polygon([(512, 586), (650, 586), (692, 806), (512, 806)], COAT_D)
    cv.polygon([(446, 576), (578, 576), (512, 684)], SCARF)
    cv.polygon([(446, 576), (578, 576), (512, 632)], (234, 74, 82))
    for by in (706, 762):
        cv.disc(512, by, 11, INK)
        cv.disc(512, by, 7, WOOD_L)
    cv.polygon([(402, 736), (622, 736), (644, 806), (380, 806)], INK)
    cv.polygon([(412, 744), (612, 744), (632, 806), (392, 806)],
               (44, 62, 112))
    cv.rect(402, 736, 220, 15, (34, 48, 90))
    cv.rect(556, 756, 58, 44, (34, 48, 90))            # apron pocket
    cv.rect(556, 756, 58, 9, CREAM)
    cv.thick([(576, 760), (568, 716)], 7, 5, WOOD_D)   # spare chopsticks
    cv.thick([(594, 760), (592, 712)], 7, 5, WOOD)
    cv.polygon([(392, 596), (448, 586), (454, 700), (402, 708)], INK)
    cv.polygon([(400, 604), (442, 596), (446, 692), (408, 698)],
               (150, 198, 224))                        # towel on shoulder
    cv.rect(406, 668, 40, 10, BOWL_BLUE)

    # ---- head: tall, round, dominant
    cv.ellipse(512, 382, 238, 232, INK)
    cv.ellipse(512, 382, 226, 220, SKIN)
    cv.ellipse(512, 540, 182, 76, SKIN_D)
    cv.ellipse(512, 498, 212, 112, SKIN)
    cv.ellipse(420, 282, 104, 64, SKIN_HI)
    for sx, sy, sr in ((344, 430, 17), (682, 404, 20), (652, 292, 12),
                       (376, 316, 11)):
        cv.disc(sx, sy, sr, SKIN_D)
    cv.ellipse(386, 492, 46, 27, CHEEK)
    cv.ellipse(638, 492, 46, 27, CHEEK)
    for ex in (434, 590):                              # focused eyes
        cv.ellipse(ex, 432, 52, 60, INK)
        cv.ellipse(ex, 432, 45, 53, (255, 255, 255))
        cv.disc(ex + (9 if ex < 512 else -9), 450, 24, (34, 22, 28))
        cv.disc(ex + (1 if ex < 512 else -17), 439, 8, (255, 255, 255))
    cv.thick([(384, 352), (444, 378), (490, 370)], 19, 14, INK)  # brows
    cv.thick([(640, 352), (580, 378), (534, 370)], 19, 14, INK)
    cv.ellipse(512, 524, 38, 29, INK)                  # determined mouth
    cv.ellipse(512, 518, 30, 21, (128, 36, 44))
    cv.ellipse(512, 531, 19, 10, (242, 122, 132))
    for sx, sy, s in ((252, 330, 19), (776, 306, 22), (232, 452, 14),
                      (796, 436, 15)):                 # sweat drops
        cv.polygon([(sx, sy - s * 1.7), (sx - s * 0.8, sy + s * 0.6),
                    (sx + s * 0.8, sy + s * 0.6)], SWEAT)
        cv.disc(sx, sy + s * 0.45, s * 0.78, SWEAT)
        cv.disc(sx - s * 0.25, sy + s * 0.2, s * 0.22, (255, 255, 255))

    # hachimaki headband with flying tails
    cv.polygon([(716, 226), (824, 172), (842, 214), (728, 268)], INK)
    cv.polygon([(720, 232), (816, 184), (830, 212), (730, 258)], COAT)
    cv.polygon([(722, 272), (828, 272), (814, 316), (720, 304)], INK)
    cv.polygon([(724, 278), (816, 278), (806, 306), (722, 298)], COAT_D)
    cv.polygon([(296, 212), (728, 212), (736, 290), (288, 290)], INK)
    cv.polygon([(306, 221), (718, 221), (724, 280), (298, 280)], COAT)
    cv.disc(512, 251, 42, SCARF)
    cv.ellipse(498, 236, 15, 10, (242, 112, 112))

    # ---- counter
    cv.rect(0, 806, 1024, 218, WOOD_D)
    for x in range(0, 1024, 128):
        cv.rect(x, 848, 5, 176, (96, 56, 34))
    cv.rect(0, 800, 1024, 17, INK)
    cv.rect(0, 804, 1024, 38, WOOD_L)
    cv.rect(0, 836, 1024, 9, WOOD)
    for i in range(4):
        x = 66 + i * 252
        col = NOREN if i % 2 == 0 else NOREN_D
        cv.rect(x, 884, 156, 104, col)
        cv.disc(x + 78, 936, 27, CREAM)
        cv.disc(x + 78, 936, 17, col)

    # ---- giant pot, front centre
    cv.ellipse(512, 838, 292, 56, (214, 140, 84))
    cv.polygon([(286, 792), (738, 792), (706, 972), (318, 972)], INK)
    cv.polygon([(300, 800), (724, 800), (694, 960), (330, 960)], POT)
    cv.polygon([(300, 800), (462, 800), (442, 960), (330, 960)], POT_HI)
    cv.rect(294, 852, 436, 16, POT_D)
    cv.rect(306, 912, 412, 13, POT_D)
    for hx in (258, 766):
        cv.ellipse(hx, 840, 34, 25, INK)
        cv.ellipse(hx, 840, 22, 14, WOOD_L)
    cv.ellipse(512, 792, 232, 54, INK)
    cv.ellipse(512, 792, 220, 47, POT_D)
    cv.ellipse(512, 790, 204, 40, BROTH)
    cv.ellipse(440, 780, 98, 21, BROTH_HI)
    egg_half(cv, 414, 786, 40)
    cv.ellipse(618, 782, 47, 20, (196, 120, 84))       # chashu
    cv.ellipse(618, 782, 31, 12, (228, 162, 114))
    cv.ellipse(618, 782, 14, 6, (196, 120, 84))
    for gx, gy in ((512, 798), (554, 805), (472, 807), (664, 796)):
        cv.disc(gx, gy, 11, GREEN)
        cv.disc(gx, gy, 5, GREEN_D)
    for nx in (372, 512, 652):
        cv.thick(arc_pts(nx, 792, 36, 11, math.pi, 2 * math.pi, 16),
                 8, 8, NOODLE)
    cv.rect(322, 970, 380, 22, INK)                    # burner + flames
    cv.rect(322, 970, 380, 8, POT_D)
    for fx in (374, 454, 534, 614):
        cv.polygon([(fx - 24, 972), (fx, 922), (fx + 24, 972)], LANTERN_D)
        cv.polygon([(fx - 13, 972), (fx, 940), (fx + 13, 972)], LANTERN)

    # queue bowls on the counter, left and right of the pot
    bowl(cv, 148, 812, 108)
    egg_half(cv, 108, 802, 33)
    cv.polygon([(186, 770), (226, 762), (222, 810), (182, 814)], NORI)
    for gx, gy in ((156, 816), (180, 806), (136, 822)):
        cv.disc(gx, gy, 9, GREEN)

    # ---- tools at the eight tips, oversized
    # 1 chopsticks lifting a curtain of noodles (top-left)
    tx, ty = tips['chop']
    cv.polygon([(tx - 10, ty + 12), (356, 168), (368, 184), (tx + 8, ty + 26)],
               INK)
    cv.polygon([(tx - 5, ty + 14), (354, 174), (360, 184), (tx + 5, ty + 22)],
               WOOD_D)
    cv.polygon([(tx + 14, ty - 8), (378, 204), (386, 220), (tx + 26, ty + 6)],
               INK)
    cv.polygon([(tx + 18, ty - 3), (374, 206), (379, 216), (tx + 23, ty + 3)],
               WOOD)
    for i in range(9):
        nx = 302 + i * 10
        pts = [(nx + 8 * math.sin((j / 6) * 4.4 + i), 196 + j * 30)
               for j in range(7)]
        cv.thick(pts, 9, 7, NOODLE if i % 2 == 0 else NOODLE_D)
    cv.ellipse(342, 198, 50, 17, NOODLE)
    steam_curl(cv, 292, 452, 84, -36, w=12)

    # 2 ladle pouring a thick broth stream into the left bowl
    tx, ty = tips['ladle']
    cv.outlined([(tx, ty), (188, 512), (224, 498)], 17, 15, WOOD_D, ow=3)
    cv.ellipse(246, 494, 54, 35, INK)
    cv.ellipse(246, 490, 47, 29, POT_HI)
    cv.ellipse(246, 488, 38, 21, BROTH)
    cv.thick([(272, 512), (262, 630), (254, 756)], 16, 11, BROTH)
    cv.thick([(272, 512), (262, 630), (254, 756)], 6, 5, BROTH_HI)
    cv.disc(252, 788, 18, BROTH_HI)
    cv.disc(224, 802, 11, BROTH)
    cv.disc(278, 804, 10, BROTH)

    # 3 halved egg held out left, clear of the broth stream
    tx, ty = tips['egg']
    egg_half(cv, tx - 34, ty - 40, 56)

    # 4 spring-onion shower falling into the pot
    tx, ty = tips['onion']
    for i, (dx, dy) in enumerate(((30, 34), (58, 56), (22, 74), (74, 88),
                                  (44, 106), (84, 116))):
        cv.disc(tx + dx, ty + dy, 12, GREEN if i % 2 == 0 else GREEN_D)
        cv.disc(tx + dx, ty + dy, 5, CREAM)
    cv.disc(tx, ty - 10, 20, GREEN)
    cv.disc(tx - 17, ty + 2, 15, GREEN_D)
    cv.disc(tx + 17, ty + 2, 15, GREEN)

    # 5 fan blowing the steam sideways (top-right)
    tx, ty = tips['fan']
    cv.polygon([(tx, ty)] + arc_pts(tx, ty, 108, 108,
                                    -math.pi * 0.94, -math.pi * 0.06, 24), INK)
    cv.polygon([(tx, ty)] + arc_pts(tx, ty, 99, 99,
                                    -math.pi * 0.92, -math.pi * 0.08, 24),
               (255, 238, 202))
    for k in range(7):
        a = -math.pi * (0.90 - k * 0.133)
        cv.thick([(tx, ty), (tx + 93 * math.cos(a), ty + 93 * math.sin(a))],
                 6, 5, WOOD)
    cv.disc(tx + 2, ty - 55, 24, SCARF)

    # 6 lifted pot lid with a steam burst
    tx, ty = tips['lid']
    steam_curl(cv, tx - 34, ty + 74, 122, 38, w=15)
    steam_curl(cv, tx + 30, ty + 80, 142, 54, w=13)
    cv.ellipse(tx, ty - 8, 104, 39, INK)
    cv.ellipse(tx, ty - 15, 95, 34, POT_HI)
    cv.ellipse(tx - 28, ty - 26, 41, 15, (196, 206, 226))
    cv.disc(tx, ty - 46, 19, INK)
    cv.disc(tx, ty - 48, 14, WOOD_L)
    for dx, dy in ((-66, 38), (-22, 58), (28, 54), (68, 34)):
        cv.disc(tx + dx, ty + dy, 9, BROTH_HI)

    # 7 serving bowl held out to the right, steaming
    tx, ty = tips['serve']
    bowl(cv, tx + 8, ty - 52, 110)
    egg_half(cv, tx - 28, ty - 62, 34)
    cv.polygon([(tx + 52, ty - 104), (tx + 94, ty - 95), (tx + 89, ty - 50),
                (tx + 47, ty - 55)], NORI)
    for gx in (tx + 18, tx + 40):
        cv.disc(gx, ty - 52, 9, GREEN)
    steam_curl(cv, tx - 4, ty - 108, 104, 28, w=13)

    # 8 service bell on the counter, tentacle tip just rung it
    bx, by = 884, 806
    cv.ellipse(bx, by, 66, 17, INK)
    cv.polygon(arc_pts(bx, by - 4, 59, 55, math.pi, 2 * math.pi) +
               [(bx + 59, by - 4)], INK)
    cv.polygon(arc_pts(bx, by - 7, 51, 48, math.pi, 2 * math.pi) +
               [(bx + 51, by - 7)], BELL)
    cv.ellipse(bx - 18, by - 39, 16, 11, (255, 228, 142))
    cv.disc(bx, by - 62, 13, BELL_D)
    for r in (80, 106):
        cv.thick(arc_pts(bx, by - 26, r, r * 0.82,
                         -math.pi * 0.42, -math.pi * 0.12, 16), 8, 6, BELL)

    # steam from the giant pot: short soft puffs hugging the broth,
    # never tall white ribbons that read as extra tentacles
    steam_curl(cv, 420, 762, 78, -30, w=12)
    steam_curl(cv, 632, 762, 104, 46, w=13)
    steam_curl(cv, 512, 766, 70, 12, w=11)


# ---------------------------------------------------------------- output
def downsample(buf):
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
    rows = downsample(cv.buf)
    # Output gate: $MAKEFUN_OUTPUT_DIR/entry.png is the judge's file;
    # /output/entry.png is the kit fallback.  Write the primary first,
    # then the fallback too when it is a different place and writable.
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    primary = os.path.join(out_dir, "entry.png") if out_dir \
        else "/output/entry.png"
    folder = os.path.dirname(os.path.abspath(primary))
    os.makedirs(folder, exist_ok=True)
    size = write_png(primary, rows)
    print(f"wrote {primary} ({size} bytes, 1024x1024)")
    fallback = "/output/entry.png"
    if os.path.abspath(fallback) != os.path.abspath(primary):
        try:
            os.makedirs("/output", exist_ok=True)
            write_png(fallback, rows)
            print(f"wrote {fallback} (fallback)")
        except OSError:
            pass


if __name__ == "__main__":
    main()
