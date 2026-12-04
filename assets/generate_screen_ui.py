#!/usr/bin/env python3
"""Generate a crisp 1024x1024 UI texture for the Rassvet Smart Speaker display."""

import math
import os
import struct
import zlib

WIDTH = 1024
HEIGHT = 1024

# Minimal 5x7 bitmap font for crisp UI labels
FONT_5X7 = {
    ' ': ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
    '0': ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    '1': ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    '2': ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    '3': ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    '4': ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    '5': ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    '6': ["01110", "10000", "10000", "11110", "10001", "10001", "01110"],
    '7': ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    '8': ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    '9': ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'B': ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'I': ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'V': ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    '°': ["01100", "10010", "10010", "01100", "00000", "00000", "00000"],
}


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else (hi if v > hi else v)


def blend(dst, src, alpha):
    a = clamp(alpha)
    return (
        int(dst[0] * (1.0 - a) + src[0] * a),
        int(dst[1] * (1.0 - a) + src[1] * a),
        int(dst[2] * (1.0 - a) + src[2] * a),
    )


def sdf_rounded_rect(px, py, cx, cy, hw, hh, r):
    dx = abs(px - cx) - (hw - r)
    dy = abs(py - cy) - (hh - r)
    ox = max(dx, 0.0)
    oy = max(dy, 0.0)
    return math.hypot(ox, oy) + min(max(dx, dy), 0.0) - r


def draw_rounded_rect(buf, cx, cy, hw, hh, r, color, alpha=1.0):
    x0 = max(0, int(cx - hw - 2))
    x1 = min(WIDTH - 1, int(cx + hw + 2))
    y0 = max(0, int(cy - hh - 2))
    y1 = min(HEIGHT - 1, int(cy + hh + 2))
    for y in range(y0, y1 + 1):
        row = y * WIDTH
        for x in range(x0, x1 + 1):
            d = sdf_rounded_rect(x + 0.5, y + 0.5, cx, cy, hw, hh, r)
            cov = clamp(0.5 - d)
            if cov > 0.0:
                idx = row + x
                buf[idx] = blend(buf[idx], color, cov * alpha)


def draw_circle(buf, cx, cy, radius, color, alpha=1.0):
    x0 = max(0, int(cx - radius - 2))
    x1 = min(WIDTH - 1, int(cx + radius + 2))
    y0 = max(0, int(cy - radius - 2))
    y1 = min(HEIGHT - 1, int(cy + radius + 2))
    for y in range(y0, y1 + 1):
        row = y * WIDTH
        for x in range(x0, x1 + 1):
            d = math.hypot(x + 0.5 - cx, y + 0.5 - cy) - radius
            cov = clamp(0.5 - d)
            if cov > 0.0:
                idx = row + x
                buf[idx] = blend(buf[idx], color, cov * alpha)


def draw_arc(buf, cx, cy, r_in, r_out, ang_start, ang_end, color, alpha=1.0):
    x0 = max(0, int(cx - r_out - 3))
    x1 = min(WIDTH - 1, int(cx + r_out + 3))
    y0 = max(0, int(cy - r_out - 3))
    y1 = min(HEIGHT - 1, int(cy + r_out + 3))
    for y in range(y0, y1 + 1):
        row = y * WIDTH
        for x in range(x0, x1 + 1):
            dx = x + 0.5 - cx
            dy = y + 0.5 - cy
            dist = math.hypot(dx, dy)
            d_ring = max(r_in - dist, dist - r_out)
            cov = clamp(0.5 - d_ring)
            if cov > 0.0:
                ang = math.degrees(math.atan2(dy, dx))
                # Normalize relative to ang_start
                rel = (ang - ang_start) % 360.0
                span = (ang_end - ang_start) % 360.0
                if rel <= span:
                    idx = row + x
                    buf[idx] = blend(buf[idx], color, cov * alpha)


def draw_text(buf, text, x, y, scale, color, center=False):
    if center:
        total_w = len(text) * 6 * scale - scale
        x = x - total_w // 2
    cx = x
    for ch in text:
        glyph = FONT_5X7.get(ch.upper(), FONT_5X7[' '])
        for gy, row_str in enumerate(glyph):
            for gx, bit in enumerate(row_str):
                if bit == '1':
                    px0 = int(cx + gx * scale)
                    py0 = int(y + gy * scale)
                    for py in range(max(0, py0), min(HEIGHT, py0 + scale)):
                        row = py * WIDTH
                        for px in range(max(0, px0), min(WIDTH, px0 + scale)):
                            buf[row + px] = color
        cx += 6 * scale


def write_png(path, buf, w, h):
    raw = bytearray()
    for y in range(h):
        raw.append(0)  # filter type 0
        row = y * w
        for x in range(w):
            r, g, b = buf[row + x]
            raw.extend((r, g, b))

    def chunk(tag, data):
        return struct.pack("!I", len(data)) + tag + data + struct.pack("!I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack("!IIBBBBB", w, h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)


def main():
    bg = (244, 244, 242)
    buf = [bg] * (WIDTH * HEIGHT)

    # Top-left menu/brand icon
    draw_rounded_rect(buf, 88, 72, 16, 16, 4, (50, 50, 52), 0.15)
    draw_text(buf, "S", 81, 61, 3, (35, 35, 38))

    # Top-right "ON" pill
    draw_rounded_rect(buf, 892, 72, 62, 22, 22, (245, 200, 48))
    draw_circle(buf, 932, 72, 16, (30, 30, 32))
    draw_text(buf, "ON", 856, 63, 3, (35, 35, 38))

    # Header title
    draw_text(buf, "OVEN TIMER", 512, 118, 4, (65, 65, 68), center=True)

    # Outer tick marks around gauge
    cx, cy = 512, 375
    for i in range(36):
        ang = 135 + i * (270 / 35)
        rad = math.radians(ang)
        r0, r1 = 178, 198
        for t in range(18):
            rr = r0 + (r1 - r0) * (t / 17.0)
            px = cx + math.cos(rad) * rr
            py = cy + math.sin(rad) * rr
            col = (235, 92, 38) if i <= 24 else (200, 200, 202)
            draw_circle(buf, px, py, 2.5, col)

    # Gauge background ring & active orange arc
    draw_arc(buf, cx, cy, 128, 162, 135, 45, (226, 226, 228))
    draw_arc(buf, cx, cy, 128, 162, 135, 315, (238, 92, 32))

    # Inner soft white dial
    draw_circle(buf, cx, cy + 4, 116, (215, 215, 218), 0.5)
    draw_circle(buf, cx, cy, 112, (250, 250, 250))

    # Temperature readout
    draw_text(buf, "385°", 512, 342, 8, (35, 35, 38), center=True)
    draw_text(buf, "350", 512, 420, 4, (130, 130, 135), center=True)

    # Probe 1 row
    draw_text(buf, "PROBE 1", 92, 646, 3, (60, 60, 65))
    draw_text(buf, "82° 165", 820, 646, 3, (220, 82, 35))
    draw_rounded_rect(buf, 512, 704, 420, 22, 22, (232, 232, 234))
    draw_rounded_rect(buf, 272, 704, 180, 18, 18, (238, 92, 32))
    draw_circle(buf, 434, 704, 13, (252, 252, 252))

    # Probe 2 row
    draw_text(buf, "PROBE 2", 92, 774, 3, (60, 60, 65))
    draw_text(buf, "40° 165", 820, 774, 3, (220, 82, 35))
    draw_rounded_rect(buf, 512, 832, 420, 22, 22, (232, 232, 234))
    draw_rounded_rect(buf, 192, 832, 100, 18, 18, (238, 92, 32))
    draw_circle(buf, 274, 832, 13, (252, 252, 252))

    out_dir = os.path.dirname(os.path.abspath(__file__))
    out_path = os.path.join(out_dir, "screen_ui.png")
    write_png(out_path, buf, WIDTH, HEIGHT)
    print(f"Generated {out_path}")


if __name__ == "__main__":
    main()
