import os
import struct
import zlib
import math

SS = 2
W = 1024 * SS
H = 1024 * SS
img = bytearray(W * H * 3)

INK = (23, 32, 58)
ORANGE = (245, 146, 44)
ORANGE_D = (203, 98, 24)
CREAM = (255, 238, 205)
PINK = (244, 114, 140)
PINK_L = (255, 183, 197)
MINT = (205, 250, 216)
TEAL = (18, 92, 84)
SLATE = (38, 48, 78)
KEY = (238, 240, 248)
YELLOW = (255, 205, 66)


def span(y, x0, x1, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    img[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x, y, w, h, c):
    x, y, w, h = int(x * SS), int(y * SS), int(w * SS), int(h * SS)
    for yy in range(y, y + h):
        span(yy, x, x + w - 1, c)


def ellipse(cx, cy, rx, ry, c):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(int(cy - ry), int(cy + ry) + 1):
        t = (yy - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, int(cx - dx), int(cx + dx), c)


def rrect(x, y, w, h, r, c):
    x, y, w, h, r = x * SS, y * SS, w * SS, h * SS, r * SS
    for yy in range(int(y), int(y + h)):
        dy = 0
        if yy < y + r:
            dy = (y + r) - yy
        elif yy > y + h - r:
            dy = yy - (y + h - r)
        inset = 0
        if dy:
            inset = r - math.sqrt(max(0, r * r - dy * dy))
        span(yy, int(x + inset), int(x + w - inset), c)


def poly(pts, c):
    pts = [(x * SS, y * SS) for x, y in pts]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), c)


def capsule(x1, y1, x2, y2, width, c):
    x1, y1, x2, y2, r = x1 * SS, y1 * SS, x2 * SS, y2 * SS, width * SS / 2
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy or 1
    for yy in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        # scanline: sample x range coarsely then refine by spans of hits
        xa, xb = int(min(x1, x2) - r), int(max(x1, x2) + r)
        run = None
        for xx in range(xa, xb + 1):
            t = max(0.0, min(1.0, ((xx - x1) * dx + (yy - y1) * dy) / L2))
            px, py = x1 + t * dx, y1 + t * dy
            hit = (xx - px) ** 2 + (yy - py) ** 2 <= r * r
            if hit and run is None:
                run = xx
            if not hit and run is not None:
                span(yy, run, xx - 1, c)
                run = None
        if run is not None:
            span(yy, run, xb, c)


def arc(cx, cy, rx, ry, a0, a1, width, c):
    steps = 28
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], width, c)
        prev = p


FONT = {
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'S': ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'H': ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    'J': ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
    'K': ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'Q': ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    'W': ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'Y': ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    'X': ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
    'C': ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    ';': ["00000", "00100", "00100", "00000", "00100", "00100", "01000"],
    ' ': ["00000"] * 7,
}


def text(s, x, y, scale, c):
    for ch in s:
        glyph = FONT.get(ch, FONT[' '])
        for row, bits in enumerate(glyph):
            for col, b in enumerate(bits):
                if b == '1':
                    rect(x + col * scale, y + row * scale, scale, scale, c)
        x += 6 * scale


def draw():
    # background wall gradient
    for yy in range(1024):
        t = yy / 1024
        c = (int(24 + 22 * t), int(32 + 30 * t), int(66 + 40 * t))
        rect(0, yy, 1024, 1, c)
    # screen glow halo
    ellipse(512, 300, 500, 300, (52, 84, 96))
    ellipse(512, 300, 460, 270, (64, 104, 104))
    # monitor
    rrect(78, 52, 868, 478, 34, INK)
    rrect(112, 86, 800, 410, 22, MINT)
    # gibberish on screen
    lines = [
        "ASDFGHJKL;ASDFGHJKL;",
        "QWERTYUIOPASDFGHJKL;",
        "ZXCVBNMASDFGHJKL;QWE",
        "ASDFASDFQWERTYUIOPAS",
        "HJKL;HJKL;ASDFGHJKL;",
        "QWERTYASDFGHJKL;ZXCV",
    ]
    for i, ln in enumerate(lines):
        text(ln, 150, 122 + i * 58, 5, TEAL)
    rect(150, 470, 26, 10, TEAL)  # cursor block
    # monitor stand (mostly hidden)
    rect(472, 530, 80, 60, INK)
    # desk
    poly([(0, 724), (1024, 724), (1024, 1024), (0, 1024)], (122, 78, 52))
    poly([(0, 724), (1024, 724), (1024, 756), (0, 756)], (150, 98, 64))
    # keyboard base (perspective trapezoid)
    poly([(150, 748), (874, 748), (982, 1024), (42, 1024)], INK)
    poly([(166, 762), (858, 762), (958, 1010), (66, 1010)], SLATE)
    # keys
    rows = [(776, 40, 196, 12), (830, 46, 168, 12), (892, 52, 136, 12), (962, 54, 104, 10)]
    for ri, (ky, kh, x0, n) in enumerate(rows):
        total_w = 1024 - 2 * x0
        kw = total_w / n
        for i in range(n):
            kx = x0 + i * kw
            c = KEY
            if ri == 2 and i == n - 1:
                c = YELLOW  # ENTER key, tail is on it
            if ri == 1 and i in (8, 9):
                c = YELLOW  # pressed under paw
            rrect(kx + 4, ky, kw - 8, kh, 9, INK)
            rrect(kx + 7, ky + 3, kw - 14, kh - 8, 7, c)
    # spacebar
    rrect(330, 968, 364, 42, 10, INK)
    rrect(336, 972, 352, 34, 8, KEY)
    # tail curling to ENTER key (extra gag)
    tail = [(700, 900), (820, 930), (900, 920), (918, 892)]
    for i in range(len(tail) - 1):
        capsule(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1], 52, INK)
    for i in range(len(tail) - 1):
        capsule(tail[i][0], tail[i][1], tail[i + 1][0], tail[i + 1][1], 40, ORANGE)
    capsule(856, 928, 884, 906, 44, ORANGE_D)
    ellipse(918, 892, 30, 26, ORANGE)
    # body sitting on keyboard
    ellipse(512, 700, 268, 252, INK)
    ellipse(512, 700, 252, 236, ORANGE)
    ellipse(512, 762, 150, 158, CREAM)
    # body stripes
    capsule(292, 640, 340, 676, 22, ORANGE_D)
    capsule(732, 640, 684, 676, 22, ORANGE_D)
    capsule(282, 716, 332, 738, 22, ORANGE_D)
    capsule(742, 716, 692, 738, 22, ORANGE_D)
    # raised denying paw (viewer left, palm out)
    capsule(330, 700, 222, 574, 96, INK)
    capsule(330, 700, 222, 574, 80, ORANGE)
    ellipse(206, 540, 84, 92, INK)
    ellipse(206, 540, 70, 78, CREAM)
    # toe beans on raised paw
    ellipse(206, 566, 34, 28, PINK)
    for tx, ty in [(158, 500), (192, 482), (228, 482), (256, 504)]:
        ellipse(tx, ty, 17, 22, PINK)
    # paw planted on keys (viewer right)
    ellipse(748, 872, 104, 62, YELLOW)
    capsule(668, 716, 736, 830, 96, INK)
    capsule(668, 716, 736, 830, 80, ORANGE)
    ellipse(748, 850, 88, 58, INK)
    ellipse(748, 846, 74, 46, ORANGE)
    capsule(710, 818, 710, 850, 10, INK)
    capsule(748, 814, 748, 848, 10, INK)
    capsule(786, 818, 786, 850, 10, INK)
    # flying keycap popped off by the planted paw
    poly([(842, 742), (896, 724), (912, 776), (858, 794)], INK)
    poly([(850, 746), (890, 732), (902, 770), (862, 784)], KEY)
    arc(878, 700, 46, 30, math.radians(200), math.radians(330), 9, YELLOW)
    arc(878, 700, 72, 48, math.radians(205), math.radians(325), 9, YELLOW)
    # feet on spacebar area
    ellipse(372, 946, 92, 50, INK)
    ellipse(372, 942, 78, 40, ORANGE)
    ellipse(640, 946, 92, 50, INK)
    ellipse(640, 942, 78, 40, ORANGE)
    capsule(344, 922, 344, 950, 10, INK)
    capsule(382, 920, 382, 950, 10, INK)
    capsule(612, 922, 612, 950, 10, INK)
    capsule(650, 920, 650, 950, 10, INK)
    # ears
    poly([(318, 300), (356, 116), (492, 224)], INK)
    poly([(706, 300), (668, 116), (532, 224)], INK)
    poly([(336, 282), (366, 152), (464, 230)], ORANGE)
    poly([(688, 282), (658, 152), (560, 230)], ORANGE)
    poly([(362, 256), (378, 182), (434, 232)], PINK_L)
    poly([(662, 256), (646, 182), (590, 232)], PINK_L)
    # head
    ellipse(512, 424, 262, 232, INK)
    ellipse(512, 424, 246, 216, ORANGE)
    # forehead stripes
    capsule(452, 238, 452, 292, 24, ORANGE_D)
    capsule(512, 226, 512, 286, 24, ORANGE_D)
    capsule(572, 238, 572, 292, 24, ORANGE_D)
    capsule(300, 430, 352, 448, 20, ORANGE_D)
    capsule(724, 430, 672, 448, 20, ORANGE_D)
    # muzzle
    ellipse(512, 548, 150, 96, CREAM)
    # blush
    ellipse(330, 522, 46, 28, PINK_L)
    ellipse(694, 522, 46, 28, PINK_L)
    # wide innocent eyes looking at viewer
    for ex in (414, 610):
        ellipse(ex, 424, 62, 74, INK)
        ellipse(ex, 424, 54, 66, (255, 255, 255))
        ellipse(ex, 430, 34, 46, (38, 140, 92))
        ellipse(ex, 432, 22, 34, INK)
        ellipse(ex - 12, 404, 13, 16, (255, 255, 255))
        ellipse(ex + 14, 452, 7, 9, (255, 255, 255))
    # raised innocent brows (inner ends up)
    capsule(356, 330, 452, 306, 17, INK)
    capsule(668, 330, 572, 306, 17, INK)
    # nose + small flat denying mouth
    poly([(486, 516), (538, 516), (512, 546)], PINK)
    arc(486, 548, 27, 20, math.radians(15), math.radians(165), 10, INK)
    arc(538, 548, 27, 20, math.radians(15), math.radians(165), 10, INK)
    # sweat drop: caught!
    poly([(806, 300), (772, 372), (840, 372)], INK)
    ellipse(806, 378, 36, 34, INK)
    poly([(806, 314), (782, 368), (830, 368)], (96, 196, 250))
    ellipse(806, 376, 28, 27, (96, 196, 250))
    ellipse(794, 366, 9, 13, (220, 245, 255))
    # whiskers
    capsule(372, 528, 238, 500, 9, (255, 255, 255))
    capsule(372, 556, 244, 560, 9, (255, 255, 255))
    capsule(652, 528, 786, 500, 9, (255, 255, 255))
    capsule(652, 556, 780, 560, 9, (255, 255, 255))


def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        row0 = (2 * y) * W * 3
        row1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            j = o + 3 * x
            out[j] = (img[i0] + img[i0 + 3] + img[i1] + img[i1 + 3]) >> 2
            out[j + 1] = (img[i0 + 1] + img[i0 + 4] + img[i1 + 1] + img[i1 + 4]) >> 2
            out[j + 2] = (img[i0 + 2] + img[i0 + 5] + img[i1 + 2] + img[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    # Composition is drawn at 2x and downsampled to exactly 1024x1024;
    # guard the buffer size so a render change can never silently
    # produce a wrong-sized PNG.
    if len(pixels) != 1024 * 1024 * 3:
        raise ValueError(f"expected 1024x1024 RGB pixels, got {len(pixels)} bytes")
    raw = bytearray()
    stride = 1024 * 3
    for y in range(1024):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    draw()
    pixels = downsample()
    # Prefer /output/entry.png; fall back to a local output/ dir if
    # /output is unavailable or unwritable at write time (not just mkdir).
    last_error = None
    for directory in ("/output", "output"):
        try:
            os.makedirs(directory, exist_ok=True)
            path = os.path.join(directory, "entry.png")
            size = write_png(path, pixels)
            print(f"wrote {path} 1024x1024 {size} bytes")
            return
        except OSError as exc:
            last_error = exc
            continue
    raise OSError("could not write entry.png to /output or output/") from last_error


if __name__ == "__main__":
    main()
