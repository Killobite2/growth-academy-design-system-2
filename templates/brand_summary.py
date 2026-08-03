"""
Usage example:
    from design_system import Brand
    from templates.brand_summary import brand_summary
    brand_summary(
        brand=Brand.load("growth-academy"),
        out_path="clients/growth-academy/outputs/brand_summary.jpg",
    )

A brand board: logo, color swatches (with hex), a type specimen per font
role -- from tokens (colors.json + fonts/manifest.json) -- plus whatever the
system has learned about the brand from free text and past samples:
guidelines.md, LEARNINGS.md, and any notes attached to dropped samples.
Takes no params beyond brand/out_path, so it renders for any client
immediately; sections with no content (e.g. a brand with no learnings
recorded yet) are skipped rather than shown empty. The canvas height grows
to fit however much guideline/learning text a client has accumulated.

The SVG sibling is the one meant to be dragged into Figma: swatches and
text stay real vector nodes/editable text instead of a flattened image.
"""

from PIL import Image, ImageDraw

from design_system.brand import FONT_ROLES
from design_system.render_svg import SvgCanvas
from .registry import template, register_svg

W = 1600
MARGIN = 80
SWATCH = 150
SWATCH_GAP = 40
TYPE_ROW_H = 100
SPECIMEN_TEXT = "Aa Bb Cc 0123"
BOTTOM_PAD = 100
TITLE_ROW_H = 40
HEADER_GAP = 26
SECTION_GAP = 50
STYLE_ROW_H = {"h2": 40, "body": 30, "blank": 16}

# y where the fixed colors+typography content ends, regardless of client data.
_RULE_Y = MARGIN + 130
_COLORS_Y = _RULE_Y + 50
_SWATCH_Y = _COLORS_Y + 50
_TYPE_Y = _SWATCH_Y + SWATCH + 90
_TYPE_START_Y = _TYPE_Y + 50
FIXED_END_Y = _TYPE_START_Y + len(FONT_ROLES) * TYPE_ROW_H


def _wrap_paragraph(font, text, max_width):
    words = text.split()
    if not words:
        return [""]
    lines, cur = [], words[0]
    for w in words[1:]:
        trial = f"{cur} {w}"
        if font.getlength(trial) <= max_width:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def _markdown_lines(brand, text, max_width):
    """Minimal markdown -> line-list converter for guidelines.md/LEARNINGS.md-style text:
    a leading H1 is dropped (redundant with the section title we draw above it), '#'/'##'
    become sub-headings, '- '/'* ' become bullets, '_..._' loses its italic markers, and
    everything else wraps as body text. Returns [(text, style)], style in {'h2','body','blank'}."""
    f_h2 = brand.font("bold", 24)
    f_body = brand.font("regular", 22)
    raw_lines = text.splitlines()
    if raw_lines and raw_lines[0].startswith("# "):
        raw_lines = raw_lines[1:]
    out = []
    for raw in raw_lines:
        stripped = raw.strip()
        if not stripped:
            out.append(("", "blank"))
        elif stripped.startswith("## "):
            out.extend((line, "h2") for line in _wrap_paragraph(f_h2, stripped[3:].strip(), max_width))
        elif stripped.startswith("# "):
            out.extend((line, "h2") for line in _wrap_paragraph(f_h2, stripped[2:].strip(), max_width))
        elif stripped.startswith(("- ", "* ")):
            out.extend((line, "body") for line in _wrap_paragraph(f_body, "• " + stripped[2:].strip(), max_width))
        else:
            out.extend((line, "body") for line in _wrap_paragraph(f_body, stripped.strip("_"), max_width))
    return out


def _dynamic_sections(brand, max_width):
    """[(section_title, [(text, style), ...])], skipping guidelines/learnings/samples
    that have nothing recorded yet -- so a fresh client's board just omits them."""
    sections = []
    guidelines = brand.guidelines_text()
    if guidelines:
        sections.append(("GUIDELINES", _markdown_lines(brand, guidelines, max_width)))
    learnings = brand.learnings_text()
    if learnings:
        sections.append(("LEARNINGS", _markdown_lines(brand, learnings, max_width)))
    notes = brand.sample_notes()
    if notes:
        f_body = brand.font("regular", 22)
        lines = []
        for filename, note in notes:
            lines.extend((line, "body") for line in _wrap_paragraph(f_body, f"• {note} ({filename})", max_width))
        sections.append(("FROM SAMPLES", lines))
    return sections


def _layout_dynamic_sections(sections, start_y):
    """Turns section blocks into a flat [(y, text, style)] draw list ('title' style for
    section headers), and returns (draw_list, final_y) so callers can size the canvas."""
    draw_list = []
    y = start_y
    for title, lines in sections:
        y += SECTION_GAP
        draw_list.append((y, title, "title"))
        y += TITLE_ROW_H + HEADER_GAP
        for text, style in lines:
            draw_list.append((y, text, style))
            y += STYLE_ROW_H[style]
    return draw_list, y


@template(
    key="brand-summary",
    label="Brand Summary (Style Guide)",
    description="Brand board: logo, color swatches, type specimens, plus guidelines/learnings/"
                 "sample notes the system has picked up for this client -- Figma-ready as SVG.",
    params=[],
)
def brand_summary(brand, out_path):
    """Renders logo + color swatches + type specimens + guidelines/learnings/sample notes."""
    max_width = W - MARGIN * 2
    sections = _dynamic_sections(brand, max_width)
    draw_list, final_y = _layout_dynamic_sections(sections, FIXED_END_Y)
    height = final_y + BOTTOM_PAD

    img = Image.new("RGB", (W, height), brand.CREAM)
    draw = ImageDraw.Draw(img)

    title = brand.slug.replace("-", " ").replace("_", " ").title()
    draw.text((MARGIN, MARGIN), title, font=brand.font("anton", 56), fill=brand.BLACK)
    draw.text((MARGIN, MARGIN + 66), "Brand Summary", font=brand.font("medium", 26), fill=brand.OLIVE)

    if brand.logo_path:
        logo_w, logo_h = brand.logo_dimensions(160)
        img_rgba = img.convert("RGBA")
        brand.paste_logo(img_rgba, W - MARGIN - logo_w, MARGIN, logo_width=logo_w, with_plate=False)
        img = img_rgba.convert("RGB")
        draw = ImageDraw.Draw(img)

    draw.rectangle([MARGIN, _RULE_Y, W - MARGIN, _RULE_Y + 4], fill=brand.OLIVE)

    f_section = brand.font("bold", 30)
    f_label = brand.font("medium", 22)
    f_hex = brand.font("regular", 20)

    draw.text((MARGIN, _COLORS_Y), "COLORS", font=f_section, fill=brand.BLACK)

    x = MARGIN
    for name, hex_code in brand.color_tokens().items():
        rgb = tuple(int(hex_code.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        draw.rounded_rectangle([x, _SWATCH_Y, x + SWATCH, _SWATCH_Y + SWATCH], radius=16, fill=rgb,
                                outline=brand.BLACK, width=1)
        draw.text((x, _SWATCH_Y + SWATCH + 12), name, font=f_label, fill=brand.BLACK)
        draw.text((x, _SWATCH_Y + SWATCH + 38), hex_code.upper(), font=f_hex, fill=brand.OLIVE)
        x += SWATCH + SWATCH_GAP

    draw.text((MARGIN, _TYPE_Y), "TYPOGRAPHY", font=f_section, fill=brand.BLACK)

    y = _TYPE_START_Y
    for role in FONT_ROLES:
        caption = f"{role.upper()} — {brand.font_display_name(role)}"
        draw.text((MARGIN, y), caption, font=f_label, fill=brand.OLIVE)
        draw.text((MARGIN, y + 30), SPECIMEN_TEXT, font=brand.font(role, 40), fill=brand.BLACK)
        y += TYPE_ROW_H

    for y, text, style in draw_list:
        if not text:
            continue
        if style == "title":
            draw.text((MARGIN, y), text, font=f_section, fill=brand.BLACK)
        elif style == "h2":
            draw.text((MARGIN, y), text, font=brand.font("bold", 24), fill=brand.OLIVE)
        else:
            draw.text((MARGIN, y), text, font=brand.font("regular", 22), fill=brand.BLACK)

    img.save(out_path, quality=95)
    return out_path


def brand_summary_svg(brand, out_path):
    """Vector sibling of brand_summary -- same layout, real editable SVG nodes,
    meant to be dragged straight into a Figma canvas."""
    max_width = W - MARGIN * 2
    sections = _dynamic_sections(brand, max_width)
    draw_list, final_y = _layout_dynamic_sections(sections, FIXED_END_Y)
    height = final_y + BOTTOM_PAD

    canvas = SvgCanvas(W, height)
    canvas.rect(0, 0, W, height, fill=brand.CREAM)

    title = brand.slug.replace("-", " ").replace("_", " ").title()
    canvas.text(brand, MARGIN, MARGIN, title, "anton", 56, brand.BLACK)
    canvas.text(brand, MARGIN, MARGIN + 66, "Brand Summary", "medium", 26, brand.OLIVE)

    if brand.logo_path:
        logo_w, logo_h = brand.logo_dimensions(160)
        canvas.embed_logo(brand, W - MARGIN - logo_w, MARGIN, logo_width=logo_w, with_plate=False)

    canvas.rect(MARGIN, _RULE_Y, W - MARGIN * 2, 4, fill=brand.OLIVE)

    canvas.text(brand, MARGIN, _COLORS_Y, "COLORS", "bold", 30, brand.BLACK)

    x = MARGIN
    for name, hex_code in brand.color_tokens().items():
        rgb = tuple(int(hex_code.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        canvas.rounded_rect(x, _SWATCH_Y, SWATCH, SWATCH, radius=16, fill=rgb,
                             outline=brand.BLACK, outline_width=1)
        canvas.text(brand, x, _SWATCH_Y + SWATCH + 12, name, "medium", 22, brand.BLACK)
        canvas.text(brand, x, _SWATCH_Y + SWATCH + 38, hex_code.upper(), "regular", 20, brand.OLIVE)
        x += SWATCH + SWATCH_GAP

    canvas.text(brand, MARGIN, _TYPE_Y, "TYPOGRAPHY", "bold", 30, brand.BLACK)

    y = _TYPE_START_Y
    for role in FONT_ROLES:
        caption = f"{role.upper()} — {brand.font_display_name(role)}"
        canvas.text(brand, MARGIN, y, caption, "medium", 22, brand.OLIVE)
        canvas.text(brand, MARGIN, y + 30, SPECIMEN_TEXT, role, 40, brand.BLACK)
        y += TYPE_ROW_H

    for y, text, style in draw_list:
        if not text:
            continue
        if style == "title":
            canvas.text(brand, MARGIN, y, text, "bold", 30, brand.BLACK)
        elif style == "h2":
            canvas.text(brand, MARGIN, y, text, "bold", 24, brand.OLIVE)
        else:
            canvas.text(brand, MARGIN, y, text, "regular", 22, brand.BLACK)

    canvas.save(out_path)
    return out_path


register_svg("brand-summary", brand_summary_svg)
