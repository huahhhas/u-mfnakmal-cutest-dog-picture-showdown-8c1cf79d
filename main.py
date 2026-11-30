"""Cutest Dog Picture Showdown -- entry program.

Draws one AI-generated picture of a dog, entirely procedurally with the
Python standard library (no network, no external assets, no model calls):
a golden retriever puppy with big round eyes, floppy ears, a red bandana
and his tongue out, sitting on sunny grass with a bone at his side.

Writes the picture to /output/entry.png (1024x1024 PNG, well under 1 MiB).
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# --- palette ---------------------------------------------------------------
SKY_TOP = (140, 205, 245)
SKY_BOT = (255, 238, 198)
SUN = (255, 214, 90)
CLOUD = (255, 255, 255)
GRASS_TOP = (126, 203, 105)
GRASS_BOT = (82, 168, 82)
FUR = (232, 178, 96)
FUR_LIGHT = (246, 205, 138)
FUR_DARK = (198, 138, 58)
CREAM = (255, 246, 228)
WHITE = (255, 253, 248)
PINK = (244, 150, 170)
PINK_DARK = (230, 105, 130)
TONGUE = (240, 120, 140)
BROWN = (70, 45, 30)
BLACK = (35, 25, 20)
RED = (219, 68, 68)
RED_DARK = (185, 45, 45)
BONE = (250, 240, 214)
SHADOW = (90, 60, 35)
FLOWER_Y = (255, 205, 60)
FLOWER_P = (235, 130, 180)

canvas = bytearray(W * H * 3)


def _idx(x, y):
    return (y * W + x) * 3


def put(x, y, color):
    if 0 <= x < W and 0 <= y < H:
        i = _idx(x, y)
        canvas[i] = color[0]
        canvas[i + 1] = color[1]
        canvas[i + 2] = color[2]


def blend(c1, c2, t):
    """Linear blend of two RGB colors, t=0 -> c1, t=1 -> c2."""
    return (round(c1[0] + (c2[0] - c1[0]) * t),
            round(c1[1] + (c2[1] - c1[1]) * t),
            round(c1[2] + (c2[2] - c1[2]) * t))


def hspan(y, x0, x1, color):
    """Fill a horizontal run of pixels on row y (clipped)."""
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    n = x1 - x0 + 1
    i = _idx(x0, y)
    canvas[i:i + n * 3] = bytes(color) * n


def disc(cx, cy, r, color):
    """Filled circle, scanline based."""
    r2 = r * r
    for y in range(cy - r, cy + r + 1):
        dy = y - cy
        dx = int(math.sqrt(max(0, r2 - dy * dy)))
        hspan(y, cx - dx, cx + dx, color)


def ellipse(cx, cy, rx, ry, color):
    """Filled axis-aligned ellipse, scanline based."""
    for y in range(cy - ry, cy + ry + 1):
        dy = (y - cy) / ry
        rem = 1.0 - dy * dy
        if rem < 0:
            continue
        dx = int(rx * math.sqrt(rem))
        hspan(y, cx - dx, cx + dx, color)


def soft_disc(cx, cy, r, color, alpha):
    """Filled circle blended over the background (for clouds / shadows)."""
    r2 = r * r
    for y in range(cy - r, cy + r + 1):
        dy = y - cy
        dx = int(math.sqrt(max(0, r2 - dy * dy)))
        for x in range(cx - dx, cx + dx + 1):
            if 0 <= x < W and 0 <= y < H:
                i = _idx(x, y)
                bg = (canvas[i], canvas[i + 1], canvas[i + 2])
                c = blend(bg, color, alpha)
                canvas[i] = c[0]
                canvas[i + 1] = c[1]
                canvas[i + 2] = c[2]


def rect(x0, y0, x1, y1, color):
    for y in range(max(0, y0), min(H, y1 + 1)):
        hspan(y, x0, x1, color)


def tri(p1, p2, p3, color):
    """Filled triangle via scanlines."""
    pts = sorted([p1, p2, p3], key=lambda p: p[1])
    (x1, y1), (x2, y2), (x3, y3) = pts
    for y in range(y1, y3 + 1):
        if y <= y2:
            if y2 == y1:
                xa = x2
            else:
                xa = x1 + (x2 - x1) * (y - y1) / (y2 - y1)
        else:
            xa = x2 + (x3 - x2) * (y - y2) / (y3 - y2) if y3 != y2 else x3
        if y3 == y1:
            xb = x1
        else:
            xb = x1 + (x3 - x1) * (y - y1) / (y3 - y1)
        hspan(y, int(min(xa, xb)), int(max(xa, xb)), color)


def thick_line(x0, y0, x1, y1, w, color):
    """Line drawn as a chain of small discs."""
    steps = int(math.hypot(x1 - x0, y1 - y0)) + 1
    for s in range(steps + 1):
        t = s / max(1, steps)
        x = int(x0 + (x1 - x0) * t)
        y = int(y0 + (y1 - y0) * t)
        disc(x, y, w, color)


def arc(cx, cy, r, a0, a1, w, color):
    """Arc (angles in radians) drawn as small discs."""
    steps = max(8, int(abs(a1 - a0) * r))
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        disc(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)), w, color)


# --- scene -----------------------------------------------------------------

def draw_background():
    for y in range(H):
        t = y / (H - 1)
        c = blend(SKY_TOP, SKY_BOT, t)
        hspan(y, 0, W - 1, c)
    # sun, top left, with a soft halo
    soft_disc(150, 150, 110, SUN, 0.35)
    disc(150, 150, 62, SUN)
    # fluffy clouds
    for (cx, cy, s) in [(820, 140, 70), (880, 165, 55), (760, 165, 50),
                        (300, 300, 55), (360, 320, 42), (250, 320, 40)]:
        soft_disc(cx, cy, s, CLOUD, 0.9)
    # grass band along the bottom
    for y in range(820, H):
        t = (y - 820) / (H - 1 - 820)
        hspan(y, 0, W - 1, blend(GRASS_TOP, GRASS_BOT, t))
    # gentle shadow under the puppy
    soft_disc(512, 960, 300, SHADOW, 0.12)


def draw_heart(cx, cy, s, color):
    disc(cx - s // 2, cy - s // 4, s // 2, color)
    disc(cx + s // 2, cy - s // 4, s // 2, color)
    tri((cx - s, cy - s // 6), (cx + s, cy - s // 6), (cx, cy + s), color)


def draw_flowers():
    for (fx, fy, col) in [(120, 900, FLOWER_Y), (905, 880, FLOWER_P),
                          (180, 970, FLOWER_P), (850, 965, FLOWER_Y),
                          (70, 840, FLOWER_Y)]:
        for (dx, dy) in [(0, -14), (13, -4), (8, 11), (-8, 11), (-13, -4)]:
            disc(fx + dx, fy + dy, 9, col)
        disc(fx, fy, 8, WHITE)
        thick_line(fx, fy + 8, fx, fy + 34, 3, (60, 130, 60))


def draw_bone(cx, cy):
    # a bone lying on the grass, left of the puppy
    soft_disc(cx, cy + 26, 80, SHADOW, 0.10)
    rect(cx - 55, cy - 16, cx + 55, cy + 16, BONE)
    disc(cx - 62, cy - 18, 22, BONE)
    disc(cx - 62, cy + 18, 22, BONE)
    disc(cx + 62, cy - 18, 22, BONE)
    disc(cx + 62, cy + 18, 22, BONE)


def draw_tail():
    # tail wagging up on the puppy's right side, behind the body
    pts = [(700, 830), (770, 790), (815, 720), (820, 640), (790, 580)]
    for i in range(len(pts) - 1):
        thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 24, FUR)
    disc(790, 580, 24, FUR_LIGHT)


def draw_body():
    ellipse(512, 800, 205, 155, FUR)
    # white chest patch
    ellipse(512, 830, 118, 108, CREAM)
    # front paws planted on the grass
    ellipse(410, 925, 68, 42, FUR_LIGHT)
    ellipse(614, 925, 68, 42, FUR_LIGHT)
    for px in (392, 410, 428):
        disc(px, 945, 8, FUR_DARK)
    for px in (596, 614, 632):
        disc(px, 945, 8, FUR_DARK)


def draw_ear(cx, tip_x, tip_y, inner):
    # long floppy ear: outer triangle + lighter inner ear
    tri((cx - 70, 340), (cx + 70, 340), (tip_x, tip_y), FUR_DARK)
    tri((cx - 42, 350), (cx + 42, 350), (tip_x, tip_y - 40),
        FUR if inner else FUR_LIGHT)


def draw_eye(cx, cy):
    # big round cute eye: white, dark brown iris, black pupil, highlights
    ellipse(cx, cy, 44, 54, WHITE)
    disc(cx, cy, 34, BROWN)
    disc(cx, cy + 2, 18, BLACK)
    disc(cx - 11, cy - 13, 10, WHITE)
    disc(cx + 11, cy + 13, 5, WHITE)


def draw_head():
    # ears first so the head circle overlaps their bases
    draw_ear(330, 288, 640, True)
    draw_ear(694, 736, 640, True)
    # head
    disc(512, 480, 218, FUR)
    # lighter forehead patch
    ellipse(512, 385, 95, 62, FUR_LIGHT)
    # eyebrows: two happy raised arcs
    arc(428, 415, 30, math.pi * 1.15, math.pi * 1.85, 7, FUR_DARK)
    arc(596, 415, 30, math.pi * 1.15, math.pi * 1.85, 7, FUR_DARK)
    # rosy cheeks
    soft_disc(355, 570, 34, PINK, 0.45)
    soft_disc(669, 570, 34, PINK, 0.45)
    # muzzle: two cream puffs
    ellipse(512, 590, 132, 88, CREAM)
    # eyes
    draw_eye(428, 468)
    draw_eye(596, 468)
    # big dark nose, with a shiny highlight so it looks wet and cute
    ellipse(512, 548, 44, 30, BLACK)
    ellipse(498, 538, 13, 8, (200, 185, 175))
    disc(512, 548, 12, (90, 70, 60))
    # smiling mouth + tongue hanging out
    arc(488, 585, 18, 0.15, 1.45, 5, BROWN)
    arc(536, 585, 18, 1.69, 2.99, 5, BROWN)
    ellipse(512, 645, 36, 52, TONGUE)
    thick_line(512, 610, 512, 682, 3, (200, 80, 100))


def draw_bandana():
    # red bandana under the chin, knotted at the front
    tri((408, 690), (616, 690), (512, 800), RED)
    disc(512, 700, 22, RED_DARK)
    for (dx, dy) in [(-38, 26), (30, 44), (0, 60), (52, 20), (-52, 48)]:
        disc(512 + dx, 700 + dy, 7, WHITE)


def draw_floating_hearts():
    draw_heart(150, 430, 26, PINK)
    draw_heart(885, 380, 30, PINK)
    draw_heart(905, 580, 20, PINK_DARK)
    draw_heart(120, 620, 18, PINK_DARK)


def write_png(path, width, height, rgb):
    """Minimal PNG encoder: 8-bit RGB, zlib, filter 0 per scanline."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)
        raw.extend(rgb[y * stride:(y + 1) * stride])
    comp = zlib.compress(bytes(raw), 9)

    def chunk(ctype, data):
        c = struct.pack(">I", len(data)) + ctype + data
        c += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw_background()
    draw_flowers()
    draw_bone(185, 905)
    draw_tail()
    draw_body()
    draw_head()
    draw_bandana()
    draw_floating_hearts()
    out = os.environ.get("ENTRY_PNG", "/output/entry.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    size = write_png(out, W, H, canvas)
    print(f"wrote {out}: {W}x{H} PNG, {size} bytes")


if __name__ == "__main__":
    main()
