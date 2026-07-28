"""
The Growth Academy — Design System core library.

Reusable primitives shared by every template in templates.py:
  - brand colors / fonts loaded from tokens/
  - paper-texture background generator
  - photo scrim/gradient overlay
  - chromatic-aberration "glitch" photo effect
  - logo compositing with a legibility plate
  - safe text drawing with bbox-based layout helpers

Run `pip install -r requirements.txt` before use (Pillow + numpy).
"""

import json
import os
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageOps
import numpy as np

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTS_DIR = os.path.join(REPO_ROOT, "assets", "fonts")
LOGO_PATH = os.path.join(REPO_ROOT, "assets", "logo", "growth-academy-logo.png")
TOKENS_PATH = os.path.join(REPO_ROOT, "tokens", "colors.json")

with open(TOKENS_PATH) as f:
    _tokens = json.load(f)

CORAL = tuple(int(_tokens["coral"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
CORAL_BRIGHT = tuple(int(_tokens["coral_bright"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
OLIVE = tuple(int(_tokens["olive"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
BLACK = tuple(int(_tokens["black"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
CREAM = tuple(int(_tokens["cream"].lstrip("#")[i:i+2], 16) for i in (0, 2, 4))
WHITE = (255, 255, 255)


def font(name, size):
    """name: 'anton' | 'bold' | 'medium' | 'italic' | 'regular'"""
    files = {
        "anton": "Anton-Regular.ttf",
        "bold": "Poppins-Bold.ttf",
        "medium": "Poppins-Medium.ttf",
        "italic": "Poppins-Italic.ttf",
        "regular": "Poppins-Regular.ttf",
    }
    return ImageFont.truetype(os.path.join(FONTS_DIR, files[name]), size)


def make_paper(w, h, base=CREAM, noise_strength=6):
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


def paste_logo(canvas_rgba, x, y, logo_width=230, with_plate=True, plate_pad=16, plate_color=None):
    """Composite the real brand logo (never recreate it with type). Returns the used (w, h)."""
    logo = Image.open(LOGO_PATH).convert("RGBA")
    scale = logo_width / logo.width
    logo_h = int(logo.height * scale)
    logo_small = logo.resize((logo_width, logo_h), Image.LANCZOS)

    if with_plate:
        plate_color = plate_color or (*CREAM, 235)
        w, h = canvas_rgba.size
        plate = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        pdraw = ImageDraw.Draw(plate)
        pdraw.rounded_rectangle(
            [x - plate_pad, y - plate_pad, x + logo_width + plate_pad, y + logo_h + plate_pad],
            radius=16, fill=plate_color,
        )
        canvas_rgba.alpha_composite(plate)

    canvas_rgba.alpha_composite(logo_small, (x, y))
    return logo_width, logo_h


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
