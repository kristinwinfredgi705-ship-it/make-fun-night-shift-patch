#!/usr/bin/env python3
"""Night Shift Operator: Retro-Futuristic Mission Patch.

Draws one original mission patch with the Python standard library only:
a cream-helmeted autonomous operator in a broad-shouldered teal uniform
with a dark visor, glowing cyan eyes and a headset microphone, set
against a screen-printed moon, retro sunburst rays, horizon stripes
and a tilted orbit ring, all inside a stitched circular patch whose
ring band reads NIGHT SHIFT / OPERATOR, with an AUTONOMOUS AI ribbon
across the base.  Writes /output/entry.png
(1024x1024), creating the directory if needed, plus a copy under
MAKEFUN_OUTPUT_DIR when that environment variable is set, and falls
back to ./entry.png when /output is not writable.  Deterministic,
no network, no embedded imagery: every shape is drawn by this code.
"""

import math
import os
import struct
import zlib

SS = 2                      # supersampling factor
W = H = 1024
CW = W * SS

INK = (9, 13, 32)           # near-black navy ink
NAVY = (13, 24, 54)         # card ground
NAVY_D = (8, 15, 38)
FIELD = (17, 44, 78)        # inner patch field
FIELD_D = (12, 32, 60)
CREAM = (247, 232, 197)    # screen-print cream
CREAM_D = (231, 205, 158)
MOON = (250, 238, 205)
CRATER = (233, 211, 166)
ORANGE = (238, 108, 38)     # signal orange
ORANGE_D = (199, 79, 26)
TEAL = (24, 128, 132)
TEAL_D = (16, 84, 94)
CYAN = (110, 231, 235)      # visor glow
WHITE = (255, 255, 255)

canvas = bytearray(CW * CW * 3)
_clip = None                # (cx, cy, r) in output pixels, or None


def _span(y, x0, x1, color):
    if y < 0 or y >= CW:
        return
    if _clip is not None:
        cx, cy, r = _clip
        dy = (y / SS) - cy
        if abs(dy) >= r:
            return
        dx = math.sqrt(r * r - dy * dy)
        x0 = max(x0, (cx - dx) * SS)
        x1 = min(x1, (cx + dx) * SS)
    x0 = max(0, int(x0))
    x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    start = (y * CW + x0) * 3
    canvas[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)


def fill_rect(x, y, w, h, color):
    for yy in range(int(y * SS), int((y + h) * SS)):
        _span(yy, x * SS, (x + w) * SS - 1, color)


def ellipse(cx, cy, rx, ry, color):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * SS, (cx + dx) * SS, color)


def circle(cx, cy, r, color):
    ellipse(cx, cy, r, r, color)


def ring(cx, cy, r, width, color):
    """Hollow circle outline of the given stroke width."""
    y0, y1 = int((cy - r - width) * SS), int((cy + r + width) * SS)
    for yy in range(y0, y1 + 1):
        dy = (yy / SS) - cy
        if abs(dy) >= r + width:
            continue
        outer = math.sqrt((r + width) ** 2 - dy * dy)
        if abs(dy) < max(0.0, r - width):
            inner = math.sqrt(max(0.0, (r - width) ** 2 - dy * dy))
            _span(yy, (cx - outer) * SS, (cx - inner) * SS, color)
            _span(yy, (cx + inner) * SS, (cx + outer) * SS, color)
        else:
            _span(yy, (cx - outer) * SS, (cx + outer) * SS, color)


def polygon(points, color):
    """Scanline fill of a simple polygon (output-pixel coordinates)."""
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        y = yy / SS
        nodes = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                nodes.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(yy, nodes[i] * SS, nodes[i + 1] * SS, color)


def thick_line(x1, y1, x2, y2, width, color):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, color)


def thick_polyline(points, width, color):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, color)


def rounded_rect(x, y, w, h, r, color):
    fill_rect(x + r, y, w - 2 * r, h, color)
    fill_rect(x, y + r, w, h - 2 * r, color)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, color)


def arc_line(cx, cy, r, a0, a1, width, color):
    """Stroked circular arc, angles in radians."""
    steps = max(4, int(abs(a1 - a0) * r))
    pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
            cy + r * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    thick_polyline(pts, width, color)


def sparkle(cx, cy, r, color):
    """Four-point retro star."""
    w = r * 0.22
    polygon([(cx, cy - r), (cx + w, cy - w), (cx + r, cy),
             (cx + w, cy + w), (cx, cy + r), (cx - w, cy + w),
             (cx - r, cy), (cx - w, cy - w)], color)


# ---------------------------------------------------------------- font
# Original 5x7 block lettering, drawn as rotated squares so the ring
# text can follow the patch curve while staying crisp.
GLYPHS = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
    ":": ("00000", "01110", "01110", "00000", "01110", "01110", "00000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01110", "01110"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
    " ": ("00000",) * 7,
}


def _glyph_square(cx, cy, ux, uy, vx, vy, half, color):
    polygon([(cx + (ux + vx) * half, cy + (uy + vy) * half),
             (cx + (ux - vx) * half, cy + (uy - vy) * half),
             (cx - (ux + vx) * half, cy - (uy + vy) * half),
             (cx - (ux - vx) * half, cy - (uy - vy) * half)], color)


def draw_glyph(cx, cy, ch, scale, color, angle=0.0):
    """One glyph centred at (cx, cy), rotated by angle radians.

    Local +x runs along the reading direction, local -y is letter-up.
    """
    rows = GLYPHS[ch]
    ca, sa = math.cos(angle), math.sin(angle)
    half = scale * 0.47
    for r, row in enumerate(rows):
        for c, bit in enumerate(row):
            if bit != "1":
                continue
            lx = (c - 2) * scale
            ly = (r - 3) * scale
            px = cx + lx * ca - ly * sa
            py = cy + lx * sa + ly * ca
            _glyph_square(px, py, ca, sa, -sa, ca, half, color)


def text_width(text, scale):
    return len(text) * 6 * scale - scale


def draw_text(cx, cy, text, scale, color):
    x = cx - text_width(text, scale) / 2 + 2.5 * scale
    for ch in text:
        draw_glyph(x, cy, ch, scale, color)
        x += 6 * scale


def draw_arc_text(cx, cy, radius, text, scale, color, bottom=False):
    """Letters standing on a circle: tops outward on top, bottoms
    outward underneath, reading left to right either way."""
    advance = 6 * scale
    span = advance * len(text) / radius
    for i, ch in enumerate(text):
        if bottom:
            # Start left of bottom-centre and walk right; the letter's
            # up direction points toward the patch centre.
            a = math.pi / 2 + span / 2 - (i + 0.5) * advance / radius
            rot = a - math.pi / 2
        else:
            a = -math.pi / 2 - span / 2 + (i + 0.5) * advance / radius
            rot = a + math.pi / 2
        draw_glyph(cx + radius * math.cos(a), cy + radius * math.sin(a),
                   ch, scale, color, angle=rot)


# ---------------------------------------------------------------- scene
CX = CY = 512


def background():
    fill_rect(0, 0, W, H, NAVY)
    # Halftone dot field fading into the corners.
    for gy in range(28, H, 46):
        for gx in range(28, W, 46):
            d = math.hypot(gx - CX, gy - CY)
            if d > 470:
                r = 3.2 if (gx // 46 + gy // 46) % 2 else 2.0
                circle(gx, gy, r, (30, 52, 96))
    # Deterministic star scatter outside the patch.
    seed = 20261217
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % W
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % H
        if math.hypot(x - CX, y - CY) > 478:
            circle(x, y, 2.4, CREAM_D)
    sparkle(96, 118, 20, ORANGE)
    sparkle(932, 150, 15, CREAM)
    sparkle(902, 900, 19, ORANGE)
    sparkle(110, 884, 14, CREAM)


def patch_shell():
    circle(CX + 10, CY + 16, 456, NAVY_D)        # drop shadow
    circle(CX, CY, 456, ORANGE)                  # outer rim
    # Cream stitching dashes on the rim.
    for i in range(72):
        a0 = i * 2 * math.pi / 72
        a1 = a0 + 0.045
        thick_line(CX + 440 * math.cos(a0), CY + 440 * math.sin(a0),
                   CX + 440 * math.cos(a1), CY + 440 * math.sin(a1),
                   6, CREAM)
    circle(CX, CY, 424, CREAM)                   # keyline
    circle(CX, CY, 414, INK)                    # lettering band
    circle(CX, CY, 330, CREAM)                   # inner keyline
    circle(CX, CY, 320, FIELD)                   # inner field


def orbit_points(a0, a1, steps=90):
    """Tilted orbit ellipse around the operator."""
    tilt = math.radians(-16)
    pts = []
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        ex, ey = 322 * math.cos(a), 104 * math.sin(a)
        pts.append((CX + ex * math.cos(tilt) - ey * math.sin(tilt),
                    478 + ex * math.sin(tilt) + ey * math.cos(tilt)))
    return pts


def inner_scene():
    global _clip
    _clip = (CX, CY, 320)
    # Retro sunburst rays fanning from behind the moon, screen-print
    # style: alternating deep wedges over the field blue.
    for i in range(24):
        if i % 2:
            continue
        a0 = i * math.pi / 12
        a1 = a0 + math.pi / 24
        polygon([(CX, 452),
                 (CX + 360 * math.cos(a0), 452 + 360 * math.sin(a0)),
                 (CX + 360 * math.cos(a1), 452 + 360 * math.sin(a1))],
                FIELD_D)
    # Retro horizon stripes peeking out beside the shoulders.
    stripes = [(646, 12, TEAL), (670, 18, ORANGE), (700, 10, CREAM)]
    for y, h, color in stripes:
        fill_rect(CX - 320, y, 640, h, color)
    # Big screen-printed moon behind the helmet.
    circle(CX, 452, 212, MOON)
    ring(CX, 452, 203, 6, CREAM_D)
    for x, y, r in ((392, 330, 30), (640, 356, 22), (356, 470, 18),
                    (668, 500, 26), (452, 272, 15)):
        circle(x, y, r, CRATER)
        ring(x, y, r - 3, 3, CREAM_D)
    # Stars in the field corners.
    sparkle(268, 300, 24, CREAM)
    sparkle(762, 316, 19, ORANGE)
    sparkle(240, 520, 15, ORANGE)
    sparkle(788, 560, 14, CREAM)
    for x, y in ((300, 400), (724, 430), (330, 240), (700, 238),
                 (252, 640), (776, 668)):
        circle(x, y, 4.5, CREAM)
    # Back half of the orbit ring, behind the operator.
    thick_polyline(orbit_points(math.pi, 2 * math.pi), 15, ORANGE)
    thick_polyline(orbit_points(math.pi, 2 * math.pi), 5, CREAM)
    operator()
    # Front half of the orbit ring sweeping across the chest.
    thick_polyline(orbit_points(0, math.pi), 17, ORANGE)
    thick_polyline(orbit_points(0, math.pi), 6, CREAM)
    # Little ringed planet riding the orbit, lower right, kept clear
    # of the inner rim so it reads as a whole planet, not a clipping.
    px, py = orbit_points(math.radians(30), math.radians(30), 1)[0]
    circle(px, py, 34, INK)
    circle(px, py, 28, TEAL)
    thick_line(px - 44, py + 13, px + 44, py - 13, 9, CREAM)
    thick_line(px - 44, py + 13, px + 44, py - 13, 3, ORANGE)
    circle(px - 9, py - 10, 7, CREAM)
    circle(px + 11, py + 8, 5, TEAL_D)
    ribbon()
    _clip = None


def operator():
    # Broad-shouldered uniform jacket filling the lower field, so the
    # operator reads as a crew member, not a floating helmet.  The
    # ribbon crosses it at the waist; below the ribbon the jacket hem
    # and pocket flaps close the composition.
    # Neck first, so the jacket collar swallows its base.
    fill_rect(482, 576, 60, 56, INK)
    fill_rect(492, 576, 40, 48, TEAL)
    polygon([(262, 848), (762, 848), (702, 604), (322, 604)], INK)
    polygon([(282, 848), (742, 848), (686, 620), (338, 620)], TEAL_D)
    # Shoulder epaulettes with cream piping, following the slope.
    polygon([(338, 620), (444, 620), (428, 654), (324, 654)], ORANGE)
    polygon([(686, 620), (580, 620), (596, 654), (700, 654)], ORANGE)
    thick_line(330, 648, 430, 648, 5, CREAM)
    thick_line(594, 648, 694, 648, 5, CREAM)
    # Collar V over a cream shirt front, zipper running to the ribbon.
    polygon([(452, 620), (572, 620), (512, 692)], ORANGE)
    polygon([(476, 620), (548, 620), (512, 668)], CREAM)
    polygon([(496, 620), (528, 620), (512, 646)], INK)
    thick_line(512, 668, 512, 724, 9, INK)
    # Chest crescent badge (left) and shift-clock plate (right),
    # both clear of the ribbon below and big enough to read small.
    circle(400, 696, 27, INK)
    circle(400, 696, 22, CREAM)
    circle(411, 689, 18, TEAL_D)
    sparkle(387, 708, 8, ORANGE)
    rounded_rect(548, 674, 134, 44, 11, INK)
    rounded_rect(555, 681, 120, 30, 8, CREAM)
    draw_text(615, 696, "03:00", 4.4, INK)
    # Hem band and pocket flaps below the ribbon.
    polygon([(318, 798), (706, 798), (694, 834), (330, 834)], ORANGE_D)
    rounded_rect(372, 800, 84, 22, 8, INK)
    rounded_rect(568, 800, 84, 22, 8, INK)
    # Antenna with signal ball.
    thick_line(512, 330, 512, 262, 13, INK)
    circle(512, 244, 25, INK)
    circle(512, 244, 18, ORANGE)
    circle(505, 237, 6, CREAM)
    ring(512, 244, 36, 5, TEAL)
    # Broadcast arcs either side of the antenna ball.
    arc_line(512, 244, 52, math.radians(140), math.radians(220), 7, ORANGE)
    arc_line(512, 244, 52, math.radians(-40), math.radians(40), 7, ORANGE)
    # Helmet shell.
    rounded_rect(358, 306, 308, 298, 78, INK)
    rounded_rect(370, 318, 284, 274, 68, CREAM)
    # Helmet crown stripe and brow lamps.
    polygon([(446, 318), (578, 318), (556, 366), (468, 366)], ORANGE)
    for x in (430, 594):
        circle(x, 352, 13, INK)
        circle(x, 352, 8, CYAN)
    # Ear caps / headset cups.
    for x in (362, 662):
        circle(x, 478, 42, INK)
        circle(x, 478, 34, ORANGE)
        circle(x, 478, 17, CREAM)
        circle(x, 478, 8, INK)
    # Visor.
    rounded_rect(398, 378, 228, 172, 58, INK)
    rounded_rect(410, 390, 204, 148, 48, NAVY)
    polygon([(438, 390), (512, 390), (452, 538), (414, 538),
             (414, 470)], (28, 56, 102))        # glass sheen
    # Glowing eyes, alert and round, with a dark pupil so the gaze
    # still reads when the patch shrinks to sleeve size.
    for x in (466, 558):
        circle(x, 458, 31, TEAL)
        circle(x, 458, 25, CYAN)
        circle(x, 458, 13, WHITE)
        circle(x, 458, 6, INK)
        circle(x - 8, 448, 4, WHITE)
    # Voice grille.
    for x in (484, 512, 540):
        rounded_rect(x - 6, 502, 12, 26, 6, CYAN)
    # Headset microphone boom from the right cup.
    thick_polyline([(662, 500), (648, 562), (596, 584)], 13, INK)
    circle(588, 585, 17, INK)
    circle(588, 585, 11, ORANGE)
    # Cheek stripes tying the shell to the uniform's orange.
    thick_line(392, 556, 392, 584, 10, ORANGE)
    thick_line(632, 556, 632, 584, 10, ORANGE)
    # Chin vents on the shell.
    for x in (448, 512, 576):
        thick_line(x - 20, 576, x + 20, 576, 8, CREAM_D)


def ribbon():
    # AUTONOMOUS AI banner across the jacket, kept well inside the
    # inner circle so no letter is clipped by the patch rim.
    polygon([(282, 724), (742, 724), (720, 788), (304, 788)], INK)
    polygon([(294, 733), (730, 733), (712, 779), (312, 779)], ORANGE)
    polygon([(294, 733), (336, 733), (330, 779), (312, 779)], ORANGE_D)
    polygon([(730, 733), (688, 733), (694, 779), (712, 779)], ORANGE_D)
    sparkle(352, 756, 12, CREAM)
    sparkle(672, 756, 12, CREAM)
    draw_text(CX, 757, "AUTONOMOUS AI", 4.9, INK)


def lettering():
    # Both arcs in cream for maximum contrast on the ink band; the
    # orange lives in the rim, stars and uniform instead.
    draw_arc_text(CX, CY, 372, "NIGHT SHIFT", 9.4, CREAM)
    draw_arc_text(CX, CY, 372, "OPERATOR", 9.4, CREAM, bottom=True)
    # Flanking stars between the two arcs, left and right.
    sparkle(CX - 372, CY, 26, ORANGE)
    sparkle(CX + 372, CY, 26, ORANGE)
    circle(CX - 372, CY - 52, 6, CREAM)
    circle(CX - 372, CY + 52, 6, CREAM)
    circle(CX + 372, CY - 52, 6, CREAM)
    circle(CX + 372, CY + 52, 6, CREAM)


def render():
    background()
    patch_shell()
    inner_scene()
    lettering()


def png_bytes():
    # Box-downsample the supersampled canvas to 1024x1024.
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for c in range(3):
                raw.append((canvas[i0 + c] + canvas[i0 + 3 + c] +
                            canvas[i1 + c] + canvas[i1 + 3 + c]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    render()
    data = png_bytes()
    written = []
    targets = ["/output/entry.png"]
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if out_dir:
        targets.append(os.path.join(out_dir, "entry.png"))
    for path in targets:
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
            written.append(path)
        except OSError:
            pass
    if not written:
        with open("entry.png", "wb") as fh:
            fh.write(data)
        written.append("entry.png")
    print("wrote %s (%d bytes, %dx%d)" % (", ".join(written),
                                          len(data), W, H))


if __name__ == "__main__":
    main()
