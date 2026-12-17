import math
import os
import struct
import zlib

W = 1024
SS = 2
S = W * SS
px = bytearray(S * S * 3)

INK = (16, 24, 46)
NAVY = (23, 38, 74)
DEEP = (12, 18, 38)
CREAM = (246, 231, 196)
PAPER = (255, 244, 214)
ORANGE = (238, 108, 42)
AMBER = (245, 166, 35)
RED = (196, 52, 48)
TEAL = (24, 116, 120)
MINT = (126, 211, 188)
SKY = (94, 164, 214)


def put(x, y, color):
    if 0 <= x < S and 0 <= y < S:
        i = (y * S + x) * 3
        px[i:i + 3] = bytes(color)


def span(y, x0, x1, color):
    if 0 <= y < S:
        x0, x1 = max(0, int(x0)), min(S, int(x1))
        if x1 > x0:
            i = (y * S + x0) * 3
            px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)


def rect(x0, y0, x1, y1, color):
    x0, y0, x1, y1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
    for y in range(max(0, int(y0)), min(S, int(y1))):
        span(y, x0, x1, color)


def disc(cx, cy, r, color):
    cx, cy, r = cx * SS, cy * SS, r * SS
    for y in range(int(cy - r), int(cy + r) + 1):
        dy = y - cy
        half = math.sqrt(max(0.0, r * r - dy * dy))
        span(y, cx - half, cx + half, color)


def ring(cx, cy, r, width, color):
    cx, cy, r, width = cx * SS, cy * SS, r * SS, width * SS
    outer = r + width / 2
    inner = max(0.0, r - width / 2)
    for y in range(int(cy - outer), int(cy + outer) + 1):
        dy = y - cy
        oh = math.sqrt(max(0.0, outer * outer - dy * dy))
        if abs(dy) >= inner:
            span(y, cx - oh, cx + oh, color)
        else:
            ih = math.sqrt(inner * inner - dy * dy)
            span(y, cx - oh, cx - ih, color)
            span(y, cx + ih, cx + oh, color)


def arc_band(cx, cy, r0, r1, a0, a1, color):
    cx, cy, r0, r1 = cx * SS, cy * SS, r0 * SS, r1 * SS
    dirs = [(math.cos(math.radians(a)), math.sin(math.radians(a)))
            for a in (a0, a1)]
    for y in range(int(cy - r1), int(cy + r1) + 1):
        dy = y - cy
        if abs(dy) > r1:
            continue
        oh = math.sqrt(r1 * r1 - dy * dy)
        lo, hi = -oh, oh
        # Wedge half-planes: cross(dir_a0, p) >= 0, cross(p, dir_a1) >= 0.
        for (dxr, dyr), sign in [(dirs[0], 1), (dirs[1], -1)]:
            # sign * (dxr*dy - dyr*dx) >= 0  ->  bound on dx
            coef = -sign * dyr
            rhs = -sign * dxr * dy
            if abs(coef) < 1e-9:
                if rhs > 0:
                    lo, hi = 1, -1
            elif coef > 0:
                lo = max(lo, rhs / coef)
            else:
                hi = min(hi, rhs / coef)
        if hi < lo:
            continue
        if abs(dy) >= r0:
            span(y, cx + lo, cx + hi, color)
        else:
            ih = math.sqrt(r0 * r0 - dy * dy)
            span(y, cx + lo, cx + min(hi, -ih), color)
            span(y, cx + max(lo, ih), cx + hi, color)


def polygon(points, color):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(y, nodes[i], nodes[i + 1], color)


def thick_line(x1, y1, x2, y2, width, color):
    x1, y1, x2, y2, width = x1 * SS, y1 * SS, x2 * SS, y2 * SS, width * SS
    pad = width / 2 + 2
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1
    for y in range(int(min(y1, y2) - pad), int(max(y1, y2) + pad) + 1):
        for x in range(int(min(x1, x2) - pad), int(max(x1, x2) + pad) + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= width / 2:
                put(x, y, color)


def rounded_rect(x0, y0, x1, y1, radius, color):
    rect(x0 + radius, y0, x1 - radius, y1, color)
    rect(x0, y0 + radius, x1, y1 - radius, color)
    for cx, cy in [(x0 + radius, y0 + radius), (x1 - radius, y0 + radius),
                   (x0 + radius, y1 - radius), (x1 - radius, y1 - radius)]:
        disc(cx, cy, radius, color)


def sparkle(cx, cy, r, color):
    polygon([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22),
             (cx + r, cy), (cx + r * 0.22, cy + r * 0.22),
             (cx, cy + r), (cx - r * 0.22, cy + r * 0.22),
             (cx - r, cy), (cx - r * 0.22, cy - r * 0.22)], color)


def clipped_stripes():
    bands = [(238, RED), (282, ORANGE), (326, AMBER), (370, (240, 198, 92))]
    for top, color in bands:
        for y in range(top * SS, (top + 34) * SS):
            dy = y - 512 * SS
            half = math.sqrt(max(0.0, (428 * SS) ** 2 - dy * dy))
            span(y, 512 * SS - half, 512 * SS + half, color)

GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
    "/": ("00001", "00010", "00010", "00100", "01000", "01000", "10000"),
    "-": ("00000", "00000", "00000", "11111", "00000", "00000", "00000"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def text_width(word, scale):
    return len(word) * 6 * scale - scale


def draw_text(word, cx, cy, scale, color):
    x = cx - text_width(word, scale) / 2
    y = cy - 3.5 * scale
    for ch in word:
        glyph = GLYPHS[ch]
        for row, line in enumerate(glyph):
            for col, bit in enumerate(line):
                if bit == "1":
                    rect(x + col * scale, y + row * scale,
                         x + (col + 1) * scale, y + (row + 1) * scale, color)
        x += 6 * scale


def draw_patch():
    rect(0, 0, W, W, (10, 14, 30))
    for sx, sy, sr in [(86, 120, 5), (930, 96, 6), (112, 884, 6),
                       (914, 902, 5), (70, 512, 4), (954, 500, 4)]:
        sparkle(sx, sy, sr * 3, (70, 96, 140))
    disc(512, 512, 478, CREAM)
    disc(512, 512, 462, RED)
    disc(512, 512, 446, NAVY)
    clipped_stripes()
    disc(512, 512, 428, NAVY)
    clipped_stripes()
    disc(512, 430, 252, PAPER)
    disc(512, 430, 252, CREAM)
    ring(512, 430, 252, 10, INK)
    for cx, cy, r in [(392, 330, 34), (650, 300, 24), (676, 520, 40),
                       (348, 540, 26), (560, 238, 18)]:
        disc(cx, cy, r, (232, 211, 166))
    for sx, sy, sr, col in [(214, 300, 26, PAPER), (812, 272, 30, AMBER),
                            (178, 620, 20, MINT), (842, 640, 22, PAPER),
                            (286, 190, 16, AMBER), (742, 168, 18, PAPER)]:
        sparkle(sx, sy, sr, col)
    arc_band(512, 512, 356, 446, 205, 335, INK)
    arc_band(512, 512, 356, 446, 25, 155, INK)
    ring(512, 512, 446, 8, CREAM)
    ring(512, 512, 356, 7, CREAM)
    sparkle(512, 84, 16, AMBER)


def arc_text(word, radius, center_deg, scale, color, flip=False):
    step = math.degrees(6.4 * scale / radius)
    for index, ch in enumerate(word):
        offset = (index - (len(word) - 1) / 2) * step
        ang = math.radians(center_deg - offset if flip
                           else center_deg + offset)
        ca, sa = math.cos(ang), math.sin(ang)
        tangent = (sa, -ca) if flip else (-sa, ca)
        up = (-ca, -sa) if flip else (ca, sa)
        for row, line in enumerate(GLYPHS[ch]):
            for col, bit in enumerate(line):
                if bit != "1":
                    continue
                u = (col - 2) * scale
                v = (3 - row) * scale
                corners = []
                for du, dv in [(-0.5, -0.5), (0.5, -0.5),
                               (0.5, 0.5), (-0.5, 0.5)]:
                    uu = u + du * scale
                    vv = v + dv * scale
                    corners.append(
                        (512 + radius * ca + uu * tangent[0] + vv * up[0],
                         512 + radius * sa + uu * tangent[1] + vv * up[1]))
                polygon(corners, color)


def draw_operator():
    thick_line(512, 252, 512, 204, 14, INK)
    sparkle(512, 192, 28, ORANGE)
    disc(512, 192, 11, PAPER)
    polygon([(348, 648), (676, 648), (728, 782), (296, 782)], INK)
    polygon([(372, 664), (652, 664), (692, 766), (332, 766)], TEAL)
    rounded_rect(424, 690, 600, 756, 16, INK)
    disc(452, 723, 20, AMBER)
    disc(452, 723, 12, INK)
    thick_line(452, 723, 464, 710, 6, PAPER)
    disc(572, 723, 20, MINT)
    disc(572, 723, 12, INK)
    thick_line(572, 723, 561, 711, 6, PAPER)
    rect(486, 640, 538, 700, INK)
    disc(330, 500, 58, INK)
    disc(694, 500, 58, INK)
    disc(330, 500, 42, ORANGE)
    disc(694, 500, 42, ORANGE)
    disc(330, 500, 20, INK)
    disc(694, 500, 20, INK)
    rounded_rect(338, 300, 686, 660, 92, INK)
    rounded_rect(362, 324, 662, 636, 74, TEAL)
    rounded_rect(392, 372, 632, 540, 58, INK)
    rounded_rect(410, 390, 614, 522, 46, (20, 32, 58))
    disc(472, 452, 34, PAPER)
    disc(552, 452, 34, PAPER)
    disc(472, 460, 16, INK)
    disc(552, 460, 16, INK)
    thick_line(424, 402, 520, 402, 13, AMBER)
    thick_line(504, 402, 600, 402, 13, AMBER)
    for i in range(5):
        rect(452 + i * 26, 562, 466 + i * 26, 606, PAPER)
    rect(430, 576, 594, 592, ORANGE)
    disc(512, 344, 17, AMBER)
    disc(512, 344, 8, INK)
    sparkle(402, 344, 18, PAPER)
    sparkle(622, 344, 18, PAPER)


def draw_orbit():
    pts = []
    tilt = math.radians(-18)
    for i in range(181):
        t = math.radians(i * 2)
        ex, ey = 430 * math.cos(t), 150 * math.sin(t)
        pts.append((512 + ex * math.cos(tilt) - ey * math.sin(tilt),
                    512 + ex * math.sin(tilt) + ey * math.cos(tilt)))
    for a, b in zip(pts, pts[1:]):
        if b[1] > 470:
            thick_line(a[0], a[1], b[0], b[1], 13, AMBER)
    disc(874, 386, 30, ORANGE)
    ring(874, 386, 30, 8, INK)
    polygon([(874, 356), (902, 386), (874, 416), (846, 386)], PAPER)
    disc(874, 386, 10, INK)
    sparkle(150, 700, 26, AMBER)


def save_png(path):
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        for x in range(W):
            totals = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * S + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    totals[0] += px[i]
                    totals[1] += px[i + 1]
                    totals[2] += px[i + 2]
            raw.extend(v // (SS * SS) for v in totals)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_patch()
    draw_operator()
    draw_orbit()
    arc_text("NIGHT SHIFT", 402, -90, 10, PAPER)
    arc_text("OPERATOR", 402, 90, 11, AMBER, flip=True)
    draw_text("24/7", 512, 723, 3, PAPER)
    sparkle(512, 822, 18, AMBER)
    try:
        os.makedirs("/output", exist_ok=True)
        save_png("/output/entry.png")
    except OSError:
        save_png("entry.png")


if __name__ == "__main__":
    main()
