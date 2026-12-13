#!/usr/bin/env python3
"""The Cat Is Innocent.

A bold, flat illustration drawn entirely with the Python standard library:
a plump orange tabby sits prim and serene, eyes closed, chin raised --
at the end of a clear trail of white flour pawprints leading from a
tipped-over flour sack straight to its flour-white front paws.

Technique: a tiny software rasterizer (filled ellipses, polygons, thick
polylines/arcs) renders at 2x supersampling, box-downsamples to
1024x1024 for anti-aliasing, and writes a PNG with a minimal encoder
(zlib + struct). No third-party packages.
"""

import math
import os
import struct
import zlib

W = H = 1024          # final image size
SS = 2                # supersampling factor
SW, SH = W * SS, H * SS

# Palette -----------------------------------------------------------------
WALL_TOP = (23, 56, 63)       # dark teal
WALL_BOT = (30, 71, 76)
FLOOR = (18, 38, 43)          # darker charcoal-teal
FLOOR_LINE = (13, 30, 34)
SPOTLIGHT = (37, 82, 87)
SHADOW = (10, 26, 30)
OUTLINE = (16, 34, 38)        # deep teal-brown sticker outline
ORANGE = (232, 135, 58)
ORANGE_DARK = (196, 100, 34)
ORANGE_LIGHT = (245, 168, 92)
CREAM = (252, 238, 214)
PINK = (240, 140, 150)
PINK_DARK = (214, 105, 118)
FLOUR = (250, 246, 235)
FLOUR_SHADE = (226, 219, 200)
BURLAP = (201, 160, 107)
BURLAP_DARK = (166, 126, 76)
BURLAP_LIGHT = (222, 185, 134)
SACK_OPEN = (92, 66, 40)
INK = (74, 42, 24)            # facial features


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.px = bytearray(w * h * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(color) * n

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        """Filled ellipse; coords in final-image space."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        if rot == 0.0:
            y0, y1 = int(cy - ry), int(cy + ry)
            for y in range(y0, y1 + 1):
                t = (y - cy) / ry
                if abs(t) > 1:
                    continue
                dx = rx * math.sqrt(1.0 - t * t)
                self.span(y, int(cx - dx), int(cx + dx), color)
            return
        c, s = math.cos(rot), math.sin(rot)
        ex = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        ey = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        for y in range(int(cy - ey), int(cy + ey) + 1):
            if y < 0 or y >= self.h:
                continue
            for x in range(int(cx - ex), int(cx + ex) + 1):
                if x < 0 or x >= self.w:
                    continue
                dx, dy = x - cx, y - cy
                u = (dx * c + dy * s) / rx
                v = (-dx * s + dy * c) / ry
                if u * u + v * v <= 1.0:
                    i = (y * self.w + x) * 3
                    self.px[i:i + 3] = bytes(color)

    def polygon(self, points, color):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i]), int(xs[i + 1]), color)

    def thick_line(self, points, width, color):
        """Polyline with round joints/caps, stamped as circles."""
        r = width / 2.0
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            dist = math.hypot(x2 - x1, y2 - y1)
            steps = max(1, int(dist / max(1.0, r * 0.5)))
            for i in range(steps + 1):
                t = i / steps
                self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                             r, r, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
        pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
                cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.thick_line(pts, width, color)

    def gradient_wall(self, y_end, top, bottom):
        for y in range(0, int(y_end * SS)):
            t = y / (y_end * SS)
            color = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                          for i in range(3))
            self.span(y, 0, self.w - 1, color)


def bezier(p0, p1, p2, p3, n=200):
    pts = []
    for i in range(n + 1):
        t = i / n
        mt = 1 - t
        x = (mt**3 * p0[0] + 3 * mt*mt*t * p1[0]
             + 3 * mt*t*t * p2[0] + t**3 * p3[0])
        y = (mt**3 * p0[1] + 3 * mt*mt*t * p1[1]
             + 3 * mt*t*t * p2[1] + t**3 * p3[1])
        pts.append((x, y))
    return pts


def pawprint(cv, cx, cy, angle, scale, color=FLOUR):
    """One flour pawprint: main pad + four toes, rotated along travel."""
    c, s = math.cos(angle), math.sin(angle)

    def place(dx, dy, rx, ry):
        # local +x = direction of travel, +y = sideways; squash vertically
        # a little so prints lie on the floor plane.
        px = cx + (dx * c - dy * s) * scale
        py = cy + (dx * s + dy * c) * scale
        cv.ellipse(px, py, rx * scale, ry * scale, color, rot=angle)

    place(-6, 0, 13.5, 11)                    # main pad
    for dx, dy in ((12, -16), (19, -5.5), (19, 5.5), (12, 16)):
        place(dx, dy, 5.5, 7)                 # toes, clear dark gaps


def draw():
    cv = Canvas(SW, SH)

    # --- Room: teal wall, dark floor, soft spotlight behind the cat ---
    cv.gradient_wall(655, WALL_TOP, WALL_BOT)
    for y in range(int(655 * SS), SH):
        cv.span(y, 0, SW - 1, FLOOR)
    cv.polygon([(0, 655), (1024, 655), (1024, 668), (0, 668)], FLOOR_LINE)
    # floor boards, very subtle perspective seams
    for fx in (120, 340, 560, 780):
        cv.thick_line([(fx, 670), (fx - 60, 1024)], 3, FLOOR_LINE)
    cv.ellipse(750, 520, 300, 340, SPOTLIGHT)          # halo behind cat

    # --- Ground shadows ---
    cv.ellipse(215, 800, 215, 42, SHADOW)
    cv.ellipse(752, 932, 255, 42, SHADOW)

    # --- Tipped-over flour sack (left) ---
    # outline silhouette, then body lying on its side, mouth to the right
    cv.ellipse(198, 678, 168, 122, OUTLINE, rot=-0.32)
    cv.ellipse(198, 678, 156, 111, BURLAP, rot=-0.32)
    cv.ellipse(160, 640, 105, 72, BURLAP_LIGHT, rot=-0.32)   # lit top
    cv.ellipse(232, 722, 105, 58, BURLAP_DARK, rot=-0.32)    # shaded belly
    # end seam + wheat motif (no text) so it reads as a flour sack
    cv.arc(198, 678, 128, 94, 2.35, 3.95, 6, BURLAP_DARK)
    cv.thick_line([(150, 740), (196, 612)], 6, BURLAP_DARK)
    for i in range(4):
        t = i / 3
        gx, gy = 162 + 30 * t, 706 - 78 * t
        cv.ellipse(gx - 13, gy, 15, 8, BURLAP_DARK, rot=-0.7)
        cv.ellipse(gx + 13, gy, 15, 8, BURLAP_DARK, rot=0.7)
    cv.ellipse(196, 600, 9, 17, BURLAP_DARK, rot=0.35)
    # folded cuff + dark opening at the mouth (right end)
    cv.ellipse(330, 722, 50, 68, OUTLINE, rot=-0.85)
    cv.ellipse(330, 722, 41, 59, BURLAP_DARK, rot=-0.85)
    cv.ellipse(338, 730, 28, 45, SACK_OPEN, rot=-0.85)
    cv.ellipse(344, 738, 19, 34, FLOUR, rot=-0.85)           # flour inside
    for (x1, y1, x2, y2) in ((292, 668, 316, 694), (282, 706, 308, 722),
                              (292, 748, 316, 748)):
        cv.thick_line([(x1, y1), (x2, y2)], 5, BURLAP_DARK)  # neck wrinkles

    # --- Spilled flour pile pouring from the mouth ---
    cv.ellipse(388, 792, 112, 38, FLOUR_SHADE)
    cv.ellipse(384, 780, 98, 36, FLOUR)
    cv.ellipse(356, 758, 56, 28, FLOUR)
    cv.ellipse(418, 772, 44, 22, FLOUR)
    for (x, y, r) in ((300, 800, 16), (478, 798, 13), (520, 822, 9),
                      (452, 828, 8), (330, 828, 10)):
        cv.ellipse(x, y, r, r * 0.55, FLOUR)


    # --- The cat: prim, upright, serenely innocent (right) ---
    cx = 752
    # ears (outline, outer, inner)
    for sgn in (-1, 1):
        ear = [(cx + sgn * 138, 330), (cx + sgn * 108, 168),
               (cx + sgn * 22, 262)]
        cv.polygon([(x + sgn * 7, y - 8) for x, y in ear], OUTLINE)
        cv.polygon(ear, ORANGE)
        inner = [(cx + sgn * 112, 308), (cx + sgn * 100, 212),
                 (cx + sgn * 48, 268)]
        cv.polygon(inner, PINK)

    # body: plump sitting pear, haunches, cream chest
    cv.ellipse(cx, 692, 182, 252, OUTLINE)
    cv.ellipse(cx, 692, 170, 240, ORANGE)
    # tail curled around the feet (haunches drawn over its root)
    tail = [(cx + 188, 812), (cx + 202, 888), (cx + 138, 936),
            (cx + 44, 946), (cx - 6, 938)]
    cv.thick_line(tail, 58, OUTLINE)
    cv.thick_line(tail, 44, ORANGE)
    for (x, y) in ((cx + 196, 862), (cx + 152, 920), (cx + 66, 942)):
        cv.thick_line([(x, y - 19), (x, y + 19)], 14, ORANGE_DARK)
    cv.ellipse(cx - 138, 812, 78, 108, OUTLINE)
    cv.ellipse(cx + 138, 812, 78, 108, OUTLINE)
    cv.ellipse(cx - 138, 812, 68, 98, ORANGE)
    cv.ellipse(cx + 138, 812, 68, 98, ORANGE)
    cv.ellipse(cx, 700, 102, 178, CREAM)                      # chest patch
    # flank + haunch tabby stripes: short slashes on the orange
    for sgn in (-1, 1):
        for yy in (605, 668, 728):
            cv.thick_line([(cx + sgn * 158, yy), (cx + sgn * 122, yy + 26)],
                          13, ORANGE_DARK)
        for yy in (782, 838):
            cv.thick_line([(cx + sgn * 182, yy), (cx + sgn * 148, yy + 24)],
                          12, ORANGE_DARK)


    # head
    cv.ellipse(cx, 392, 176, 156, OUTLINE)
    cv.ellipse(cx, 392, 164, 144, ORANGE)
    # forehead tabby stripes
    for dx in (-52, 0, 52):
        cv.thick_line([(cx + dx, 258), (cx + dx * 0.85, 308)], 15,
                      ORANGE_DARK)
    # cheek stripes
    for sgn in (-1, 1):
        cv.thick_line([(cx + sgn * 158, 420), (cx + sgn * 112, 436)],
                      12, ORANGE_DARK)
        cv.thick_line([(cx + sgn * 150, 462), (cx + sgn * 110, 468)],
                      12, ORANGE_DARK)
    # muzzle
    cv.ellipse(cx, 468, 82, 56, CREAM)
    cv.ellipse(cx - 96, 452, 30, 19, (242, 158, 128))        # blush
    cv.ellipse(cx + 96, 452, 30, 19, (242, 158, 128))

    # serene closed eyes: gentle downward arcs, chin raised
    for sgn in (-1, 1):
        cv.arc(cx + sgn * 68, 382, 34, 26, 0.25, math.pi - 0.25, 11, INK)
        # tiny brow ticks, lifted in innocence
        cv.arc(cx + sgn * 68, 352, 30, 20, math.pi + 0.5,
               2 * math.pi - 0.5, 7, ORANGE_DARK)
    # nose + small smug cat mouth
    cv.polygon([(cx - 17, 440), (cx + 17, 440), (cx, 460)], PINK_DARK)
    cv.arc(cx - 19, 458, 19, 15, 0.15, math.pi - 0.4, 7, INK)
    cv.arc(cx + 19, 458, 19, 15, 0.4, math.pi - 0.15, 7, INK)
    # whiskers, swept slightly upward
    for sgn in (-1, 1):
        for dy, lift in ((-16, -26), (2, -8), (20, 12)):
            cv.thick_line([(cx + sgn * 58, 452 + dy),
                           (cx + sgn * 196, 452 + dy + lift)], 5, CREAM)

    # front legs held neatly together, paws dusted bright white
    for sgn in (-1, 1):
        lx = cx + sgn * 47
        cv.ellipse(lx, 768, 47, 148, OUTLINE)
        cv.ellipse(lx, 768, 38, 139, ORANGE)
        cv.thick_line([(lx - 24, 700), (lx + 24, 700)], 11, ORANGE_DARK)
        cv.thick_line([(lx - 24, 742), (lx + 24, 742)], 11, ORANGE_DARK)
        # flour dust creeping up the lower leg (scalloped edge)
        cv.ellipse(lx, 872, 38, 44, FLOUR)
        for dx in (-26, 0, 26):
            cv.ellipse(lx + dx, 838, 15, 15, FLOUR)
        # the incriminating white paw
        cv.ellipse(lx, 910, 52, 34, OUTLINE)
        cv.ellipse(lx, 910, 45, 28, FLOUR)
        for dx in (-16, 16):
            cv.thick_line([(lx + dx, 892), (lx + dx, 916)], 5, FLOUR_SHADE)
    # hind paws peeking out at the sides
    for sgn in (-1, 1):
        hx = cx + sgn * 162
        cv.ellipse(hx, 900, 50, 29, OUTLINE)
        cv.ellipse(hx, 900, 42, 23, ORANGE_LIGHT)
        for dx in (-16, 14):
            cv.thick_line([(hx + dx, 886), (hx + dx, 904)], 5, ORANGE_DARK)

    # --- The giveaway: S-curve trail of flour pawprints to the cat ---
    path = bezier((425, 852), (355, 965), (535, 990), (598, 934))
    n_prints = 5
    for i in range(n_prints):
        t = i / (n_prints - 1)
        idx = int(t * (len(path) - 2))
        x, y = path[idx]
        nx, ny = path[idx + 1]
        # toes point up-frame like stamps, tilting gently toward the cat
        # so each print reads as a pawprint at thumbnail size
        angle = -math.pi / 2 + 0.35 + (0.18 if i % 2 == 0 else -0.18)
        side = 1 if i % 2 == 0 else -1          # alternating left/right
        ox = -math.sin(angle) * 23 * side
        oy = math.cos(angle) * 23 * side * 0.82
        scale = 1.4 + 0.35 * t                 # nearer prints slightly bigger
        pawprint(cv, x + ox, y + oy, angle, scale)

    return cv


def downsample(cv):
    """Box-downsample the supersampled canvas to W x H RGB bytes."""
    out = bytearray(W * H * 3)
    src, sw = cv.px, cv.w
    for y in range(H):
        r0 = (2 * y) * sw * 3
        r1 = (2 * y + 1) * sw * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            out[j + 1] = (src[i0 + 1] + src[i0 + 4]
                          + src[i1 + 1] + src[i1 + 4]) >> 2
            out[j + 2] = (src[i0 + 2] + src[i0 + 5]
                          + src[i1 + 2] + src[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)                       # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    rgb = downsample(draw())
    write_png(os.path.join(out_dir, "entry.png"), rgb)


if __name__ == "__main__":
    main()
