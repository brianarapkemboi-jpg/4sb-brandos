"""Pure geometric SVG & high-resolution PNG brand assets for NordHaus Wellness (zero AI generation)."""

from __future__ import annotations

import io
import os
from typing import Any

EMERALD_HEX = "#115e49"
EMERALD_DARK_HEX = "#0c4838"
CREAM_HEX = "#f8f6f2"
CREAM_SOFT_HEX = "#e6e0d4"
INK_HEX = "#161b19"


def build_logo_svg() -> str:
    """Return a clean 1024x1024 pure-vector SVG monogram logo for NordHaus Wellness."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1024" width="1024" height="1024" role="img" aria-label="NordHaus Wellness Logo">
  <rect width="1024" height="1024" fill="{EMERALD_HEX}" />
  <!-- Subtle inner architectural ring (safe inside circular avatar crop) -->
  <circle cx="512" cy="512" r="392" fill="none" stroke="{CREAM_HEX}" stroke-opacity="0.18" stroke-width="4" />
  <!-- Minimalist Nordic roofline peak -->
  <polyline
    points="296,430 512,262 728,430"
    fill="none"
    stroke="{CREAM_HEX}"
    stroke-width="30"
    stroke-linecap="square"
    stroke-linejoin="miter"
  />
  <!-- Clean architectural N monogram -->
  <path
    d="M356 710 V458 L668 710 V458"
    fill="none"
    stroke="{CREAM_HEX}"
    stroke-width="34"
    stroke-linecap="square"
    stroke-linejoin="miter"
  />
  <!-- Subtle grounding baseline -->
  <line x1="336" y1="766" x2="688" y2="766" stroke="{CREAM_HEX}" stroke-opacity="0.55" stroke-width="8" />
</svg>
"""


def build_cover_svg() -> str:
    """Return a clean 1640x624 (2x Facebook Cover) pure-vector SVG banner for NordHaus Wellness."""
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1640 624" width="1640" height="624" role="img" aria-label="NordHaus Wellness Cover">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{EMERALD_HEX}" />
      <stop offset="100%" stop-color="{INK_HEX}" />
    </linearGradient>
  </defs>
  <rect width="1640" height="624" fill="url(#bg)" />
  <!-- Subtle architectural frame lines -->
  <rect x="44" y="44" width="1552" height="536" rx="20" fill="none" stroke="{CREAM_HEX}" stroke-opacity="0.18" stroke-width="2" />
  <!-- Centered emblem (safe across both desktop & mobile Facebook crops) -->
  <g transform="translate(820, 178)">
    <polyline points="-72,18 0,-38 72,18" fill="none" stroke="{CREAM_HEX}" stroke-width="9" stroke-linecap="square" stroke-linejoin="miter" />
    <path d="M-48,96 V22 L48,96 V22" fill="none" stroke="{CREAM_HEX}" stroke-width="10" stroke-linecap="square" stroke-linejoin="miter" />
  </g>
  <text x="820" y="362" text-anchor="middle" fill="{CREAM_HEX}" font-family="Georgia, 'Times New Roman', serif" font-size="68" font-weight="600" letter-spacing="8">NORDHAUS</text>
  <text x="820" y="416" text-anchor="middle" fill="{CREAM_SOFT_HEX}" font-family="'Helvetica Neue', Arial, sans-serif" font-size="22" font-weight="600" letter-spacing="10">WELLNESS  ·  LIVING</text>
  <line x1="650" y1="452" x2="990" y2="452" stroke="{CREAM_HEX}" stroke-opacity="0.35" stroke-width="2" />
  <text x="820" y="498" text-anchor="middle" fill="{CREAM_SOFT_HEX}" font-family="'Helvetica Neue', Arial, sans-serif" font-size="24" letter-spacing="1.2">Everyday Relief, Engineered to Last  ·  60-Day Home Trial</text>
</svg>
"""


def _load_serif_font(size: int) -> Any:
    from PIL import ImageFont

    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _load_sans_font(size: int, bold: bool = False) -> Any:
    from PIL import ImageFont

    candidates = (
        (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        )
        if bold
        else (
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
        )
    )
    for candidate in candidates:
        if os.path.exists(candidate):
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _draw_thick_line(draw: Any, p1: tuple[float, float], p2: tuple[float, float], width: float, fill: tuple[int, int, int]) -> None:
    """Draw a crisp miter-clean polygon stroke segment between two points."""
    import math

    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return
    nx = -dy / length * (width / 2.0)
    ny = dx / length * (width / 2.0)
    pts = [
        (p1[0] + nx, p1[1] + ny),
        (p2[0] + nx, p2[1] + ny),
        (p2[0] - nx, p2[1] - ny),
        (p1[0] - nx, p1[1] - ny),
    ]
    draw.polygon(pts, fill=fill)


def _draw_monogram(draw: Any, cx: float, cy: float, scale: float, color: tuple[int, int, int]) -> None:
    """Draw a razor-sharp single-polygon Nordic roofline + tall architectural N emblem centered at (cx, cy)."""
    def pt(x: float, y: float) -> tuple[float, float]:
        return (cx + x * scale, cy + y * scale)

    # Single-polygon mitered roofline chevron (zero corner notches)
    roof_t = 28.0
    roof_poly = [
        pt(-200, -76),
        pt(0, -236),
        pt(200, -76),
        pt(182, -52),
        pt(0, -198),
        pt(-182, -52),
    ]
    draw.polygon(roof_poly, fill=color)

    # Tall architectural N (refined vertical proportions + razor-clean diagonal join)
    x_l = -124.0
    x_r = 124.0
    stem_half = 14.0
    y_top = -36.0
    y_bot = 204.0

    # Left and right vertical stems
    draw.rectangle([pt(x_l - stem_half, y_top), pt(x_l + stem_half, y_bot)], fill=color)
    draw.rectangle([pt(x_r - stem_half, y_top), pt(x_r + stem_half, y_bot)], fill=color)

    # Crisp architectural serifs (top-left, bottom-left, top-right)
    draw.rectangle([pt(x_l - 34, y_top), pt(x_l + 14, y_top + 12)], fill=color)
    draw.rectangle([pt(x_l - 34, y_bot - 12), pt(x_l + 34, y_bot)], fill=color)
    draw.rectangle([pt(x_r - 34, y_top), pt(x_r + 34, y_top + 12)], fill=color)

    # Clean diagonal parallelogram joining exact top-left stem to exact bottom-right stem
    diag_poly = [
        pt(x_l - stem_half, y_top),
        pt(x_l + stem_half + 10, y_top),
        pt(x_r + stem_half, y_bot),
        pt(x_r - stem_half - 10, y_bot),
    ]
    draw.polygon(diag_poly, fill=color)

    # Subtle grounding accent line
    draw.rectangle([pt(-148, 248), pt(148, 256)], fill=color)


def render_logo_png(size: int = 1024) -> bytes:
    """Render an ultra-crisp 2x supersampled 1024x1024 PNG profile logo (pure geometry, zero AI)."""
    from PIL import Image, ImageDraw

    ss = size * 2
    emerald = (17, 94, 73)
    cream = (248, 246, 242)
    ring_col = (54, 122, 102)

    img = Image.new("RGB", (ss, ss), emerald)
    draw = ImageDraw.Draw(img)

    # Subtle circle ring inside avatar safe area
    pad = int(ss * 0.115)
    draw.ellipse([(pad, pad), (ss - pad, ss - pad)], outline=ring_col, width=max(4, ss // 240))

    _draw_monogram(draw, ss / 2.0, ss / 2.0 + ss * 0.01, scale=ss / 1024.0, color=cream)

    final = img.resize((size, size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    final.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def render_cover_png(width: int = 1640, height: int = 624) -> bytes:
    """Render an ultra-crisp 2x supersampled 1640x624 Facebook Cover Photo PNG (pure geometry, zero AI)."""
    from PIL import Image, ImageDraw

    sw, sh = width * 2, height * 2
    cream = (248, 246, 242)
    cream_soft = (224, 218, 206)
    border_col = (52, 114, 96)

    # Smooth subtle emerald-to-charcoal horizontal gradient
    img = Image.new("RGB", (sw, sh), (17, 94, 73))
    draw = ImageDraw.Draw(img)
    c1 = (17, 94, 73)
    c2 = (20, 31, 27)
    for x in range(0, sw, 4):
        t = x / max(sw - 1, 1)
        col = (
            int(c1[0] + (c2[0] - c1[0]) * t),
            int(c1[1] + (c2[1] - c1[1]) * t),
            int(c1[2] + (c2[2] - c1[2]) * t),
        )
        draw.rectangle([(x, 0), (x + 4, sh)], fill=col)

    # Subtle outer architectural border
    m = 88
    draw.rounded_rectangle([(m, m), (sw - m, sh - m)], radius=36, outline=border_col, width=4)

    # Centered emblem (safe on both mobile & desktop Facebook cover crops)
    _draw_monogram(draw, sw / 2.0, sh * 0.30, scale=0.68, color=cream)

    f_brand = _load_serif_font(124)
    f_sub = _load_sans_font(40, bold=True)
    f_tag = _load_sans_font(44, bold=False)

    draw.text((sw / 2.0, sh * 0.575), "N O R D H A U S", fill=cream, font=f_brand, anchor="mm")
    draw.text((sw / 2.0, sh * 0.675), "W E L L N E S S   ·   L I V I N G", fill=cream_soft, font=f_sub, anchor="mm")
    draw.rectangle([(sw / 2.0 - 340, sh * 0.74), (sw / 2.0 + 340, sh * 0.74 + 4)], fill=border_col)
    draw.text(
        (sw / 2.0, sh * 0.815),
        "Everyday Relief, Engineered to Last  ·  60-Day Home Trial",
        fill=cream_soft,
        font=f_tag,
        anchor="mm",
    )

    final = img.resize((width, height), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    final.save(buf, format="PNG", optimize=True)
    return buf.getvalue()
