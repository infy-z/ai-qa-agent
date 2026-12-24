#!/usr/bin/env python3
"""Generate Anexo Tauri bundle icons (PNG/ICO/ICNS) from the final logo.

Source of truth: docs/branding/anexo-logo-final.webp (orbit ring around
a spark core, chosen by Md for v1.0 branding/app icon/README).

Preferred path uses Pillow to rasterise the real logo. CI runners may
not have Pillow, so a stdlib-only fallback draws the same mark
(cream rounded square, indigo orbit rings, spark core) pixel by pixel.
Either way the output set is identical:

    icons/32x32.png  icons/128x128.png  icons/128x128@2x.png (256)
    icons/icon.png (512)  icons/icon.ico  icons/icon.icns

Usage: python3 tauri-app/scripts/generate-icons.py
"""
import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LOGO = ROOT / "docs" / "branding" / "anexo-logo-final.webp"
OUT = Path(__file__).resolve().parent.parent / "src-tauri" / "icons"

CREAM = (247, 235, 200, 255)
INDIGO = (38, 34, 128, 255)


# ---------------------------------------------------------------- Pillow
def pillow_pngs(sizes):
    """Rasterise the real logo; return {size: png_bytes} or None."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    if not LOGO.exists():
        return None
    import io

    logo = Image.open(LOGO).convert("RGB")
    # The mark sits in the middle ~70% of the square; crop in so the
    # icon reads at 32px, keeping a cream margin around the orbit ring.
    w, h = logo.size
    inset = int(min(w, h) * 0.10)
    logo = logo.crop((inset, inset, w - inset, h - inset))

    out = {}
    for size in sizes:
        img = logo.resize((size, size), Image.LANCZOS).convert("RGBA")
        # Rounded-corner mask (transparent outside), like a modern app icon.
        mask = Image.new("L", (size, size), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, size - 1, size - 1], radius=int(size * 0.18), fill=255
        )
        img.putalpha(mask)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        out[size] = buf.getvalue()
    return out


# ------------------------------------------------------- stdlib fallback
def _png_bytes(size, pixel):
    rows = []
    for y in range(size):
        row = bytearray(b"\x00")
        for x in range(size):
            row += bytes(pixel(x, y, size))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def _fallback_pixel(x, y, size):
    """Cream rounded square + indigo orbit rings + spark, echoing the logo."""
    # Rounded-square clip.
    r = size * 0.18
    cx = min(max(x, r), size - r)
    cy = min(max(y, r), size - r)
    if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
        return (0, 0, 0, 0)
    px, py = (x - size / 2) / size, (y - size / 2) / size
    d = math.hypot(px, py)
    ang = math.degrees(math.atan2(-py, px))  # 0=east, 90=north
    # Outer orbit ring with a gap at upper-right (the logo's knot notch).
    if 0.375 < d < 0.435 and not (28 < ang < 62):
        return INDIGO
    # Inner orbit ring with a gap at lower-left.
    if 0.225 < d < 0.285 and not (-158 < ang < -112):
        return INDIGO
    # Spark core: four-point star, |x|^0.6 + |y|^0.6 style falloff.
    if (abs(px) / 0.085) ** 0.65 + (abs(py) / 0.085) ** 0.65 < 1:
        return INDIGO
    return CREAM


def fallback_pngs(sizes):
    return {size: _png_bytes(size, _fallback_pixel) for size in sizes}


# ------------------------------------------------------------------ packs
def ico(pngs):
    """ICO container embedding PNGs; pngs = [(size, bytes), ...]."""
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = b"", b""
    for size, data in pngs:
        entries += struct.pack(
            "<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset
        )
        blobs += data
        offset += len(data)
    return header + entries + blobs


def icns(png_by_size):
    """ICNS container; tags map to their true pixel sizes."""

    def elem(tag, data):
        return tag + struct.pack(">I", len(data) + 8) + data

    body = b"".join(
        elem(tag, png_by_size[size])
        for tag, size in ((b"ic07", 128), (b"ic08", 256),
                          (b"ic09", 512), (b"ic10", 1024))
    )
    return b"icns" + struct.pack(">I", len(body) + 8) + body


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sizes = [16, 32, 48, 128, 256, 512, 1024]
    pngs = pillow_pngs(sizes)
    source = f"Pillow + {LOGO.relative_to(ROOT)}"
    if pngs is None:
        pngs = fallback_pngs(sizes)
        source = "stdlib fallback (Pillow/logo unavailable)"
    names = {32: "32x32.png", 128: "128x128.png",
             256: "128x128@2x.png", 512: "icon.png"}
    for size, name in names.items():
        (OUT / name).write_bytes(pngs[size])
    (OUT / "icon.ico").write_bytes(
        ico([(s, pngs[s]) for s in (16, 32, 48, 128, 256)])
    )
    (OUT / "icon.icns").write_bytes(icns(pngs))
    print(f"icons ({source}):", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
