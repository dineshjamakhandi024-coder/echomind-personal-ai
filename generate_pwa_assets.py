"""Generate professional EchoMind AI PNG app icons, maskable icon, splash screens & video poster.

Works 100% offline. Uses Pillow (PIL) for crisp anti-aliased rendering when available,
and falls back to a pure-Python standard-library PNG encoder (zlib + struct) so zero
extra downloads or pip installs are ever required.
"""

from __future__ import annotations

import math
from pathlib import Path
import struct
import zlib

BASE_DIR = Path(__file__).resolve().parent
OUT_DIR = BASE_DIR / "assets" / "icons"


def _mix(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _write_png_rgb(path: Path, width: int, height: int, rows: bytearray) -> None:
    """Write an 8-bit RGB PNG using only Python stdlib."""
    raw = bytearray()
    stride = width * 3
    for y in range(height):
        raw.append(0)  # filter type 0
        raw.extend(rows[y * stride : (y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    path.write_bytes(png)


def _render_icon_stdlib(path: Path, size: int, maskable: bool = False) -> None:
    """Pure-stdlib futuristic midnight-navy AI circuit-chip icon renderer."""
    buf = bytearray(size * size * 3)
    cx = size * 0.5
    cy = size * 0.5
    scale = 0.72 if maskable else 0.88
    half_box = size * 0.25 * scale
    stroke = max(2.0, size * 0.022 * scale)
    pin_len = size * 0.11 * scale
    pin_half_w = max(1.5, size * 0.015 * scale)
    pin_offsets = (-0.58, 0.0, 0.58)
    outer_r = size * 0.18 * scale
    core_r = size * 0.095 * scale

    bg_top = (3, 7, 24)
    bg_bot = (2, 5, 16)
    chip_fill = (8, 16, 44)
    cyan = (34, 211, 238)
    violet = (139, 92, 246)
    glow_col = (14, 165, 233)

    idx = 0
    for y in range(size):
        fy = y / max(1, size - 1)
        base_bg = _mix(bg_top, bg_bot, fy)
        dy = y - cy
        for x in range(size):
            fx = x / max(1, size - 1)
            dx = x - cx
            dist = math.hypot(dx, dy)

            # Soft radial cosmic glow behind chip
            glow = max(0.0, 1.0 - dist / (size * 0.48))
            col = _mix(base_bg, (18, 38, 86), glow * glow * 0.65)

            adx = abs(dx)
            ady = abs(dy)
            grad_t = max(0.0, min(1.0, (fx + fy) * 0.5))
            accent = _mix(cyan, violet, grad_t)

            # Circuit pins extending from chip edges
            in_pin = False
            for po in pin_offsets:
                p_pos = po * half_box
                if half_box <= adx <= half_box + pin_len and abs(dy - p_pos) <= pin_half_w:
                    in_pin = True
                    break
                if half_box <= ady <= half_box + pin_len and abs(dx - p_pos) <= pin_half_w:
                    in_pin = True
                    break
                # End pad dot
                pad_d = min(
                    math.hypot(adx - (half_box + pin_len + stroke * 0.5), dy - p_pos),
                    math.hypot(dx - p_pos, ady - (half_box + pin_len + stroke * 0.5)),
                )
                if pad_d <= pin_half_w * 1.9:
                    in_pin = True
                    break
            if in_pin:
                col = _mix(accent, (224, 242, 254), 0.25)

            # Rounded chip body + glowing border
            corner_r = size * 0.055 * scale
            qx = max(0.0, adx - (half_box - corner_r))
            qy = max(0.0, ady - (half_box - corner_r))
            sdf_box = math.hypot(qx, qy) - corner_r
            if sdf_box < -stroke:
                inner_g = max(0.0, 1.0 - dist / (half_box * 1.15))
                col = _mix(chip_fill, (20, 48, 98), inner_g * 0.55)
            elif sdf_box <= stroke * 0.45:
                col = accent
            elif sdf_box <= stroke * 2.4:
                halo = 1.0 - (sdf_box - stroke * 0.45) / (stroke * 1.95)
                col = _mix(col, glow_col, max(0.0, halo) * 0.45)

            # Outer subtle ring & glowing AI core
            ring_d = abs(dist - outer_r)
            if ring_d <= stroke * 0.48:
                col = _mix(cyan, violet, (dx / max(1.0, outer_r)) * 0.5 + 0.5)
            if dist <= core_r:
                c_t = dist / max(1.0, core_r)
                col = _mix((224, 242, 254), accent, c_t * 0.9)
            elif dist <= core_r * 2.1:
                c_halo = 1.0 - (dist - core_r) / (core_r * 1.1)
                col = _mix(col, cyan, max(0.0, c_halo) * 0.38)

            buf[idx] = col[0]
            buf[idx + 1] = col[1]
            buf[idx + 2] = col[2]
            idx += 3

    _write_png_rgb(path, size, size, buf)


def _render_splash_stdlib(path: Path, width: int, height: int, poster_mode: bool = False) -> None:
    """Render a sleek dark midnight-navy splash screen / video poster (pure stdlib)."""
    buf = bytearray(width * height * 3)
    cx = width * 0.5
    cy = height * (0.5 if poster_mode else 0.46)
    min_dim = min(width, height)
    bg_dark = (2, 5, 16)
    grid_step = max(40, min_dim // 12)
    icon_half = min_dim * (0.14 if poster_mode else 0.16)
    stroke = max(2.0, min_dim * 0.008)
    cyan = (34, 211, 238)
    violet = (139, 92, 246)

    idx = 0
    for y in range(height):
        dy = y - cy
        ady = abs(dy)
        on_h_grid = (y % grid_step == 0)
        for x in range(width):
            dx = x - cx
            adx = abs(dx)
            dist = math.hypot(dx, dy)
            glow = max(0.0, 1.0 - dist / (min_dim * 0.62))
            col = _mix(bg_dark, (14, 34, 78), glow * glow * 0.85)

            # Subtle motherboard grid lines
            if (on_h_grid or (x % grid_step == 0)) and glow > 0.08:
                col = _mix(col, (26, 86, 152), glow * 0.28)

            # Diagonal electric traces from center
            if dist > icon_half * 1.1 and dist < min_dim * 0.48:
                if abs(adx - ady) <= 1.2 or adx <= 1.1 or ady <= 1.1:
                    t_fade = max(0.0, 1.0 - (dist - icon_half) / (min_dim * 0.38))
                    col = _mix(col, cyan, t_fade * 0.55)

            # Central glowing processor emblem
            if adx <= icon_half and ady <= icon_half:
                edge = min(icon_half - adx, icon_half - ady)
                if edge <= stroke:
                    col = _mix(cyan, violet, (dx + dy) / max(1.0, icon_half * 2.0) * 0.5 + 0.5)
                else:
                    col = _mix((7, 15, 38), (18, 48, 98), max(0.0, 1.0 - dist / icon_half) * 0.55)
            if dist <= icon_half * 0.34:
                col = _mix((224, 242, 254), cyan, dist / max(1.0, icon_half * 0.34))
            elif dist <= icon_half * 0.72 and abs(dist - icon_half * 0.56) <= stroke * 0.55:
                col = _mix(cyan, violet, (dx / max(1.0, icon_half)) * 0.5 + 0.5)

            buf[idx] = col[0]
            buf[idx + 1] = col[1]
            buf[idx + 2] = col[2]
            idx += 3

    _write_png_rgb(path, width, height, buf)


def _generate_with_pillow() -> bool:
    try:
        from PIL import Image, ImageDraw, ImageFilter, ImageFont  # type: ignore
    except ImportError:
        return False

    OUT_DIR.mkdir(parents=True, exist_ok=True)

    def draw_icon(size: int, maskable: bool) -> Image.Image:
        ss = 2  # supersampling for razor-sharp anti-aliasing
        w = size * ss
        img = Image.new("RGBA", (w, w), (2, 5, 16, 255))
        draw = ImageDraw.Draw(img)

        # Deep cosmic vertical gradient
        for y in range(0, w, 4):
            t = y / max(1, w)
            c = _mix((5, 12, 36), (2, 5, 16), t)
            draw.rectangle([0, y, w, y + 4], fill=(*c, 255))

        cx = cy = w // 2
        scale = 0.72 if maskable else 0.88
        half = int(w * 0.25 * scale)
        rad = int(w * 0.06 * scale)
        stroke = max(4, int(w * 0.022 * scale))

        # Ambient radial glow layer
        glow_layer = Image.new("RGBA", (w, w), (0, 0, 0, 0))
        gd = ImageDraw.Draw(glow_layer)
        gd.ellipse(
            [cx - int(w * 0.36 * scale), cy - int(w * 0.36 * scale), cx + int(w * 0.36 * scale), cy + int(w * 0.36 * scale)],
            fill=(14, 165, 233, 95),
        )
        glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=w * 0.09))
        img = Image.alpha_composite(img, glow_layer)
        draw = ImageDraw.Draw(img)

        # Circuit pins & terminal pads
        pin_len = int(w * 0.105 * scale)
        pin_w = max(3, int(w * 0.017 * scale))
        pad_r = int(pin_w * 1.15)
        for off in (-0.56, 0.0, 0.56):
            p = int(off * half)
            # Top & bottom
            draw.line([(cx + p, cy - half), (cx + p, cy - half - pin_len)], fill=(34, 211, 238, 255), width=pin_w)
            draw.ellipse([cx + p - pad_r, cy - half - pin_len - pad_r, cx + p + pad_r, cy - half - pin_len + pad_r], fill=(125, 211, 252, 255))
            draw.line([(cx + p, cy + half), (cx + p, cy + half + pin_len)], fill=(139, 92, 246, 255), width=pin_w)
            draw.ellipse([cx + p - pad_r, cy + half + pin_len - pad_r, cx + p + pad_r, cy + half + pin_len + pad_r], fill=(167, 139, 250, 255))
            # Left & right
            draw.line([(cx - half, cy + p), (cx - half - pin_len, cy + p)], fill=(34, 211, 238, 255), width=pin_w)
            draw.ellipse([cx - half - pin_len - pad_r, cy + p - pad_r, cx - half - pin_len + pad_r, cy + p + pad_r], fill=(125, 211, 252, 255))
            draw.line([(cx + half, cy + p), (cx + half + pin_len, cy + p)], fill=(139, 92, 246, 255), width=pin_w)
            draw.ellipse([cx + half + pin_len - pad_r, cy + p - pad_r, cx + half + pin_len + pad_r, cy + p + pad_r], fill=(167, 139, 250, 255))

        # Main processor body
        draw.rounded_rectangle([cx - half, cy - half, cx + half, cy + half], radius=rad, fill=(9, 17, 46, 255), outline=(56, 189, 248, 255), width=stroke)

        # Neural ring + glowing core
        r_ring = int(w * 0.145 * scale)
        r_core = int(w * 0.068 * scale)
        draw.ellipse([cx - r_ring, cy - r_ring, cx + r_ring, cy + r_ring], outline=(139, 92, 246, 220), width=max(3, int(stroke * 0.72)))
        draw.ellipse([cx - r_core, cy - r_core, cx + r_core, cy + r_core], fill=(34, 211, 238, 255))
        r_inner = int(r_core * 0.56)
        draw.ellipse([cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner], fill=(224, 242, 254, 255))

        # Corner AI nodes
        node_r = max(4, int(stroke * 0.65))
        for ang_deg in (45, 135, 225, 315):
            ang = math.radians(ang_deg)
            nx = int(cx + math.cos(ang) * r_ring)
            ny = int(cy + math.sin(ang) * r_ring)
            draw.ellipse([nx - node_r, ny - node_r, nx + node_r, ny + node_r], fill=(224, 242, 254, 255))

        return img.resize((size, size), Image.Resampling.LANCZOS).convert("RGB")

    def draw_splash(width: int, height: int, poster_mode: bool = False) -> Image.Image:
        img = Image.new("RGBA", (width, height), (2, 5, 16, 255))
        draw = ImageDraw.Draw(img)
        cx = width // 2
        cy = int(height * (0.5 if poster_mode else 0.44))
        min_dim = min(width, height)

        # Subtle circuit grid
        step = max(48, min_dim // 12)
        for x in range(0, width, step):
            draw.line([(x, 0), (x, height)], fill=(14, 38, 82, 70), width=1)
        for y in range(0, height, step):
            draw.line([(0, y), (width, y)], fill=(14, 38, 82, 70), width=1)

        # Soft radial halo
        halo = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        hd = ImageDraw.Draw(halo)
        hr = int(min_dim * 0.34)
        hd.ellipse([cx - hr, cy - hr, cx + hr, cy + hr], fill=(14, 165, 233, 88))
        halo = halo.filter(ImageFilter.GaussianBlur(radius=min_dim * 0.11))
        img = Image.alpha_composite(img, halo)
        draw = ImageDraw.Draw(img)

        # Center glowing electric traces
        line_r = int(min_dim * 0.46)
        draw.line([(cx - line_r, cy), (cx + line_r, cy)], fill=(34, 211, 238, 90), width=2)
        draw.line([(cx, cy - line_r), (cx, cy + line_r)], fill=(139, 92, 246, 90), width=2)

        emblem_sz = int(min_dim * (0.28 if poster_mode else 0.30))
        emblem = draw_icon(emblem_sz, maskable=False)
        img.paste(emblem, (cx - emblem_sz // 2, cy - emblem_sz // 2))

        if not poster_mode:
            title_y = cy + emblem_sz // 2 + int(height * 0.035)
            try:
                f_title = ImageFont.truetype("arialbd.ttf", max(32, min_dim // 14))
                f_sub = ImageFont.truetype("arial.ttf", max(18, min_dim // 34))
            except Exception:
                f_title = ImageFont.load_default()
                f_sub = ImageFont.load_default()
            title = "EchoMind AI"
            sub = "Offline Personal AI & Covert Safety"
            tb = draw.textbbox((0, 0), title, font=f_title)
            sb = draw.textbbox((0, 0), sub, font=f_sub)
            draw.text((cx - (tb[2] - tb[0]) // 2, title_y), title, fill=(241, 245, 249, 255), font=f_title)
            draw.text((cx - (sb[2] - sb[0]) // 2, title_y + (tb[3] - tb[1]) + 18), sub, fill=(125, 211, 252, 220), font=f_sub)

        return img.convert("RGB")

    draw_icon(192, maskable=False).save(OUT_DIR / "icon-192.png", "PNG", optimize=True)
    draw_icon(512, maskable=False).save(OUT_DIR / "icon-512.png", "PNG", optimize=True)
    draw_icon(512, maskable=True).save(OUT_DIR / "icon-maskable-512.png", "PNG", optimize=True)
    draw_icon(180, maskable=False).save(OUT_DIR / "apple-touch-icon-180.png", "PNG", optimize=True)
    draw_splash(1080, 1920, poster_mode=False).save(OUT_DIR / "splash-1080x1920.png", "PNG", optimize=True)
    draw_splash(1170, 2532, poster_mode=False).save(OUT_DIR / "splash-1170x2532.png", "PNG", optimize=True)
    draw_splash(1290, 2796, poster_mode=False).save(OUT_DIR / "splash-1290x2796.png", "PNG", optimize=True)
    draw_splash(960, 540, poster_mode=True).save(OUT_DIR / "chat-motherboard-poster.png", "PNG", optimize=True)
    return True


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if _generate_with_pillow():
        print(f"[OK] Generated crisp anti-aliased PWA icons & splash screens with Pillow in {OUT_DIR}")
    else:
        print(f"[INFO] Pillow not found; generating PWA icons & splash screens with pure Python stdlib...")
        _render_icon_stdlib(OUT_DIR / "icon-192.png", 192, maskable=False)
        _render_icon_stdlib(OUT_DIR / "icon-512.png", 512, maskable=False)
        _render_icon_stdlib(OUT_DIR / "icon-maskable-512.png", 512, maskable=True)
        _render_icon_stdlib(OUT_DIR / "apple-touch-icon-180.png", 180, maskable=False)
        _render_splash_stdlib(OUT_DIR / "splash-1080x1920.png", 540, 960, poster_mode=False)
        _render_splash_stdlib(OUT_DIR / "splash-1170x2532.png", 585, 1266, poster_mode=False)
        _render_splash_stdlib(OUT_DIR / "splash-1290x2796.png", 645, 1398, poster_mode=False)
        _render_splash_stdlib(OUT_DIR / "chat-motherboard-poster.png", 640, 360, poster_mode=True)
        print(f"[OK] Generated pure-stdlib PWA icons & splash screens in {OUT_DIR}")

    for name in (
        "icon-192.png",
        "icon-512.png",
        "icon-maskable-512.png",
        "apple-touch-icon-180.png",
        "splash-1080x1920.png",
        "splash-1170x2532.png",
        "splash-1290x2796.png",
        "chat-motherboard-poster.png",
    ):
        p = OUT_DIR / name
        print(f"  - {name}: {p.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
