"""
Vector-output counterparts to render.py's raster primitives, so templates can
render to SVG (draggable straight into Figma) instead of/alongside flat JPEG.

Photos and paper-texture grain stay raster under the hood (base64-embedded
<image> elements) -- vector-tracing a photo or reinventing film grain as vector
noise isn't worth it. Text, shapes, and gradients are real vector nodes, so
they stay editable after import. Text position/line-wrapping is measured with
the SAME Pillow font object render.py uses (via Brand.font()), purely for
.getbbox() metrics, so vector layout matches the raster version's positions.
"""

import base64
import io
from xml.sax.saxutils import escape

from PIL import Image

from . import render


def _b64(data, mime):
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def _image_bytes(img, fmt="PNG"):
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return buf.getvalue()


def _rgb_to_hex(rgb):
    r, g, b = rgb[0], rgb[1], rgb[2]
    return f"#{r:02x}{g:02x}{b:02x}"


def _rgba_fill(color):
    """color: (r,g,b) or (r,g,b,a) -> (hex, opacity)."""
    if len(color) == 4:
        return _rgb_to_hex(color), round(color[3] / 255, 3)
    return _rgb_to_hex(color), 1


class SvgCanvas:
    """Minimal SVG document builder -- an ordered list of element strings plus
    a de-duplicated <defs> block (font-faces, gradients, clip paths)."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self._defs = []
        self._defs_ids = set()
        self._body = []
        self._font_faces = {}  # family_name -> css string, de-duped

    # -- defs -------------------------------------------------------------

    def add_def(self, def_id, xml):
        if def_id in self._defs_ids:
            return
        self._defs_ids.add(def_id)
        self._defs.append(xml)

    def ensure_font_face(self, brand, role):
        """Registers an @font-face for (brand.slug, role) once per canvas. Returns
        the CSS font-family name to use in a text element's font-family attribute."""
        family, css_rule = brand.font_face_css(role)
        if family not in self._font_faces:
            self._font_faces[family] = css_rule
        return family

    # -- raw append ---------------------------------------------------------

    def append(self, xml):
        self._body.append(xml)

    # -- shapes ------------------------------------------------------------

    def rect(self, x, y, w, h, fill=None, rx=None, outline=None, outline_width=1):
        attrs = f'x="{x}" y="{y}" width="{w}" height="{h}"'
        if rx is not None:
            attrs += f' rx="{rx}"'
        attrs += self._fill_attrs(fill)
        if outline is not None:
            ohex, oop = _rgba_fill(outline)
            attrs += f' stroke="{ohex}" stroke-opacity="{oop}" stroke-width="{outline_width}"'
        self._body.append(f"<rect {attrs}/>")

    def rounded_rect(self, x, y, w, h, radius, fill=None, outline=None, outline_width=1):
        self.rect(x, y, w, h, fill=fill, rx=radius, outline=outline, outline_width=outline_width)

    def ellipse(self, x0, y0, x1, y1, fill=None, outline=None, outline_width=1):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        rx, ry = abs(x1 - x0) / 2, abs(y1 - y0) / 2
        attrs = f'cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}"'
        attrs += self._fill_attrs(fill)
        if outline is not None:
            ohex, oop = _rgba_fill(outline)
            attrs += f' stroke="{ohex}" stroke-opacity="{oop}" stroke-width="{outline_width}"'
        self._body.append(f"<ellipse {attrs}/>")

    def line(self, x0, y0, x1, y1, fill, width=1):
        hexcol, op = _rgba_fill(fill)
        self._body.append(
            f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" '
            f'stroke="{hexcol}" stroke-opacity="{op}" stroke-width="{width}"/>'
        )

    def _fill_attrs(self, fill):
        if fill is None:
            return ' fill="none"'
        if isinstance(fill, str) and fill.startswith("url("):
            return f' fill="{fill}"'
        hexcol, op = _rgba_fill(fill)
        return f' fill="{hexcol}" fill-opacity="{op}"'

    # -- gradients (true vector -- an improvement over the raster scrim) ---

    def linear_gradient_scrim(self, start_frac=0.36, max_alpha=210, power=1.2, steps=12,
                               color=(10, 9, 8)):
        """Approximates render.apply_bottom_scrim's eased alpha ramp with a
        multi-stop <linearGradient> (SVG gradients are linear-only between
        stops, so extra stops approximate the `power` easing curve)."""
        grad_id = f"scrim-{len(self._defs_ids)}"
        hexcol, _ = _rgba_fill(color)
        stops = [f'<stop offset="{start_frac * 100:.1f}%" stop-color="{hexcol}" stop-opacity="0"/>']
        for i in range(1, steps + 1):
            t = i / steps
            frac = start_frac + (1 - start_frac) * t
            alpha = min(1.0, (max_alpha / 255) * (t ** power))
            stops.append(f'<stop offset="{frac * 100:.1f}%" stop-color="{hexcol}" stop-opacity="{alpha:.3f}"/>')
        self.add_def(grad_id, f'<linearGradient id="{grad_id}" x1="0" y1="0" x2="0" y2="1">' + "".join(stops) + "</linearGradient>")
        return f"url(#{grad_id})"

    # -- raster embeds (photos, logo, paper grain) --------------------------

    def embed_image(self, img_or_bytes, x, y, w, h, mime="image/png", clip="rect", clip_radius=0):
        """img_or_bytes: a PIL Image or raw encoded bytes. clip: 'rect'|'circle'|'rounded'."""
        if isinstance(img_or_bytes, Image.Image):
            data = _image_bytes(img_or_bytes, fmt="PNG" if mime == "image/png" else "JPEG")
        else:
            data = img_or_bytes
        href = _b64(data, mime)
        clip_attr = ""
        if clip == "circle":
            clip_id = f"clip-{len(self._defs_ids)}"
            self.add_def(clip_id, f'<clipPath id="{clip_id}"><ellipse cx="{x + w / 2}" cy="{y + h / 2}" rx="{w / 2}" ry="{h / 2}"/></clipPath>')
            clip_attr = f' clip-path="url(#{clip_id})"'
        elif clip == "rounded" and clip_radius:
            clip_id = f"clip-{len(self._defs_ids)}"
            self.add_def(clip_id, f'<clipPath id="{clip_id}"><rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{clip_radius}"/></clipPath>')
            clip_attr = f' clip-path="url(#{clip_id})"'
        self._body.append(f'<image x="{x}" y="{y}" width="{w}" height="{h}" href="{href}"{clip_attr} preserveAspectRatio="xMidYMid slice"/>')

    def embed_paper(self, brand, w=None, h=None):
        """Vector 'paper' background: reuses render.make_paper's raster grain,
        embedded as a full-canvas <image> -- not worth reinventing as vector noise."""
        w, h = w or self.w, h or self.h
        paper = render.make_paper(w, h, base=brand.CREAM)
        self.embed_image(paper, 0, 0, w, h, mime="image/png")

    def embed_logo(self, brand, x, y, logo_width=230, with_plate=True, plate_pad=16, plate_color=None):
        """Composites the client's real logo file (raster -- no vector logo source
        exists) with an optional rounded backing plate, mirroring Brand.paste_logo."""
        if not brand.logo_path:
            from design_system.brand import BrandAssetMissingError
            raise BrandAssetMissingError(f"No logo uploaded for client '{brand.slug}'")
        logo = Image.open(brand.logo_path).convert("RGBA")
        scale = logo_width / logo.width
        logo_h = int(logo.height * scale)
        if with_plate:
            plate_color = plate_color or (*brand.CREAM, 235)
            self.rounded_rect(x - plate_pad, y - plate_pad, logo_width + plate_pad * 2, logo_h + plate_pad * 2,
                               radius=16, fill=plate_color)
        logo_small = logo.resize((logo_width, logo_h), Image.LANCZOS)
        self.embed_image(logo_small, x, y, logo_width, logo_h, mime="image/png")
        return logo_width, logo_h

    # -- text ----------------------------------------------------------------

    def text(self, brand, x, y, s, role, size, fill, weight=None, anchor="start"):
        """Draws real, editable <text> -- position/baseline uses the same Pillow
        font metrics render.py's draw.text() would use, so it lines up with the
        raster version. font-family references an @font-face registered via
        ensure_font_face (called here automatically)."""
        family = self.ensure_font_face(brand, role)
        hexcol, op = _rgba_fill(fill)
        weight_attr = f' font-weight="{weight}"' if weight else ""
        self._body.append(
            f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}"{weight_attr} '
            f'fill="{hexcol}" fill-opacity="{op}" text-anchor="{anchor}" '
            f'dominant-baseline="hanging">{escape(str(s))}</text>'
        )

    def draw_stacked_lines(self, brand, x, y, lines, role, size, line_gap=6):
        """lines: list of (text, color). Mirrors render.draw_stacked_lines. Returns final y."""
        font_obj = brand.font(role, size)
        for s, color in lines:
            self.text(brand, x, y, s, role, size, color)
            bbox = font_obj.getbbox(s)
            y = y + bbox[3] + line_gap
        return y

    def draw_mixed_line(self, brand, x, y, runs, role, size, line_gap=6):
        """runs: list of (text, color) drawn left-to-right on one line. Returns bottom y."""
        font_obj = brand.font(role, size)
        cur_x = x
        bottom = y
        for s, color in runs:
            self.text(brand, cur_x, y, s, role, size, color)
            bbox = font_obj.getbbox(s)
            cur_x += bbox[2]
            bottom = max(bottom, y + bbox[3])
        return bottom + line_gap

    def draw_mixed_lines(self, brand, x, y, lines, role, size, line_gap=6):
        for runs in lines:
            y = self.draw_mixed_line(brand, x, y, runs, role, size, line_gap=line_gap)
        return y

    def strike_word(self, brand, x, y, s, role, size, text_color, strike_color, strike_width=8, pad=6):
        """Mirrors render.strike_word's strikethrough gimmick, in vector."""
        font_obj = brand.font(role, size)
        self.text(brand, x, y, s, role, size, text_color)
        bbox = font_obj.getbbox(s)
        mid = y + (bbox[1] + bbox[3]) // 2 + 6
        self.line(x - pad, mid, x + bbox[2] + pad, mid, strike_color, width=strike_width)
        return y + bbox[3]

    # -- photo effects (raster ops, then embedded) ---------------------------

    def embed_photo(self, photo_path, x, y, w, h, chromatic=False, grayscale=True, dx=9, dy=5):
        """Opens photo_path, optionally applies render.chromatic_aberration, resizes
        to (w, h), and embeds it. Reuses render.py's actual pixel-effect code."""
        img = Image.open(photo_path).convert("RGB")
        if chromatic:
            img = render.chromatic_aberration(img, dx=dx, dy=dy, grayscale=grayscale)
        img = img.resize((int(w), int(h)), Image.LANCZOS)
        self.embed_image(img, x, y, w, h, mime="image/jpeg")

    def embed_photo_cropped(self, photo_path, x, y, w, h, focus=(0.5, 0.5), crop_box=None):
        """Center-crop-to-aspect (mirrors podcast_thumbnail's crop logic) then embed."""
        src = Image.open(photo_path).convert("RGB")
        sw, sh = src.size
        if crop_box:
            crop = src.crop(crop_box)
        else:
            target_aspect = w / h
            crop_h = sh
            crop_w = int(crop_h * target_aspect)
            if crop_w > sw:
                crop_w = sw
                crop_h = int(crop_w / target_aspect)
            cx, cy = focus[0] * sw, focus[1] * sh
            left = max(0, min(int(cx - crop_w / 2), sw - crop_w))
            top = max(0, min(int(cy - crop_h / 2), sh - crop_h))
            crop = src.crop((left, top, left + crop_w, top + crop_h))
        img = crop.resize((int(w), int(h)), Image.LANCZOS)
        self.embed_image(img, x, y, w, h, mime="image/jpeg")

    def embed_photo_circle(self, photo_path, x, y, diameter, focus=(0.5, 0.35)):
        """Mirrors render.circle_crop -- crop to a centered square then clip to a circle."""
        src = Image.open(photo_path).convert("RGB")
        sw, sh = src.size
        side = min(sw, sh)
        cx, cy = focus[0] * sw, focus[1] * sh
        left = max(0, min(int(cx - side / 2), sw - side))
        top = max(0, min(int(cy - side / 2), sh - side))
        square = src.crop((left, top, left + side, top + side)).resize((diameter, diameter), Image.LANCZOS)
        self.embed_image(square, x, y, diameter, diameter, mime="image/jpeg", clip="circle")

    def apply_bottom_scrim(self, x, y, w, h, start_frac=0.36, max_alpha=210, power=1.2):
        """Vector gradient scrim over a region (typically the last-embedded photo)."""
        fill = self.linear_gradient_scrim(start_frac=start_frac, max_alpha=max_alpha, power=power)
        self.rect(x, y, w, h, fill=fill)

    # -- output --------------------------------------------------------------

    def to_string(self):
        defs = "".join(self._font_faces.values())
        style_block = f"<style>{defs}</style>" if defs else ""
        defs_block = f"<defs>{style_block}{''.join(self._defs)}</defs>"
        body = "".join(self._body)
        return (
            f'<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{self.w}" height="{self.h}" viewBox="0 0 {self.w} {self.h}">'
            f"{defs_block}{body}</svg>"
        )

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_string())