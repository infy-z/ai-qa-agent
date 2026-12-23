#!/usr/bin/env python3
"""Generate Tauri bundle icons (PNG/ICO/ICNS) with stdlib only.

Binary icons are not pushed through the GitHub connector, so CI runs
this before `tauri build`. Draws a simple DebugAgent mark: dark rounded
square, cyan bug dot + antennae, white check.
"""
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "src-tauri" / "icons"


def png(size: int) -> bytes:
    rows = []
    c = size / 2
    for y in range(size):
        row = bytearray(b"\x00")
        for x in range(size):
            # rounded-square background
            m = size * 0.06
            inside = m <= x < size - m and m <= y < size - m
            r, g, b, a = (11, 18, 32, 255) if inside else (0, 0, 0, 0)
            d = ((x - c) ** 2 + (y - c) ** 2) ** 0.5
            if d < size * 0.30:  # cyan body
                r, g, b, a = 34, 211, 238, 255
            if d < size * 0.17:  # dark core
                r, g, b, a = 11, 18, 32, 255
            if abs(x - c) < size * 0.035 and c - size * 0.13 < y < c + size * 0.13:
                r, g, b, a = 255, 255, 255, 255  # spine
            row += bytes((r, g, b, a))
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


def ico(pngs):
    header = struct.pack("<HHH", 0, 1, len(pngs))
    offset = 6 + 16 * len(pngs)
    entries, blobs = b"", b""
    for size, data in pngs:
        entries += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0,
                               1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    return header + entries + blobs


def icns(png512, png256):
    def elem(tag, data):
        return tag + struct.pack(">I", len(data) + 8) + data
    body = elem(b"ic10", png512) + elem(b"ic08", png256)
    return b"icns" + struct.pack(">I", len(body) + 8) + body


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    sizes = {32: "32x32.png", 128: "128x128.png", 256: "128x128@2x.png",
             512: "icon.png"}
    data = {}
    for size, name in sizes.items():
        data[size] = png(size)
        (OUT / name).write_bytes(data[size])
    (OUT / "icon.ico").write_bytes(ico([(32, data[32]), (128, data[128]),
                                        (256, data[256])]))
    (OUT / "icon.icns").write_bytes(icns(data[512], data[256]))
    print("icons:", sorted(p.name for p in OUT.iterdir()))


if __name__ == "__main__":
    main()
