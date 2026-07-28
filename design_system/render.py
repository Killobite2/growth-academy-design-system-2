"""
Client-agnostic rendering primitives shared by every template in templates/:
  - paper-texture background generator
  - photo scrim/gradient overlay
  - chromatic-aberration "glitch" photo effect
  - safe text drawing with bbox-based layout helpers

None of these touch brand identity (colors/fonts/logo) — see brand.py for that.
"""

from PIL import Image, ImageDraw, ImageFilter, ImageOps
import numpy as np


def make_paper(w, h, base, noise_strength=6):
    """Subtle grain paper-texture background, used by the myth-bust poster template."""
    base_img = Image.new("RGB", (w, h), base)
    noise = (np.random.randn(h, w) * noise_strength).astype(np.int16)
    arr = np.array(base_img).astype(np.int16) + noise[:, :, None]
    arr = arr.clip(0, 255).astype(np.uint8)
    return Image.fromarray(arr, "RGB").filter(ImageFilter.GaussianBlur(0.4))


def apply_bottom_scrim(img_rgba, start_frac=0.36, max_alpha=210, power=1.2):
    """Dark gradient from `start_frac` down to the bottom, for text legibility over photos."""
    w, h = img_rgba.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    start_y = int(h * start_frac)
    for y in range(start_y, h):
        t = (y - start_y) / max(1, (h - start_y))
        alpha = int(max_alpha * (t ** power))
        draw.line([(0, y), (w, y)], fill=(10, 9, 8, alpha))
    return Image.alpha_composite(img_rgba, overlay)


def chromatic_aberration(img, dx=9, dy=5, grayscale=True):
    """Red-channel-shift glitch effect used by the myth-bust quote poster template.
    Set grayscale=False to keep the photo in color while still applying the fringe."""
    base = ImageOps.grayscale(img) if grayscale else img
    if grayscale:
        arr = np.array(base).astype(np.int16)
        r = _shift(arr, dx, dy)
        g = arr
        b = arr
    else:
        arr = np.array(base).astype(np.int16)
        r = _shift(arr[:, :, 0], dx, dy)
        g = arr[:, :, 1]
        b = arr[:, :, 2]
    rgb = np.stack([r, g, b], axis=-1).clip(0, 255).astype(np.uint8)
    return Image.fromarray(rgb, "RGB")


def _shift(a, dx, dy):
    shifted = np.zeros_like(a)
    h, w = a.shape
    x0s, x0e = max(0, dx), min(w, w + dx)
    x1s, x1e = max(0, -dx), min(w, w - dx)
    y0s, y0e = max(0, dy), min(h, h + dy)
    y1s, y1e = max(0, -dy), min(h, h - dy)
    shifted[y0s:y0e, x0s:x0e] = a[y1s:y1e, x1s:x1e]
    return shifted


def draw_stacked_lines(draw, xy, lines, font_obj, line_gap=6):
    """lines: list of (text, color). Draws top-to-bottom, returns final y."""
    x, y = xy
    for text, color in lines:
        draw.text((x, y), text, font=font_obj, fill=color)
        bbox = draw.textbbox((x, y), text, font=font_obj)
        y = bbox[3] + line_gap
    return y


def draw_mixed_line(draw, xy, runs, font_obj, line_gap=6):
    """runs: list of (text, color) drawn left-to-right on ONE line. Returns bottom y."""
    x, y = xy
    bottom = y
    for text, color in runs:
        draw.text((x, y), text, font=font_obj, fill=color)
        bbox = draw.textbbox((x, y), text, font=font_obj)
        x = bbox[2]
        bottom = max(bottom, bbox[3])
    return bottom + line_gap


def draw_mixed_lines(draw, xy, lines, font_obj, line_gap=6):
    """lines: list of run-lists (see draw_mixed_line). Draws top-to-bottom, returns final y."""
    x, y = xy
    for runs in lines:
        y = draw_mixed_line(draw, (x, y), runs, font_obj, line_gap=line_gap)
    return y


def circle_crop(photo_path, diameter, focus=(0.5, 0.35)):
    """Crop `photo_path` to a centered circle of `diameter`, focused near (focus_x, focus_y)."""
    src = Image.open(photo_path).convert("RGB")
    sw, sh = src.size
    side = min(sw, sh)
    cx, cy = focus[0] * sw, focus[1] * sh
    left = max(0, min(int(cx - side / 2), sw - side))
    top = max(0, min(int(cy - side / 2), sh - side))
    square = src.crop((left, top, left + side, top + side)).resize((diameter, diameter), Image.LANCZOS)
    mask = Image.new("L", (diameter, diameter), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, diameter, diameter], fill=255)
    out = Image.new("RGBA", (diameter, diameter), (0, 0, 0, 0))
    out.paste(square, (0, 0), mask)
    return out


def strike_word(draw, xy, text, font_obj, text_color, strike_color, strike_width=8, pad=6):
    """Draws a word with a horizontal strike-through line (the 'myth correction' gimmick)."""
    x, y = xy
    draw.text((x, y), text, font=font_obj, fill=text_color)
    bbox = draw.textbbox((x, y), text, font=font_obj)
    mid = (bbox[1] + bbox[3]) // 2 + 6
    draw.line([(bbox[0] - pad, mid), (bbox[2] + pad, mid)], fill=strike_color, width=strike_width)
    return bbox[3]
