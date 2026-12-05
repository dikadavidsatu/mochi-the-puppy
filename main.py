#!/usr/bin/env python3
"""Mochi the puppy -- one cute puppy image, drawn entirely with code.

A tiny span rasterizer (stdlib only, no network, no randomness beyond a
fixed seed) paints a chibi puppy sitting in spring grass: oversized head,
floppy caramel ears, glossy eyes, pink tongue, oversized front paws with
pads, a teal collar with a heart tag, flowers and floating hearts.
Writes a deterministic 1024x1024 PNG to /output/entry.png
(or $MAKEFUN_OUTPUT_DIR/entry.png), readable by everyone (0644).
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for soft edges
CW, CH = W * SS, H * SS
px = bytearray(CW * CH * 3)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def blend_span(y, x0, x1, color, alpha):
    """Alpha-blend a horizontal span on supersampled row y."""
    if y < 0 or y >= CH or alpha <= 0:
        return
    x0 = max(0, int(x0))
    x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    r, g, b = color
    base = y * CW * 3
    if alpha >= 255:
        row = bytes((r, g, b)) * (x1 - x0 + 1)
        px[base + x0 * 3: base + (x1 + 1) * 3] = row
        return
    a = alpha / 255.0
    ia = 1.0 - a
    for x in range(x0, x1 + 1):
        i = base + x * 3
        px[i] = int(px[i] * ia + r * a)
        px[i + 1] = int(px[i + 1] * ia + g * a)
        px[i + 2] = int(px[i + 2] * ia + b * a)


def ellipse(cx, cy, rx, ry, color, alpha=255, angle=0.0):
    """Filled (optionally rotated) ellipse in final-image coordinates."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    if angle == 0.0:
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if -1.0 <= dy <= 1.0:
                dx = rx * math.sqrt(1.0 - dy * dy)
                blend_span(y, cx - dx, cx + dx, color, alpha)
        return
    ca, sa = math.cos(angle), math.sin(angle)
    # Bounding box of the rotated ellipse.
    ex = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
    ey = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
    y0, y1 = int(cy - ey), int(cy + ey)
    # Quadratic form: ((dx*ca+dy*sa)/rx)^2 + ((-dx*sa+dy*ca)/ry)^2 = 1
    A = (ca / rx) ** 2 + (sa / ry) ** 2
    for y in range(y0, y1 + 1):
        dy = y - cy
        B = 2.0 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
        C = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1.0
        disc = B * B - 4.0 * A * C
        if disc < 0:
            continue
        root = math.sqrt(disc)
        blend_span(y, cx + (-B - root) / (2 * A), cx + (-B + root) / (2 * A),
                   color, alpha)


def circle(cx, cy, r, color, alpha=255):
    ellipse(cx, cy, r, r, color, alpha)


def ring(cx, cy, rx, ry, width, color, alpha=255, angle=0.0,
         a0=0.0, a1=2 * math.pi):
    """Ellipse outline (arc from a0 to a1) made of stamped discs."""
    steps = max(24, int(max(rx, ry) * abs(a1 - a0) * 0.85))
    ca, sa = math.cos(angle), math.sin(angle)
    for i in range(steps + 1):
        t = a0 + (a1 - a0) * i / steps
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        circle(cx + ex * ca - ey * sa, cy + ex * sa + ey * ca,
               width / 2.0, color, alpha)


def capsule(x0, y0, x1, y1, width, color, alpha=255):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 0.85))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2.0,
               color, alpha)


def bezier(p0, p1, p2, p3, width, color, alpha=255, taper=1.0):
    steps = 56
    for i in range(steps + 1):
        t = i / steps
        mt = 1 - t
        x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
             + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
        y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
             + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
        w = width * (1 - t + t * taper)
        circle(x, y, w / 2.0, color, alpha)


def polygon(points, color, alpha=255):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) / (y1 - y0) * (x1 - x0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            blend_span(y * SS, nodes[i] * SS, nodes[i + 1] * SS, color, alpha)
            blend_span(y * SS + 1, nodes[i] * SS, nodes[i + 1] * SS,
                       color, alpha)


def heart(cx, cy, size, color, alpha=255):
    circle(cx - size * 0.42, cy - size * 0.18, size * 0.46, color, alpha)
    circle(cx + size * 0.42, cy - size * 0.18, size * 0.46, color, alpha)
    polygon([(cx - size * 0.86, cy - size * 0.05),
             (cx + size * 0.86, cy - size * 0.05),
             (cx, cy + size * 0.95)], color, alpha)


def sparkle(cx, cy, size, color, alpha=220):
    polygon([(cx, cy - size), (cx + size * 0.22, cy - size * 0.22),
             (cx + size, cy), (cx + size * 0.22, cy + size * 0.22),
             (cx, cy + size), (cx - size * 0.22, cy + size * 0.22),
             (cx - size, cy), (cx - size * 0.22, cy - size * 0.22)],
            color, alpha)


class Rng:
    """Tiny deterministic LCG so every run paints identical bytes."""

    def __init__(self, seed):
        self.state = seed

    def next(self):
        self.state = (self.state * 6364136223846793005
                      + 1442695040888963407) % (1 << 64)
        return (self.state >> 33) / float(1 << 31)

    def between(self, lo, hi):
        return lo + (hi - lo) * self.next()


# Palette -----------------------------------------------------------------
CREAM = (255, 246, 231)
CREAM_SH = (244, 224, 196)
TAN = (222, 164, 106)
TAN_D = (188, 124, 72)
CARAMEL = (158, 96, 54)
CARAMEL_D = (122, 70, 38)
INK = (58, 38, 28)
PINK = (248, 150, 160)
PINK_D = (232, 104, 124)
BLUSH = (252, 170, 165)
TEAL = (64, 170, 168)
TEAL_D = (42, 128, 130)
GOLD = (250, 196, 84)
WHITE = (255, 255, 255)


def background():
    top, mid, low = (255, 240, 214), (255, 222, 196), (214, 238, 205)
    for y in range(H):
        t = y / (H - 1)
        if t < 0.62:
            u = t / 0.62
            c = tuple(clamp(top[i] + (mid[i] - top[i]) * u) for i in range(3))
        else:
            u = (t - 0.62) / 0.38
            c = tuple(clamp(mid[i] + (low[i] - mid[i]) * u) for i in range(3))
        blend_span(y * SS, 0, CW - 1, c, 255)
        blend_span(y * SS + 1, 0, CW - 1, c, 255)
    # Sun halo behind the puppy, in soft concentric bands.
    for r, c in ((468, (255, 238, 214)), (424, (255, 243, 222)),
                 (380, (255, 248, 231)), (340, (255, 251, 240))):
        circle(512, 452, r, c)
    # Distant soft hills.
    ellipse(150, 1010, 430, 190, (205, 232, 188))
    ellipse(900, 1020, 460, 205, (196, 228, 182))
    ellipse(512, 1085, 640, 215, (168, 214, 152), 255)
    ellipse(512, 1115, 640, 215, (158, 208, 146))


def scenery(rng):
    # Soft polka dots drifting in the warm sky.
    for _ in range(46):
        x, y = rng.between(20, 1004), rng.between(20, 760)
        if math.hypot(x - 512, y - 452) > 430:
            circle(x, y, rng.between(4, 10), (255, 255, 255), 90)
    # Floating hearts and sparkles.
    heart(150, 190, 30, PINK, 200)
    heart(882, 150, 24, PINK_D, 180)
    heart(918, 330, 17, PINK, 160)
    heart(96, 392, 16, PINK_D, 150)
    for cx, cy, s in ((238, 110, 17), (790, 250, 14), (120, 560, 12),
                      (908, 540, 15), (690, 92, 12), (330, 66, 11)):
        sparkle(cx, cy, s, (255, 205, 92), 215)
    # Paw-print trail in the grass.
    for cx, cy, s, a in ((120, 930, 15, 90), (196, 968, 13, 80),
                          (842, 946, 14, 85), (902, 902, 12, 75)):
        ellipse(cx, cy, s, s * 0.8, (120, 170, 105), a)
        for dx in (-1.05, -0.36, 0.36, 1.05):
            circle(cx + dx * s, cy - s * 1.05, s * 0.34, (120, 170, 105), a)
    # Grass blades.
    for _ in range(150):
        x = rng.between(8, 1016)
        y = rng.between(852, 1018)
        h = rng.between(16, 44) * (0.55 + (y - 852) / 166)
        lean = rng.between(-9, 9)
        shade = rng.between(0, 1)
        c = (clamp(96 + 46 * shade), clamp(168 + 42 * shade),
             clamp(92 + 34 * shade))
        capsule(x, y, x + lean, y - h, 4.5, c, 205)
    # Little flowers with five petals.
    spots = [(86, 866), (176, 904), (262, 958), (742, 962), (838, 908),
             (934, 862), (64, 972), (962, 966), (330, 986), (694, 990)]
    petal_cols = [(255, 183, 197), (255, 255, 255), (255, 214, 140),
                  (196, 181, 253)]
    for i, (cx, cy) in enumerate(spots):
        col = petal_cols[i % len(petal_cols)]
        for k in range(5):
            t = -math.pi / 2 + k * 2 * math.pi / 5
            circle(cx + 13 * math.cos(t), cy + 13 * math.sin(t), 11, col, 240)
        circle(cx, cy, 8, GOLD, 255)
        circle(cx - 2, cy - 2, 3, (255, 226, 140), 255)


def fur_strokes(rng, cx, cy, rx, ry, color, count, alpha, length=12):
    """Short directional strokes clipped to an ellipse: soft fur texture."""
    for _ in range(count):
        t = rng.between(0, 2 * math.pi)
        rr = math.sqrt(rng.next())
        x = cx + rx * rr * math.cos(t)
        y = cy + ry * rr * math.sin(t)
        ang = math.atan2(y - cy, x - cx) + rng.between(-0.5, 0.5)
        ln = length * rng.between(0.6, 1.25)
        capsule(x, y, x + ln * math.cos(ang), y + ln * math.sin(ang),
                2.7, color, alpha)


def puppy(rng):
    # Ground shadow.
    for rx, ry, a in ((330, 62, 42), (292, 52, 52), (248, 42, 60)):
        ellipse(512, 946, rx, ry, (86, 130, 84), a)

    # Wagging tail curling out to the right, cream tip held high.
    bezier((712, 848), (856, 852), (922, 742), (896, 612), 72, TAN)
    bezier((880, 676), (900, 640), (898, 622), (896, 612), 62, CREAM)
    fur_strokes(rng, 856, 770, 36, 70, (210, 152, 96), 12, 255)

    # Body: a round sitting loaf.
    ellipse(512, 800, 262, 216, TAN)
    ellipse(500, 782, 238, 192, (228, 174, 116))
    ellipse(512, 846, 158, 138, CREAM)          # belly
    ellipse(512, 862, 132, 112, (255, 250, 240))
    fur_strokes(rng, 512, 800, 240, 196, (210, 152, 96), 70, 255)
    fur_strokes(rng, 512, 846, 140, 120, (246, 230, 206), 36, 255)

    # Hind feet peeking out at the sides.
    for sx in (-1, 1):
        ellipse(512 + sx * 268, 918, 92, 54, TAN, 255, sx * -0.18)
        ellipse(512 + sx * 276, 908, 76, 42, (232, 182, 124), 255,
                sx * -0.18)
        ellipse(512 + sx * 292, 922, 34, 20, (240, 198, 148), 255,
                sx * -0.18)                      # hind paw pad hint

    # Floppy ears behind the head.
    for sx in (-1, 1):
        ellipse(512 + sx * 292, 452, 118, 238, CARAMEL, 255, sx * 0.30)
        ellipse(512 + sx * 300, 470, 96, 208, (140, 84, 46), 255, sx * 0.30)
        ellipse(512 + sx * 278, 446, 84, 196, (176, 112, 66), 255,
                sx * 0.30)
        ellipse(512 + sx * 262, 470, 52, 150, (198, 134, 88), 255,
                sx * 0.30)                       # inner ear glow
        fur_strokes(rng, 512 + sx * 288, 462, 88, 205, (146, 88, 50), 46,
                    255, length=20)

    # The big head.
    ellipse(512, 438, 336, 298, CREAM_SH)
    ellipse(512, 428, 336, 298, CREAM)
    ellipse(478, 392, 286, 248, (255, 250, 241))
    # Caramel patch over the viewer's left eye.
    ellipse(368, 402, 148, 158, TAN, 255, -0.25)
    ellipse(356, 388, 118, 128, (232, 182, 124), 255, -0.25)
    fur_strokes(rng, 366, 400, 128, 138, (214, 158, 102), 30, 255)
    # A pink bow clipped to the viewer's right ear.
    bx, by = 762, 238
    polygon([(bx, by), (bx - 62, by - 34), (bx - 58, by + 36)], PINK_D)
    polygon([(bx, by), (bx + 62, by - 34), (bx + 58, by + 36)], PINK_D)
    polygon([(bx, by), (bx - 50, by - 24), (bx - 46, by + 26)], PINK)
    polygon([(bx, by), (bx + 50, by - 24), (bx + 46, by + 26)], PINK)
    circle(bx, by, 17, PINK_D)
    circle(bx - 5, by - 5, 6, (255, 195, 202))

    # Blush cheeks.
    for sx in (-1, 1):
        ellipse(512 + sx * 228, 556, 62, 36, BLUSH, 150, sx * -0.15)
        ellipse(512 + sx * 228, 552, 42, 24, PINK, 110, sx * -0.15)
        for k in range(3):                       # blush hatch marks
            capsule(512 + sx * (206 + k * 22), 544,
                    512 + sx * (196 + k * 22), 562, 5, PINK_D, 120)

    # Muzzle.
    ellipse(512, 574, 158, 112, (255, 252, 246))
    ellipse(512, 560, 138, 92, WHITE, 220)
    # Freckles.
    for sx in (-1, 1):
        for dx, dy in ((86, -6), (108, 8), (70, 14)):
            circle(512 + sx * dx, 566 + dy, 4.5, TAN_D, 150)

    # Tongue first (mouth line crosses over its top).
    ellipse(512, 650, 46, 58, PINK_D)
    ellipse(512, 642, 42, 54, PINK)
    ellipse(512, 626, 30, 34, (255, 178, 186))
    capsule(512, 612, 512, 678, 6, PINK_D, 170)
    circle(496, 622, 9, (255, 205, 210), 200)

    # Nose: a soft heart-ish blob with a shine.
    ellipse(512, 528, 47, 34, (96, 54, 44))
    ellipse(512, 520, 42, 28, (122, 72, 58))
    polygon([(472, 538), (552, 538), (512, 578)], (110, 64, 52))
    ellipse(494, 512, 15, 9, (255, 220, 205), 230, -0.5)
    circle(528, 518, 5, (255, 235, 225), 200)
    # Mouth: two happy arcs from under the nose.
    capsule(512, 566, 512, 592, 7, INK, 220)
    ring(466, 586, 47, 34, 7, INK, 220, a0=math.pi * 0.05,
         a1=math.pi * 0.72)
    ring(558, 586, 47, 34, 7, INK, 220, a0=math.pi * 0.28,
         a1=math.pi * 0.95)

    # Eyes: huge, glossy, with lashes and brows.
    for sx in (-1, 1):
        ex = 512 + sx * 140
        ellipse(ex, 428, 60, 76, INK)
        ellipse(ex, 434, 52, 67, (74, 44, 30))
        ellipse(ex, 452, 40, 48, (112, 66, 38), 190)     # iris warmth
        ellipse(ex, 470, 30, 30, (150, 94, 52), 150)
        circle(ex - 18, 398, 17, WHITE)                  # main highlight
        circle(ex + 16, 462, 9, WHITE, 235)
        circle(ex + 22, 410, 6, (255, 240, 220), 220)
        ring(ex, 428, 60, 76, 8, INK, 235, a0=math.pi * 1.08,
             a1=math.pi * 1.92)                          # upper lid line
        for k, ang in enumerate((2.55, 2.85, 3.15)):     # lashes
            lx = ex + sx * 56 * math.cos(ang - math.pi / 2)
            capsule(ex + sx * (50 + k * 4), 372 + k * 13,
                    ex + sx * (76 + k * 6), 356 + k * 16, 8, INK, 235)
        # Raised happy brow.
        ring(ex, 330, 58, 30, 11, CARAMEL, 210,
             a0=math.pi * 1.15, a1=math.pi * 1.85)

    # Collar with a gold heart tag (over body, under chin).
    ring(512, 668, 196, 92, 34, TEAL_D, 255, a0=math.pi * 0.08,
         a1=math.pi * 0.92)
    ring(512, 660, 196, 92, 30, TEAL, 255, a0=math.pi * 0.08,
         a1=math.pi * 0.92)
    for k in range(9):                                   # collar dots
        t = math.pi * (0.16 + 0.085 * k)
        circle(512 + 196 * math.cos(t), 660 + 92 * math.sin(t), 6,
               (255, 255, 255), 190)
    circle(512, 764, 17, GOLD)
    heart(512, 762, 15, (232, 160, 52))
    circle(505, 754, 5, (255, 236, 180))

    # Oversized front paws facing the viewer, pink pads up.
    for sx in (-1, 1):
        px_ = 512 + sx * 148
        ellipse(px_, 884, 104, 92, TAN)
        ellipse(px_, 872, 92, 80, (232, 182, 124))
        ellipse(px_, 906, 62, 46, CREAM, 235)
        ellipse(px_, 918, 40, 28, PINK, 235)             # main pad
        ellipse(px_ - 12, 908, 16, 10, (255, 190, 198), 220, -0.4)
        for k, dx in enumerate((-50, 0, 50)):            # toe beans
            ty = 848 + (12 if k == 1 else 0)
            ellipse(px_ + dx, ty, 19, 24, PINK, 235)
            ellipse(px_ + dx - 6, ty - 8, 8, 10, (255, 195, 202), 220)
        fur_strokes(rng, px_, 884, 88, 76, (214, 158, 102), 18, 255)


def downsample():
    """Box-downsample the supersampled canvas to 1024x1024 RGB rows."""
    rows = []
    for y in range(H):
        row = bytearray(W * 3)
        for x in range(W):
            i00 = ((y * SS) * CW + x * SS) * 3
            for c in range(3):
                s = (px[i00 + c] + px[i00 + 3 + c]
                     + px[i00 + CW * 3 + c] + px[i00 + CW * 3 + 3 + c])
                row[x * 3 + c] = s // 4
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    rng = Rng(20261206)
    background()
    scenery(rng)
    puppy(rng)
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    try:
        os.chmod(out_dir, 0o755)
    except OSError:
        pass
    target = os.path.join(out_dir, "entry.png")
    size = write_png(target, downsample())
    print(f"wrote {target} ({size} bytes, {W}x{H})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
