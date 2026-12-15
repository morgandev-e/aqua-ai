"""Aqua brand self-knowledge and a small reference-image helper (no model, no network, stdlib only).

Aqua has no general vision tool in core/ yet. Until she does, this helper gives her (and any vision
step added later) three things: the path of the official reference lockup, the brand spec with the
exact hex colors parsed live from aqua.svg, and compare_image(), a stdlib PNG check that reports how
much of a screenshot uses the brand palette and whether its background is the near-black navy.
It cannot "see" shapes; it only measures colors. Shape checks need a vision-capable model.
"""
import re
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SVG = ROOT / "aqua.svg"
REFERENCE = ROOT / "assets" / "brand" / "aqua-logo-official.png"
BACKGROUND = "#010819"  # measured from the official PNG; aqua.svg itself has no background
WORDMARK = "#ffffff"

PART_NAMES = {
    "left-ribbon": "left leg (light aqua)",
    "right-ribbon": "right leg (deep teal to bright cyan)",
    "wave": "wave crossbar",
    "core": "core dot",
}
STOP_ROLES = {
    "left-ribbon": ("top highlight", "mid", "bottom-left foot"),
    "right-ribbon": ("deep teal at the fold near the apex", "mid teal", "bright cyan", "lightest cyan at the lower-right foot"),
    "wave": ("left end", "bright cyan crest", "bright cyan", "right end"),
    "core": ("top-left", "bottom-right"),
}


def palette(svg_path=SVG):
    """{part: [hex, ...]} in gradient order, parsed from aqua.svg (the single source of truth)."""
    text = Path(svg_path).read_text(encoding="utf-8")
    out = {}
    for m in re.finditer(r'<linearGradient id="([\w-]+)".*?</linearGradient>', text, re.S):
        out[m.group(1)] = re.findall(r'stop-color="(#[0-9a-fA-F]{6})"', m.group(0))
    return out


def spec():
    """The brand spec as plain text (used by Aqua when asked about her logo or brand)."""
    pal = palette()
    lines = [
        "Aqua logo = one continuous folded ribbon shaped like a rounded 'A', plus a lowercase wordmark.",
        "Parts: a light-aqua LEFT leg; a RIGHT leg that runs from deep teal (at the fold near the apex) to "
        "bright cyan (lower right); a smooth WAVE crossbar across the bottom joining the feet; and a solid "
        "bright-cyan CORE DOT inside the A's opening, above the wave (it looks glowing because it is the "
        "brightest cyan on near-black; the files have no blur or halo).",
        "Exact colors from aqua.svg:",
    ]
    for part, stops in pal.items():
        roles = STOP_ROLES.get(part, ())
        desc = ", ".join(s + (" (" + roles[i] + ")" if i < len(roles) else "") for i, s in enumerate(stops))
        lines.append("- " + PART_NAMES.get(part, part) + ": " + desc)
    lines += [
        "Wordmark: white (" + WORDMARK + ") lowercase 'aqua' in a rounded geometric sans, centered below the mark, "
        "about 90% of the mark's width.",
        "Background: near-black navy (about " + BACKGROUND + ").",
        "Rules: use on dark backgrounds; keep clear space around the mark of at least one wordmark 'a' width "
        "(about 20% of the mark's width); never recolor, stretch, rotate, outline or add effects.",
        "Reference files: assets/brand/aqua-logo-official.png (full lockup) and aqua.svg (mark only).",
    ]
    return "\n".join(lines)


def reference_path():
    """Absolute path of the official lockup PNG (for vision tools), or None if it is missing."""
    return str(REFERENCE) if REFERENCE.is_file() else None


def _hex_rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def read_png(path):
    """Minimal PNG reader: (width, height, channels, rows) for 8-bit RGB/RGBA, non-interlaced."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Not a PNG file.")
    pos, idat, head = 8, [], None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if not head:
        raise ValueError("PNG has no header.")
    w, h, depth, ctype, _, _, interlace = head
    if depth != 8 or ctype not in (2, 6) or interlace:
        raise ValueError("Only 8-bit RGB/RGBA non-interlaced PNG is supported.")
    ch = 3 if ctype == 2 else 4
    raw, stride = zlib.decompress(b"".join(idat)), w * ch
    rows, prev = [], bytearray(stride)
    for y in range(h):
        base = y * (stride + 1)
        f, line = raw[base], bytearray(raw[base + 1:base + 1 + stride])
        for i in range(stride):
            a = line[i - ch] if i >= ch else 0
            b, c = prev[i], (prev[i - ch] if i >= ch else 0)
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + ((a + b) >> 1)) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, ch, rows


def compare_image(path, step=4, tolerance=60):
    """Color-only comparison of a PNG against the brand palette. Returns a dict, never raises on
    ordinary images: {background, background_is_navy, brand_share, matched_parts, verdict}."""
    w, h, ch, rows = read_png(path)
    pal = {part: [_hex_rgb(c) for c in stops] for part, stops in palette().items()}
    navy = _hex_rgb(BACKGROUND)
    total = navy_n = brand_n = 0
    hits = {part: 0 for part in pal}
    corner = rows[2][6 * ch:6 * ch + 3]
    for y in range(0, h, step):
        row = rows[y]
        for x in range(0, w, step):
            r, g, b = row[x * ch], row[x * ch + 1], row[x * ch + 2]
            total += 1
            if abs(r - navy[0]) + abs(g - navy[1]) + abs(b - navy[2]) < 30:
                navy_n += 1
                continue
            for part, cols in pal.items():
                if any(abs(r - c[0]) + abs(g - c[1]) + abs(b - c[2]) < tolerance for c in cols):
                    hits[part] += 1
                    brand_n += 1
                    break
    bg = "#%02x%02x%02x" % tuple(corner)
    share = brand_n / max(1, total - navy_n)
    matched = sorted(p for p, n in hits.items() if n >= max(3, total * 0.0005))
    return {
        "background": bg,
        "background_is_navy": abs(corner[0] - navy[0]) + abs(corner[1] - navy[1]) + abs(corner[2] - navy[2]) < 40,
        "brand_share": round(share, 3),
        "matched_parts": matched,
        "verdict": "palette matches the Aqua logo" if len(matched) >= 3 and share > 0.5 else "palette does not clearly match",
        "note": "Color check only; it cannot confirm the shapes.",
    }
