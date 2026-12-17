#!/usr/bin/env python3
"""A golden retriever, an exploded sofa cushion, and total innocence.

Pure-stdlib deterministic cartoon renderer. Draws at 2x and box-downsamples
for clean edges, then writes a 1024x1024 PNG.
"""
import math, os, random, struct, zlib

S = 2                 # supersampling factor
W = H = 1024 * S
OUT = 1024

# palette
INK    = (58, 36, 21)
WALL_T = (250, 238, 214); WALL_B = (243, 222, 188)
FLOOR_T= (196, 138, 88);  FLOOR_B= (160, 102, 60)
RUG    = (196, 84, 62);   RUG_IN = (222, 154, 84)
SOFA_D = (13, 58, 41);    SOFA   = (24, 92, 64)
SOFA_L = (42, 128, 92);   SOFA_XL= (74, 160, 118)
CRATER = (16, 34, 27)
GOLD_D = (176, 105, 38);  GOLD   = (232, 164, 74)
GOLD_L = (249, 201, 120); CREAM  = (255, 230, 178)
FLUFF  = (255, 248, 232); FLUFF_S= (233, 214, 182)
FLUFF_L= (196, 168, 132)
WOOD_D = (110, 66, 38)

buf = bytearray(W * H * 3)
TS, TX, TY = 1.0, 0.0, 0.0   # optional composition transform (variant C)

def _span(y, x0, x1, col, alpha=255):
    if y < 0 or y >= H: return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0: return
    i = (y * W + x0) * 3; n = (x1 - x0 + 1)
    if alpha >= 255:
        buf[i:i + n * 3] = bytes(col) * n
    else:
        a = alpha / 255.0; ia = 1 - a
        r, g, b = col
        for k in range(i, i + n * 3, 3):
            buf[k]   = int(buf[k]   * ia + r * a)
            buf[k+1] = int(buf[k+1] * ia + g * a)
            buf[k+2] = int(buf[k+2] * ia + b * a)

def P(x, y): return (x * S, y * S)

def fill_poly(pts, col, alpha=255):
    pts = [((x * TS + TX) * S, (y * TS + TY) * S) for x, y in pts]
    ys = [p[1] for p in pts]
    y0, y1 = max(0, int(min(ys))), min(H - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        yc = y + 0.5; xs = []
        for i in range(n):
            x1, yy1 = pts[i]; x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(y, xs[i], xs[i + 1], col, alpha)

def fill_ellipse(cx, cy, rx, ry, col, alpha=255, rot=0.0):
    cx, cy = (cx * TS + TX) * S, (cy * TS + TY) * S
    rx, ry = rx * TS * S, ry * TS * S
    cr, sr = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * cr) ** 2 + (ry * sr) ** 2)
    exty = math.sqrt((rx * sr) ** 2 + (ry * cr) ** 2)
    for y in range(max(0, int(cy - exty)), min(H - 1, int(cy + exty)) + 1):
        dy = y + 0.5 - cy
        # solve quadratic for x extent of rotated ellipse on this row
        A = (cr / rx) ** 2 + (sr / ry) ** 2
        B = 2 * dy * sr * cr * (1 / rx**2 - 1 / ry**2)
        C = dy * dy * ((sr / rx) ** 2 + (cr / ry) ** 2) - 1
        disc = B * B - 4 * A * C
        if disc < 0: continue
        sq = math.sqrt(disc)
        _span(y, cx + (-B - sq) / (2 * A), cx + (-B + sq) / (2 * A), col, alpha)

def ellipse_pts(cx, cy, rx, ry, rot=0.0, n=48, a0=0.0, a1=2 * math.pi):
    cr, sr = math.cos(rot), math.sin(rot); out = []
    for i in range(n + 1):
        t = a0 + (a1 - a0) * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
    return out

def stroke(pts, width, col, alpha=255, closed=False):
    if closed: pts = list(pts) + [pts[0]]
    hw = width / 2
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1
        nx, ny = -dy / L * hw, dx / L * hw
        fill_poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
        fill_ellipse(x1, y1, hw, hw, col, alpha)
    fill_ellipse(pts[-1][0], pts[-1][1], hw, hw, col, alpha)

def shape(pts, col, ow=5, oc=INK, alpha=255):
    fill_poly(pts, col, alpha)
    if ow: stroke(pts, ow, oc, closed=True)

def eshape(cx, cy, rx, ry, col, ow=5, oc=INK, rot=0.0, alpha=255):
    fill_ellipse(cx, cy, rx, ry, col, alpha, rot)
    if ow: stroke(ellipse_pts(cx, cy, rx, ry, rot), ow, oc)

def rrect(x, y, w, h, r):
    pts = []
    for cx, cy, a0 in [(x+w-r, y+r, -90), (x+w-r, y+h-r, 0),
                       (x+r, y+h-r, 90), (x+r, y+r, 180)]:
        for i in range(9):
            t = math.radians(a0 + 90 * i / 8)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    return pts

def bez(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n; u = 1 - t
        out.append((u**3*p0[0] + 3*u*u*t*p1[0] + 3*u*t*t*p2[0] + t**3*p3[0],
                    u**3*p0[1] + 3*u*u*t*p1[1] + 3*u*t*t*p2[1] + t**3*p3[1]))
    return out

def smooth(pts, closed=True):
    """Catmull-Rom through pts."""
    out = []; n = len(pts)
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        p0 = pts[(i - 1) % n]; p1 = pts[i % n]
        p2 = pts[(i + 1) % n]; p3 = pts[(i + 2) % n]
        for j in range(8):
            t = j / 8; t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * ((2*p1[k]) + (-p0[k]+p2[k])*t +
                        (2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*t2 +
                        (-p0[k]+3*p1[k]-3*p2[k]+p3[k])*t3) for k in (0, 1)))
    return out

def blob_pts(cx, cy, r, seed, squash=0.82, jag=0.34):
    rnd = random.Random(seed); pts = []; n = 11
    for i in range(n):
        t = 2 * math.pi * i / n
        rr = r * (1 + rnd.uniform(-jag, jag))
        pts.append((cx + rr * math.cos(t), cy + rr * squash * math.sin(t)))
    return smooth(pts)

def fluff(cx, cy, r, seed, squash=0.82):
    """Cottony stuffing: overlapping soft lobes, gentle shade, wispy fibres."""
    rnd = random.Random(seed)
    lobes = [(0, 0, 0.78)]
    for i in range(6):
        a = 2 * math.pi * i / 6 + rnd.uniform(-0.35, 0.35)
        d = rnd.uniform(0.42, 0.66) * r
        lobes.append((d * math.cos(a), d * squash * math.sin(a),
                      rnd.uniform(0.40, 0.58)))
    # soft drop shade under the whole clump
    for dx, dy, lr in lobes:
        fill_ellipse(cx + dx + r*0.08, cy + dy + r*0.15, lr*r, lr*r*squash,
                     FLUFF_S, 170)
    for dx, dy, lr in lobes:
        fill_ellipse(cx + dx, cy + dy, lr*r, lr*r*squash, FLUFF)
    # shaded underside + bright crown
    fill_ellipse(cx + r*0.10, cy + r*0.34*squash, r*0.66, r*0.40*squash,
                 FLUFF_S, 120)
    fill_ellipse(cx - r*0.16, cy - r*0.26*squash, r*0.52, r*0.34*squash,
                 (255, 255, 250), 190)
    # short curved fibres, low contrast
    for _ in range(max(3, int(r / 11))):
        a = rnd.uniform(0, 6.28); d = rnd.uniform(0.05, 0.55) * r
        x, y = cx + d * math.cos(a), cy + d * squash * math.sin(a)
        ln = rnd.uniform(0.18, 0.34) * r; aa = a + rnd.uniform(-0.6, 0.6)
        stroke(bez((x, y), (x + ln*0.4*math.cos(aa-0.6), y + ln*0.4*math.sin(aa-0.6)),
                   (x + ln*0.7*math.cos(aa+0.6), y + ln*0.7*math.sin(aa+0.6)),
                   (x + ln*math.cos(aa), y + ln*math.sin(aa)), 10),
               2.0, FLUFF_L, 85)
    # a few broken rim arcs so the clump reads against the wall
    for i in range(5):
        a0 = rnd.uniform(0, 6.28)
        stroke(ellipse_pts(cx, cy, r*0.96, r*0.96*squash,
                           a0=a0, a1=a0 + rnd.uniform(0.5, 1.0), n=12),
               2.6, FLUFF_L, 105)

def grad_rect(y0, y1, c0, c1, x0=0, x1=1024):
    for y in range(y0, y1):
        t = (y - y0) / max(1, y1 - y0)
        col = tuple(int(c0[k] + (c1[k] - c0[k]) * t) for k in range(3))
        fill_poly([(x0, y), (x1, y), (x1, y + 1), (x0, y + 1)], col)

# ---------------------------------------------------------------- scene
def draw_room():
    grad_rect(0, 712, WALL_T, WALL_B)
    grad_rect(712, 1024, FLOOR_T, FLOOR_B)
    # skirting
    fill_poly([(0, 694), (1024, 694), (1024, 716), (0, 716)], (238, 220, 192))
    stroke([(0, 694), (1024, 694)], 3, (203, 176, 140))
    # floor boards
    for i, y in enumerate(range(748, 1024, 46)):
        stroke([(0, y), (1024, y)], 3, WOOD_D, 90)
    rnd = random.Random(5)
    for _ in range(26):
        y = rnd.uniform(724, 1010); x = rnd.uniform(0, 900)
        stroke([(x, y), (x + rnd.uniform(60, 150), y)], 2.4, WOOD_D, 55)
    # rug
    fill_ellipse(512, 918, 430, 96, RUG)
    stroke(ellipse_pts(512, 918, 430, 96), 5, (150, 58, 42))
    fill_ellipse(512, 918, 372, 76, RUG_IN)
    fill_ellipse(512, 918, 300, 56, RUG)
    # tilted picture: a portrait of the sofa in happier times
    cx, cy, ang = 196, 196, math.radians(-7)
    def rot(pts):
        return [(cx + (x-cx)*math.cos(ang) - (y-cy)*math.sin(ang),
                 cy + (x-cx)*math.sin(ang) + (y-cy)*math.cos(ang)) for x, y in pts]
    shape(rot(rrect(96, 104, 200, 184, 8)), (122, 78, 44), 5)
    shape(rot(rrect(114, 122, 164, 148, 5)), (246, 236, 210), 3)
    # mini intact sofa inside
    fill_poly(rot(rrect(138, 188, 116, 44, 12)), SOFA)
    fill_poly(rot(rrect(132, 218, 26, 40, 9)), SOFA_D)
    fill_poly(rot(rrect(234, 218, 26, 40, 9)), SOFA_D)
    fill_poly(rot(rrect(152, 224, 88, 26, 8)), SOFA_L)
    stroke(rot([(196, 192), (196, 248)]), 3, SOFA_D)
    fill_ellipse(*rot([(196, 168)])[0], 17, 15, GOLD)      # tiny proud dog head
    fill_ellipse(*rot([(196, 178)])[0], 10, 7, CREAM)
    # small wall lamp right, warm glow
    fill_ellipse(862, 196, 96, 96, (255, 224, 150), 70)
    stroke([(862, 96), (862, 150)], 5, WOOD_D)
    shape([(822, 210), (902, 210), (880, 148), (844, 148)], (232, 170, 80), 5)
    fill_ellipse(862, 214, 14, 10, (255, 240, 190))

def draw_sofa_back():
    # floor shadow
    fill_ellipse(512, 884, 452, 52, (90, 52, 30), 110)
    # back frame
    shape(rrect(118, 392, 788, 300, 46), SOFA, 6)
    shape(rrect(118, 392, 788, 70, 40), SOFA_L, 0)
    # three back cushions
    for i, x in enumerate((146, 398, 650)):
        shape(rrect(x, 420, 228, 238, 34), SOFA_L if i != 1 else SOFA, 5, SOFA_D)
        shape(rrect(x + 14, 434, 200, 90, 26), SOFA_XL, 0, alpha=90)
        for bx in (x + 62, x + 114, x + 166):
            for by in (486, 560):
                fill_ellipse(bx, by, 7, 7, SOFA_D)
                fill_ellipse(bx - 2, by - 2, 2.5, 2.5, SOFA_XL)
        # piping
        stroke(rrect(x + 9, 429, 210, 220, 28), 3, SOFA_XL, 140, closed=True)

def draw_seat_and_crater():
    # base / front rail
    shape(rrect(104, 712, 816, 128, 30), SOFA, 6)
    shape(rrect(104, 712, 816, 34, 16), SOFA_L, 0, alpha=120)
    stroke([(128, 800), (896, 800)], 4, SOFA_D, 160)
    # legs
    for x in (150, 842):
        shape([(x, 832), (x + 34, 832), (x + 28, 884), (x + 6, 884)], WOOD_D, 5)
    # intact side seat cushions
    for x in (150, 648):
        shape(rrect(x, 628, 226, 104, 30), SOFA_L, 5, SOFA_D)
        shape(rrect(x + 12, 640, 202, 44, 20), SOFA_XL, 0, alpha=100)
        stroke(rrect(x + 10, 638, 206, 84, 24), 3, SOFA_XL, 150, closed=True)
    # exploded centre: dark jagged crater
    crater = [(392, 646), (438, 622), (478, 648), (520, 618), (562, 646),
              (604, 624), (638, 656), (624, 700), (644, 736), (596, 724),
              (566, 752), (522, 728), (480, 754), (446, 726), (404, 744),
              (412, 700), (386, 682)]
    shape(crater, CRATER, 5)
    fill_poly([(x, y + 26) for x, y in crater[3:12]], (8, 22, 17), 160)
    # torn piping + stitching around the wound
    stroke(crater, 3, (240, 220, 180), 200, closed=True)
    # peeled fabric flaps hanging out
    flap_l = smooth([(404, 668), (352, 700), (338, 762), (382, 796),
                     (420, 748), (428, 700)])
    shape(flap_l, SOFA, 5)
    fill_poly(smooth([(404, 676), (366, 706), (362, 756), (392, 772),
                      (414, 726)]), (214, 196, 158), 255)   # pale lining
    flap_r = smooth([(626, 664), (684, 692), (700, 754), (652, 792),
                     (618, 742), (610, 698)])
    shape(flap_r, SOFA, 5)
    fill_poly(smooth([(624, 674), (666, 700), (674, 750), (644, 768),
                      (622, 722)]), (214, 196, 158), 255)
    # loose threads
    for x, y, dx in [(430, 640, -26), (600, 638, 30), (512, 626, 8)]:
        stroke(bez((x, y), (x + dx, y - 26), (x - dx, y - 44), (x + dx, y - 62)),
               2.6, (240, 220, 180))

def draw_arms():
    for x, flip in ((76, 1), (812, -1)):
        shape(rrect(x, 512, 136, 322, 44), SOFA, 6)
        eshape(x + 68, 524, 72, 46, SOFA_L, 5, SOFA_D)          # rolled top
        shape(rrect(x + 16, 560, 104, 240, 36), SOFA_L, 0, alpha=70)
        stroke(rrect(x + 14, 548, 108, 262, 38), 3, SOFA_XL, 130, closed=True)
        # a paw-print of fluff dust on the left arm: evidence
        if flip > 0:
            fill_ellipse(x + 66, 516, 17, 12, FLUFF, 200, rot=0.4)
            for dx, dy in [(-20, -12), (-7, -18), (7, -18), (20, -12)]:
                fill_ellipse(x + 66 + dx, 516 + dy, 6, 8, FLUFF, 200)

def burst_behind():
    """Stuffing erupting around the dog, behind the body."""
    spots = [(362, 500, 58), (344, 596, 64), (398, 668, 52),
             (662, 500, 58), (680, 596, 66), (630, 668, 52),
             (430, 404, 44), (596, 404, 44)]
    for i, (x, y, r) in enumerate(spots):
        fluff(x, y, r, 100 + i * 17)
    # radial spray strands from crater
    rnd = random.Random(31)
    for i in range(14):
        a = math.radians(180 + i * 13 + rnd.uniform(-5, 5))
        x0, y0 = 512 + 90 * math.cos(a), 640 + 60 * math.sin(a)
        x1, y1 = 512 + rnd.uniform(190, 300) * math.cos(a), 620 + rnd.uniform(190, 290) * math.sin(a)
        stroke(bez((x0, y0), ((x0+x1)/2, (y0+y1)/2 - 30),
                   ((x0+x1)/2, (y0+y1)/2 + 20), (x1, y1)), 3, FLUFF_L, 120)

def draw_dog(variant):
    turn = 1 if variant != 'B' else -1     # muzzle direction
    cx = 512
    # ---- tail: proud feathered curl over the LEFT seat cushion, fully visible
    tail = (bez((436, 694), (350, 736), (262, 724), (238, 648), 18) +
            bez((238, 648), (230, 596), (252, 556), (292, 540), 14) +
            bez((292, 540), (306, 592), (300, 640), (330, 674), 14) +
            bez((330, 674), (366, 692), (404, 688), (436, 694), 10))
    shape(tail, GOLD, 5)
    fill_poly(bez((400, 700), (330, 720), (272, 706), (258, 650), 14) +
              bez((258, 650), (254, 606), (268, 574), (290, 560), 10) +
              bez((290, 560), (296, 606), (296, 648), (322, 678), 10) +
              bez((322, 678), (352, 694), (380, 696), (400, 700), 8),
              GOLD_L, 150)
    for i in range(5):                      # feathering along the sweep
        x, y = 386 - i * 26, 692 - i * 6
        stroke(bez((x, y), (x - 22, y - 16), (x - 34, y - 34), (x - 30, y - 54)),
               3.4, GOLD_D, 150)
    # ---- haunches
    eshape(414, 684, 86, 92, GOLD, 5, rot=0.35)
    eshape(610, 684, 86, 92, GOLD, 5, rot=-0.35)
    eshape(398, 724, 62, 40, GOLD_L, 5, rot=0.2)     # hind paws
    eshape(626, 724, 62, 40, GOLD_L, 5, rot=-0.2)
    for sx in (372, 398, 424, 600, 626, 652):
        stroke([(sx, 706), (sx, 730)], 3.4, GOLD_D, 160)
    # ---- torso: chest out, sitting tall
    torso = smooth([(428, 470), (596, 470), (634, 590), (618, 712),
                    (512, 748), (406, 712), (390, 590)])
    shape(torso, GOLD, 6)
    chest = smooth([(462, 486), (562, 486), (584, 600), (548, 714),
                    (512, 730), (476, 714), (440, 600)])
    fill_poly(chest, CREAM, 235)
    # chest feathering: soft overlapping scallops, not a sweater pattern
    for i, y in enumerate(range(556, 696, 36)):
        wdt = 46 - abs(i - 2) * 5
        for sx in (-1, 1):
            stroke(bez((512 + sx * wdt, y), (512 + sx * wdt * 0.55, y + 22),
                       (512 + sx * 12, y + 24), (512, y + 8), 14),
                   3.2, GOLD_D, 72)
    # shoulder shading
    fill_poly(smooth([(428, 480), (470, 470), (452, 640), (404, 690),
                      (396, 580)]), GOLD_D, 90)
    fill_poly(smooth([(596, 480), (554, 470), (572, 640), (620, 690),
                      (628, 580)]), GOLD_D, 90)

    # ---- raised foreleg: the universal "wasn't me" stop gesture
    leg = smooth([(446, 540), (384, 492), (330, 424), (356, 392),
                  (404, 424), (458, 482), (478, 528)])
    shape(leg, GOLD, 5)
    eshape(332, 384, 54, 60, GOLD_L, 5, rot=-0.25)   # paw facing viewer
    fill_ellipse(332, 402, 25, 21, (196, 120, 92))   # main pad
    for dx, dy in [(-36, -28), (-13, -41), (13, -41), (36, -28)]:
        fill_ellipse(332 + dx, 384 + dy, 11, 14, (196, 120, 92))
    # ---- other foreleg sneaking behind, clutching torn green cloth
    leg2 = smooth([(578, 540), (636, 586), (668, 656), (640, 690),
                   (596, 660), (562, 596)])
    shape(leg2, GOLD, 5)
    # torn triangle of green upholstery dangling from the sneaky paw
    cloth = [(650, 662), (730, 646), (762, 692), (718, 706), (740, 762),
             (694, 734), (674, 784), (650, 722)]
    shape(cloth, SOFA, 5)
    fill_poly([(672, 676), (722, 664), (742, 694), (710, 704), (724, 744),
               (690, 720), (672, 752)], (214, 196, 158))
    stroke([(678, 688), (716, 678), (734, 700)], 3, (240, 220, 180), 220)
    for x, y in [(740, 762), (674, 784)]:            # dangling threads
        stroke(bez((x, y), (x - 8, y + 16), (x + 10, y + 26), (x, y + 40)),
               2.6, (240, 220, 180))
    eshape(648, 676, 40, 34, GOLD_L, 5, rot=0.4)     # paw gripping cloth
    for dx in (-18, 0, 18):
        stroke([(648 + dx, 656), (648 + dx, 682)], 3.4, GOLD_D, 170)

    # ---- head, turned away in a casual whistle; eyes betray him
    hx, hy = cx + 6 * turn, 356
    # far ear first
    ear_far = smooth([(hx + 78*turn, hy - 78), (hx + 138*turn, hy - 40),
                      (hx + 132*turn, hy + 66), (hx + 88*turn, hy + 108),
                      (hx + 58*turn, hy + 30)])
    shape(ear_far, GOLD_D, 5)
    # skull
    eshape(hx, hy, 128, 112, GOLD, 6)
    fill_ellipse(hx - 34*turn, hy - 52, 74, 48, GOLD_L, 150, rot=-0.3*turn)
    # near ear: long floppy, wavy feathered edge
    ear = smooth([(hx - 84*turn, hy - 84), (hx - 150*turn, hy - 30),
                  (hx - 138*turn, hy + 52), (hx - 158*turn, hy + 96),
                  (hx - 112*turn, hy + 128), (hx - 92*turn, hy + 88),
                  (hx - 104*turn, hy + 130), (hx - 66*turn, hy + 96),
                  (hx - 58*turn, hy + 10)])
    shape(ear, GOLD_D, 5)
    for i in range(4):
        x = hx - (96 + i * 12) * turn
        stroke(bez((x, hy - 40 + i * 8), (x - 14*turn, hy + 30),
                   (x + 8*turn, hy + 80), (x - 6*turn, hy + 118)),
               3.4, (140, 78, 28), 170)
    # forehead blaze
    fill_poly(smooth([(hx - 30*turn, hy - 108), (hx + 26*turn, hy - 104),
                      (hx + 40*turn, hy - 30), (hx - 6*turn, hy - 6),
                      (hx - 42*turn, hy - 44)]), GOLD_L, 200)
    # muzzle: long retriever snout pointing away
    muz = smooth([(hx + 30*turn, hy + 6), (hx + 118*turn, hy + 18),
                  (hx + 168*turn, hy + 52), (hx + 158*turn, hy + 96),
                  (hx + 96*turn, hy + 118), (hx + 34*turn, hy + 104),
                  (hx + 8*turn, hy + 56)])
    shape(muz, CREAM, 5)
    fill_poly(smooth([(hx + 60*turn, hy + 84), (hx + 140*turn, hy + 84),
                      (hx + 128*turn, hy + 112), (hx + 70*turn, hy + 112)]),
              GOLD_L, 160)
    # nose: big, black, glossy, fluff stuck to it
    nx, ny = hx + 156*turn, hy + 58
    eshape(nx, ny, 34, 27, (34, 26, 24), 4, rot=0.25*turn)
    fill_ellipse(nx - 10*turn, ny - 10, 11, 7, (255, 255, 255), 230, rot=-0.4*turn)
    fill_ellipse(nx + 8*turn, ny + 8, 6, 5, (120, 110, 105), 200)
    fluff(nx - 26*turn, ny - 26, 20, 777, 0.9)
    # whistling mouth: tiny O + puffed cheek + music-less air puffs
    mx, my = hx + 128*turn, hy + 104
    eshape(mx, my, 13, 15, (120, 52, 40), 4)
    fill_ellipse(mx, my, 6, 8, (70, 28, 22))
    stroke(bez((hx + 60*turn, hy + 108), (hx + 92*turn, hy + 124),
               (hx + 112*turn, hy + 118), (mx - 14*turn, my + 4)), 4, INK)
    fill_ellipse(hx + 66*turn, hy + 78, 34, 26, GOLD_L, 130)   # puffed cheek
    for i, (dx, dy, r) in enumerate([(196, 84, 13), (228, 66, 10), (254, 44, 8)]):
        stroke(ellipse_pts(hx + dx*turn, hy + dy, r, r*0.8), 3, FLUFF_L, 180)
    # eyes: side-glance straight at the viewer, brows sky-high
    for ex, ey, er in [(hx - 52*turn, hy - 18, 21), (hx + 44*turn, hy - 22, 19)]:
        eshape(ex, ey, er, er * 1.18, (255, 252, 244), 4)
        px = ex - 9 * turn            # pupils slid toward viewer / away from muzzle
        fill_ellipse(px, ey + 3, er * 0.52, er * 0.62, (52, 32, 18))
        fill_ellipse(px - 4, ey - 4, 4.5, 4.5, (255, 255, 255))
        stroke(bez((ex - er, ey - er - 16), (ex - er*0.3, ey - er - 30),
                   (ex + er*0.5, ey - er - 30), (ex + er + 4, ey - er - 14)),
               6, INK)
    # guilty fluff: tuft on head + caught in near ear
    fluff(hx - 40*turn, hy - 112, 34, 555, 0.8)
    fluff(hx - 128*turn, hy + 66, 26, 556, 0.9)
    fluff(cx - 58, 512, 24, 557, 0.9)          # on the chest, too
    # raised paw redrawn in front of the ear so the gesture reads instantly
    eshape(332, 384, 54, 60, GOLD_L, 5, rot=-0.25)
    fill_ellipse(332, 402, 25, 21, (196, 120, 92))
    for dx, dy in [(-36, -28), (-13, -41), (13, -41), (36, -28)]:
        fill_ellipse(332 + dx, 384 + dy, 11, 14, (196, 120, 92))

def foreground():
    # flying pieces with motion arcs
    rnd = random.Random(2024)
    fly = [(196, 330, 34), (286, 240, 26), (742, 262, 30), (828, 360, 36),
           (150, 500, 28), (880, 520, 30), (660, 170, 22), (372, 158, 24)]
    for i, (x, y, r) in enumerate(fly):
        for k in range(2):
            a0 = math.radians(140 + (i % 3) * 26)
            stroke(ellipse_pts(x, y, r + 15 + k * 14, (r + 15 + k * 14) * 0.72,
                               a0=a0, a1=a0 + math.radians(62)),
                   3.2, FLUFF_L, 95 - k * 35)
        fluff(x, y, r, 900 + i * 23)
    # drifts piled on the floor in front of the sofa
    for i, (x, y, r) in enumerate([(196, 892, 92), (348, 930, 72),
                                   (676, 932, 76), (836, 888, 90),
                                   (512, 958, 66), (122, 826, 54), (906, 828, 56),
                                   (452, 900, 48), (584, 902, 50)]):
        fluff(x, y, r, 1200 + i * 31, squash=0.52)
    # paw-print trail through the drift, leading straight to the culprit
    trail = [(268, 978, 0.5), (356, 950, -0.4), (438, 972, 0.4),
             (470, 918, -0.3), (500, 884, 0.3)]
    for x, y, rot in trail:
        fill_ellipse(x, y, 20, 15, FLUFF_S, 255, rot=rot)
        fill_ellipse(x, y, 15, 10, (214, 190, 156), 255, rot=rot)
        for dx, dy in [(-20, -14), (-7, -20), (7, -20), (20, -14)]:
            fill_ellipse(x + dx, y + dy, 6, 8, (214, 190, 156), 255, rot=rot)
    # stray single feathers of stuffing on the rug
    for i in range(16):
        x, y = rnd.uniform(120, 904), rnd.uniform(846, 996)
        stroke(bez((x, y), (x + 14, y - 8), (x + 26, y + 4), (x + 38, y - 4)),
               3, FLUFF, 200)

def crater_lip():
    """Dark jagged wound + peeled flaps in FRONT of the haunches, so the
    exploded centre cushion reads even with the dog sitting in it."""
    lip = [(356, 706), (402, 682), (438, 710), (478, 686), (518, 712),
           (556, 688), (596, 712), (634, 688), (672, 710), (660, 752),
           (606, 738), (566, 764), (518, 742), (472, 766), (428, 742),
           (376, 756)]
    shape(lip, CRATER, 5)
    stroke(lip, 3, (240, 220, 180), 210, closed=True)
    for flap, lining in (
            ([(372, 710), (330, 736), (318, 788), (352, 772), (362, 806),
              (392, 756), (398, 722)],
             [(366, 728), (342, 748), (340, 780), (368, 762), (382, 736)]),
            ([(652, 710), (696, 734), (708, 786), (674, 770), (664, 804),
              (634, 754), (628, 722)],
             [(658, 728), (684, 746), (686, 778), (658, 760), (644, 736)])):
        shape(flap, SOFA, 5)
        fill_poly(lining, (214, 196, 158), 230)

def render(variant='A'):
    global buf, TS, TX, TY
    buf = bytearray(W * H * 3)
    TS, TX, TY = 1.0, 0.0, 0.0
    draw_room()
    draw_sofa_back()
    if variant == 'C':      # wider composition: dog ~44% of frame, sofa sings
        TS, TX, TY = 0.87, 512 * 0.13, 700 * 0.13
    burst_behind()
    TS, TX, TY = 1.0, 0.0, 0.0
    draw_seat_and_crater()
    draw_arms()
    if variant == 'C':
        TS, TX, TY = 0.87, 512 * 0.13, 700 * 0.13
    draw_dog('A' if variant == 'C' else variant)
    TS, TX, TY = 1.0, 0.0, 0.0
    crater_lip()
    # hind paws planted proudly on the wreckage
    eshape(402, 726, 58, 36, GOLD_L, 5, rot=0.2)
    eshape(622, 726, 58, 36, GOLD_L, 5, rot=-0.2)
    for sx in (378, 402, 426, 598, 622, 646):
        stroke([(sx, 710), (sx, 732)], 3.4, GOLD_D, 160)
    # fluff spilling over the crater lip, in front of haunches
    fluff(430, 736, 46, 2101, 0.6)
    fluff(596, 740, 48, 2102, 0.6)
    fluff(512, 760, 50, 2103, 0.55)
    foreground()
    # downsample 2x -> 1024
    out = bytearray(OUT * OUT * 3)
    for y in range(OUT):
        r0 = (2 * y) * W * 3; r1 = (2 * y + 1) * W * 3; o = y * OUT * 3
        for x in range(OUT):
            i0 = r0 + 6 * x; i1 = r1 + 6 * x; j = o + 3 * x
            out[j]   = (buf[i0]   + buf[i0+3] + buf[i1]   + buf[i1+3]) >> 2
            out[j+1] = (buf[i0+1] + buf[i0+4] + buf[i1+1] + buf[i1+4]) >> 2
            out[j+2] = (buf[i0+2] + buf[i0+5] + buf[i1+2] + buf[i1+5]) >> 2
    return bytes(out)

def write_png(path, rgb):
    raw = b''.join(b'\x00' + rgb[y*OUT*3:(y+1)*OUT*3] for y in range(OUT))
    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', OUT, OUT, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(raw, 9))
           + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    return len(png)

if __name__ == '__main__':
    variant = os.environ.get('VARIANT', 'A')
    dest = os.environ.get('OUT_PATH') or (
        '/output/entry.png' if os.path.isdir('/output') else 'entry.png')
    write_png(dest, render(variant))
