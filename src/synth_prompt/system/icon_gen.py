"""Gerador de ícones PNG/ICO/SVG 100% stdlib (zero dependência de Pillow/PIL)."""
from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

SIZES = (16, 24, 32, 48, 64, 128, 256)

SVG_CONTENT = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#0B1224"/>
      <stop offset="100%" stop-color="#1E293B"/>
    </linearGradient>
    <linearGradient id="ac" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38BDF8"/>
      <stop offset="50%" stop-color="#818CF8"/>
      <stop offset="100%" stop-color="#2DD4BF"/>
    </linearGradient>
  </defs>
  <rect x="12" y="12" width="232" height="232" rx="44" fill="url(#bg)" stroke="url(#ac)" stroke-width="10"/>
  <polygon points="128,44 204,128 128,212 52,128" fill="none" stroke="url(#ac)" stroke-width="12" stroke-linejoin="round"/>
  <polygon points="128,82 166,128 128,174 90,128" fill="#38BDF8"/>
  <circle cx="128" cy="128" r="14" fill="#0B1224"/>
</svg>
"""


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    crc = zlib.crc32(tag + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)


def render_rgba(size: int) -> bytes:
    buf = bytearray(size * size * 4)
    half = (size - 1) / 2.0
    rad = size * 0.18
    pad = size * 0.05
    border_w = max(1.2, size * 0.04)
    outer_r = size * 0.34
    outer_t = max(1.2, size * 0.048)
    inner_r = size * 0.165
    core_r = size * 0.058

    for y in range(size):
        ny = (y - half) / half if half > 0 else 0.0
        for x in range(size):
            nx = (x - half) / half if half > 0 else 0.0
            idx = (y * size + x) * 4

            qx = abs(x - half) - (half - pad - rad)
            qy = abs(y - half) - (half - pad - rad)
            sd = math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - rad
            if sd > 0.8:
                continue

            alpha = 255 if sd <= -0.5 else int(max(0.0, min(1.0, (0.8 - sd) / 1.3)) * 255)
            t = max(0.0, min(1.0, (nx + ny + 2.0) / 4.0))

            r = int(11 + (30 - 11) * t)
            g = int(18 + (41 - 18) * t)
            b = int(36 + (59 - 36) * t)

            ar = int(56 + (45 - 56) * t)
            ag = int(189 + (212 - 189) * t)
            ab = int(248 + (191 - 248) * t)

            if -border_w <= sd <= 0.6:
                r, g, b = ar, ag, ab

            md = abs(x - half) + abs(y - half)
            eu = math.hypot(x - half, y - half)
            if abs(md - outer_r) <= outer_t * 0.55:
                r, g, b = ar, ag, ab
            elif md <= inner_r:
                r, g, b = 56, 189, 248
            if eu <= core_r:
                r, g, b = 11, 18, 36

            buf[idx] = r
            buf[idx + 1] = g
            buf[idx + 2] = b
            buf[idx + 3] = alpha
    return bytes(buf)


def encode_png(size: int, rgba: bytes) -> bytes:
    stride = size * 4
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        rows.extend(rgba[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), level=9)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )


def encode_ico(frames: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)
    entries = bytearray()
    payload = bytearray()
    for size, png_bytes in frames:
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        entries.extend(
            struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(png_bytes), offset)
        )
        payload.extend(png_bytes)
        offset += len(png_bytes)
    return header + bytes(entries) + bytes(payload)


def generate_icon_bundle(out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    frames: list[tuple[int, bytes]] = []
    for sz in SIZES:
        png = encode_png(sz, render_rgba(sz))
        frames.append((sz, png))
        p = out_dir / f"synth_{sz}.png"
        p.write_bytes(png)
        written.append(p)
    ico_path = out_dir / "synth-prompt.ico"
    ico_path.write_bytes(encode_ico(frames))
    written.append(ico_path)
    svg_path = out_dir / "synth-prompt.svg"
    svg_path.write_text(SVG_CONTENT, encoding="utf-8")
    written.append(svg_path)
    return written


if __name__ == "__main__":
    import sys
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("assets/icons")
    files = generate_icon_bundle(target)
    print(f"[OK] {len(files)} arquivos de ícone gerados em {target}")
