"""
Brand — per-client design-system loader.

Loads a client's colors/fonts/logo from clients/<slug>/ and exposes them the
same way the old single-brand design_system.py did (uppercase color
attributes, a font(role, size) method, a paste_logo() method) so templates
only need a mechanical `ds.X` -> `brand.X` rename.

Fonts: a client can upload a real font file for a role, or just record a
font name + fallback role (e.g. they typed "Montserrat" but haven't uploaded
a file). Pillow can only rasterize an actual font file, not a name string,
so in the no-file case font() renders through the bundled default_fonts/
set for that role — the typed name is kept as metadata only, shown in the
brand setup UI, until a real file is uploaded.
"""

import base64
import json
import os
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIENTS_DIR = os.path.join(REPO_ROOT, "clients")
DEFAULT_FONTS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "default_fonts")

FONT_ROLES = ("anton", "bold", "medium", "italic", "regular")
DEFAULT_FONT_FILES = {
    "anton": "Anton-Regular.ttf",
    "bold": "Poppins-Bold.ttf",
    "medium": "Poppins-Medium.ttf",
    "italic": "Poppins-Italic.ttf",
    "regular": "Poppins-Regular.ttf",
}

DEFAULT_TOKENS = {
    "coral": "#D8442D",
    "coral_bright": "#FF5A5A",
    "olive": "#52532B",
    "black": "#1C1916",
    "cream": "#F7F5EF",
    "white": "#FFFFFF",
}


class BrandAssetMissingError(Exception):
    """Raised when a template needs a brand asset (e.g. a logo) that hasn't been uploaded yet."""


def _hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip("#")
    return tuple(int(hex_str[i:i + 2], 16) for i in (0, 2, 4))


class Brand:
    """A loaded client design system: colors, fonts, logo, resolved from clients/<slug>/."""

    def __init__(self, slug):
        self.slug = slug
        self.dir = os.path.join(CLIENTS_DIR, slug)
        if not os.path.isdir(self.dir):
            raise BrandAssetMissingError(f"No client directory found for '{slug}'")

        self.assets_dir = os.path.join(self.dir, "assets")
        self.fonts_dir = os.path.join(self.assets_dir, "fonts")
        self.logo_dir = os.path.join(self.assets_dir, "logo")

        tokens = self._load_tokens()
        self._raw_tokens = tokens
        self.CORAL = _hex_to_rgb(tokens.get("coral", DEFAULT_TOKENS["coral"]))
        self.CORAL_BRIGHT = _hex_to_rgb(tokens.get("coral_bright", DEFAULT_TOKENS["coral_bright"]))
        self.OLIVE = _hex_to_rgb(tokens.get("olive", DEFAULT_TOKENS["olive"]))
        self.BLACK = _hex_to_rgb(tokens.get("black", DEFAULT_TOKENS["black"]))
        self.CREAM = _hex_to_rgb(tokens.get("cream", DEFAULT_TOKENS["cream"]))
        self.WHITE = _hex_to_rgb(tokens.get("white", DEFAULT_TOKENS["white"]))

        self.logo_path = self._find_logo()
        self._font_manifest = self._load_font_manifest()
        self._font_cache = {}

    # -- loading --------------------------------------------------------

    @classmethod
    def load(cls, slug):
        return cls(slug)

    @staticmethod
    def list_slugs():
        if not os.path.isdir(CLIENTS_DIR):
            return []
        return sorted(
            name for name in os.listdir(CLIENTS_DIR)
            if os.path.isdir(os.path.join(CLIENTS_DIR, name))
            and os.path.isfile(os.path.join(CLIENTS_DIR, name, "tokens", "colors.json"))
        )

    def _load_tokens(self):
        path = os.path.join(self.dir, "tokens", "colors.json")
        if not os.path.isfile(path):
            return dict(DEFAULT_TOKENS)
        with open(path) as f:
            return json.load(f)

    def _find_logo(self):
        if not os.path.isdir(self.logo_dir):
            return None

        primary_marker = os.path.join(self.logo_dir, "primary.txt")
        if os.path.isfile(primary_marker):
            with open(primary_marker) as f:
                primary_name = f.read().strip()
            candidate = os.path.join(self.logo_dir, primary_name)
            if primary_name and os.path.isfile(candidate):
                return candidate

        # No primary chosen yet (or it's stale) — fall back to the first logo file found.
        # A client with multiple uploaded logo versions should set a primary explicitly.
        for name in sorted(os.listdir(self.logo_dir)):
            if name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                return os.path.join(self.logo_dir, name)
        return None

    def _load_font_manifest(self):
        path = os.path.join(self.fonts_dir, "manifest.json")
        if not os.path.isfile(path):
            return {}
        with open(path) as f:
            return json.load(f)

    # -- fonts ------------------------------------------------------------

    def _resolve_font_path(self, role):
        entry = self._font_manifest.get(role)
        font_path = None
        if entry and entry.get("file"):
            candidate = os.path.join(self.fonts_dir, entry["file"])
            if os.path.isfile(candidate):
                font_path = candidate

        if font_path is None:
            fallback_role = (entry or {}).get("fallback_role", role)
            font_path = os.path.join(DEFAULT_FONTS_DIR, DEFAULT_FONT_FILES.get(fallback_role, DEFAULT_FONT_FILES[role]))
        return font_path

    def font(self, role, size):
        """role: 'anton' | 'bold' | 'medium' | 'italic' | 'regular'"""
        cache_key = (role, size)
        if cache_key in self._font_cache:
            return self._font_cache[cache_key]

        font_path = self._resolve_font_path(role)
        font_obj = ImageFont.truetype(font_path, size)
        self._font_cache[cache_key] = font_obj
        return font_obj

    def color_tokens(self):
        """Named hex color tokens (skips raw rgb-tuple entries like scrim_dark/plate_light) --
        used by the brand-summary template to render a swatch per named color."""
        return {k: v for k, v in self._raw_tokens.items() if isinstance(v, str)}

    def guidelines_text(self):
        """Raw contents of guidelines.md (free-text logo/type/color/photography rules), or ''."""
        return self._read_client_text("guidelines.md")

    def learnings_text(self):
        """Raw contents of LEARNINGS.md (accumulated notes from samples/ideas), or ''."""
        return self._read_client_text("LEARNINGS.md")

    def sample_notes(self):
        """[(filename, note), ...] for every uploaded sample that has a note, oldest first."""
        path = os.path.join(self.assets_dir, "samples", "manifest.json")
        if not os.path.isfile(path):
            return []
        with open(path, encoding="utf-8") as f:
            manifest = json.load(f)
        return [(entry["file"], entry["note"]) for entry in manifest if entry.get("note")]

    def _read_client_text(self, filename):
        path = os.path.join(self.dir, filename)
        if not os.path.isfile(path):
            return ""
        with open(path, encoding="utf-8") as f:
            return f.read().strip()

    def font_display_name(self, role):
        """Human-readable font name for a role: the typed name (no-file case),
        else the uploaded file's name, else the bundled default's name."""
        entry = self._font_manifest.get(role)
        if entry and entry.get("name"):
            return entry["name"]
        filename = (entry or {}).get("file") or DEFAULT_FONT_FILES[role]
        return os.path.splitext(filename)[0]

    def font_face_css(self, role):
        """Returns (family_name, css_font_face_string) for embedding this role's
        actual font file into an SVG export via a base64 data-URI @font-face --
        keeps SVG text as real editable <text> nodes instead of outlined paths."""
        font_path = self._resolve_font_path(role)
        family = f"{self.slug}-{role}"
        with open(font_path, "rb") as f:
            data = f.read()
        b64 = base64.b64encode(data).decode("ascii")
        css = f"@font-face{{font-family:'{family}';src:url(data:font/ttf;base64,{b64}) format('truetype');}}"
        return family, css

    # -- logo ---------------------------------------------------------------

    def paste_logo(self, canvas_rgba, x, y, logo_width=230, with_plate=True, plate_pad=16, plate_color=None):
        """Composite the real brand logo (never recreate it with type). Returns the used (w, h)."""
        if not self.logo_path:
            raise BrandAssetMissingError(f"No logo uploaded for client '{self.slug}'")

        logo = Image.open(self.logo_path).convert("RGBA")
        scale = logo_width / logo.width
        logo_h = int(logo.height * scale)
        logo_small = logo.resize((logo_width, logo_h), Image.LANCZOS)

        if with_plate:
            plate_color = plate_color or (*self.CREAM, 235)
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

    def logo_dimensions(self, logo_width):
        """Probe the logo's aspect ratio without compositing it, for layout math."""
        if not self.logo_path:
            raise BrandAssetMissingError(f"No logo uploaded for client '{self.slug}'")
        logo = Image.open(self.logo_path)
        return logo_width, int(logo.height * (logo_width / logo.width))
