"""
Best-effort brand-asset discovery from a live website: a logo candidate, CSS
colors, font-family names, and (via Claude) a short tone summary. Heuristic
and stdlib-only, mirroring ai_image.py's module-per-concern style — never
guaranteed accurate, always meant to be reviewed/confirmed by the user before
it touches anything real (same "assistive, not authoritative" spirit as the
AI background-image feature).
"""

import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser

from app import smart_fill

TIMEOUT_SECONDS = 15
MAX_FETCH_BYTES = 2 * 1024 * 1024  # 2MB cap per fetch (HTML or CSS)
GENERIC_FONT_FAMILIES = {
    "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui",
    "ui-serif", "ui-sans-serif", "ui-monospace", "ui-rounded", "inherit", "initial", "unset",
}
HEX_COLOR_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")
FONT_FAMILY_RE = re.compile(r"font-family\s*:\s*([^;}\"']+)", re.IGNORECASE)


class WebsiteScanError(Exception):
    """Message is safe to show directly in the form's error slot."""


def _fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as resp:
            return resp.read(MAX_FETCH_BYTES), resp.geturl()
    except urllib.error.HTTPError as e:
        raise WebsiteScanError(f"Website returned an error (status {e.code}).")
    except urllib.error.URLError:
        raise WebsiteScanError("Couldn't reach that website — check the URL and your network connection.")
    except TimeoutError:
        raise WebsiteScanError("Website scan timed out — try again.")


class _BrandHTMLParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.logo_candidates = []  # list of (score, url) — higher score wins
        self.stylesheet_hrefs = []
        self.style_blocks = []
        self.text_parts = []
        self.title = ""
        self.meta_description = ""
        self._in_style = False
        self._in_title = False
        self._in_heading = False

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        if tag == "link":
            rel = (attrs_dict.get("rel") or "").lower()
            href = attrs_dict.get("href")
            if href and "icon" in rel:
                self.logo_candidates.append((1, href))
            if href and rel == "stylesheet":
                self.stylesheet_hrefs.append(href)
        elif tag == "meta":
            prop = (attrs_dict.get("property") or attrs_dict.get("name") or "").lower()
            if prop == "og:image" and attrs_dict.get("content"):
                self.logo_candidates.append((3, attrs_dict["content"]))
            if prop == "description" and attrs_dict.get("content"):
                self.meta_description = attrs_dict["content"]
        elif tag == "img":
            src = attrs_dict.get("src") or ""
            haystack = " ".join([
                src, attrs_dict.get("alt", ""), attrs_dict.get("class", ""), attrs_dict.get("id", ""),
            ]).lower()
            if "logo" in haystack and src:
                self.logo_candidates.append((2, src))
        elif tag == "style":
            self._in_style = True
        elif tag == "title":
            self._in_title = True
        elif tag in ("h1", "h2"):
            self._in_heading = True

    def handle_endtag(self, tag):
        if tag == "style":
            self._in_style = False
        elif tag == "title":
            self._in_title = False
        elif tag in ("h1", "h2"):
            self._in_heading = False

    def handle_data(self, data):
        if self._in_style:
            self.style_blocks.append(data)
        elif self._in_title:
            self.title += data
        elif self._in_heading:
            self.text_parts.append(data.strip())

    def best_logo(self):
        if not self.logo_candidates:
            return None
        return max(self.logo_candidates, key=lambda c: c[0])[1]


def _extract_colors(css_text):
    seen = {}
    for match in HEX_COLOR_RE.finditer(css_text):
        hex_code = match.group(0).upper()
        if len(hex_code) == 4:  # #RGB -> #RRGGBB
            hex_code = "#" + "".join(c * 2 for c in hex_code[1:])
        if hex_code in ("#FFFFFF", "#000000"):
            continue  # too common to be meaningfully "the brand color"
        seen[hex_code] = seen.get(hex_code, 0) + 1
    ranked = sorted(seen.items(), key=lambda kv: -kv[1])
    return [hex_code for hex_code, _ in ranked[:8]]


def _extract_fonts(css_text):
    seen = []
    for match in FONT_FAMILY_RE.finditer(css_text):
        families = [f.strip().strip("'\"") for f in match.group(1).split(",")]
        for name in families:
            if name and name.lower() not in GENERIC_FONT_FAMILIES and name not in seen:
                seen.append(name)
                break  # first non-generic name in the stack is the actual intended font
    return seen[:8]


def scan_website(slug, url):
    if not url or not url.strip():
        raise WebsiteScanError("Enter a website URL first.")
    normalized = url.strip()
    if "://" not in normalized:
        normalized = f"https://{normalized}"
    parsed = urllib.parse.urlparse(normalized)
    if not parsed.netloc:
        raise WebsiteScanError("That doesn't look like a valid URL.")

    html_bytes, final_url = _fetch(normalized)
    html_text = html_bytes.decode("utf-8", errors="replace")

    parser = _BrandHTMLParser()
    parser.feed(html_text)

    css_text = "\n".join(parser.style_blocks)
    if parser.stylesheet_hrefs:
        sheet_url = urllib.parse.urljoin(final_url, parser.stylesheet_hrefs[0])
        try:
            css_bytes, _ = _fetch(sheet_url)
            css_text += "\n" + css_bytes.decode("utf-8", errors="replace")
        except WebsiteScanError:
            pass  # best-effort — a failed stylesheet fetch shouldn't fail the whole scan

    logo_path = parser.best_logo()
    logo_url = urllib.parse.urljoin(final_url, logo_path) if logo_path else None
    if logo_url and not logo_url.lower().startswith(("http://", "https://")):
        logo_url = None  # skip data:/javascript:/etc. candidates — not fetchable/displayable as a real logo

    raw_colors = _extract_colors(css_text)
    raw_fonts = _extract_fonts(css_text)
    page_text = " ".join([parser.title, parser.meta_description] + parser.text_parts).strip()

    colors = [{"hex": h, "suggested_role": None} for h in raw_colors]
    fonts = [{"name": f, "suggested_role": None} for f in raw_fonts]
    style_notes = ""

    try:
        summary = smart_fill.summarize_website_findings(
            slug, candidate_colors=raw_colors, candidate_fonts=raw_fonts, page_text=page_text,
        )
        if summary["colors"]:
            colors = summary["colors"]
        if summary["fonts"]:
            fonts = summary["fonts"]
        style_notes = summary["style_notes"]
    except smart_fill.SmartFillError:
        pass  # mechanical scrape result still stands on its own without AI role-mapping

    return {
        "source_url": final_url,
        "logo_url": logo_url,
        "logo_desc": "favicon/og:image found" if logo_url else "",
        "colors": colors,
        "fonts": fonts,
        "style_notes": style_notes,
    }


def fetch_logo_bytes(logo_url):
    """Downloads a logo candidate found during scan_website(). Rejects SVG/ICO —
    Pillow (the rendering pipeline everywhere else in this app) can't open
    those directly, so they'd silently produce a broken logo file."""
    if not logo_url:
        raise WebsiteScanError("No logo candidate to fetch.")
    lower = logo_url.lower().split("?")[0]
    if lower.endswith((".svg", ".ico")):
        raise WebsiteScanError("That logo is an SVG/ICO file — download it manually and upload it below instead.")

    data, _ = _fetch(logo_url)
    if not data:
        raise WebsiteScanError("Logo image was empty.")

    ext = "png"
    for candidate in ("png", "jpg", "jpeg", "webp"):
        if lower.endswith("." + candidate):
            ext = "jpg" if candidate == "jpeg" else candidate
            break
    return data, ext
