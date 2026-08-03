"""
Usage example:
    from design_system import Brand
    from templates.myth_bust_poster import myth_bust_poster
    myth_bust_poster(
        brand=Brand.load("growth-academy"),
        photo_path="clients/growth-academy/assets/photos/chris_solo.jpg",
        setup_lines=["YOUR WEBSITE", "IS A"],
        struck_word="BROCHURE",
        correction_lines=["SALES", "TOOL"],
        attribution="Chris Lapa, NDIS Marketing Consultant",
        out_path="clients/growth-academy/outputs/myth_bust_01.jpg",
        grayscale=True,
    )
"""

from PIL import Image, ImageDraw

from design_system import render
from design_system.render_svg import SvgCanvas
from .registry import template, Param, register_svg

W, H = 1080, 1350


@template(
    key="myth-bust",
    label="Myth-Bust Quote Poster",
    description="Vintage-quote-poster-style myth-busting template: strikethrough correction gimmick.",
    params=[
        Param("photo_path", "photo", "Photo"),
        Param("setup_lines", "lines", "Setup lines", help="e.g. 'YOUR WEBSITE' / 'IS A'"),
        Param("struck_word", "text", "Word to strike through"),
        Param("correction_lines", "lines", "Correction lines", help="e.g. 'SALES' / 'TOOL'"),
        Param("attribution", "text", "Attribution"),
        Param("grayscale", "bool", "Grayscale photo", required=False, default=True),
    ],
)
def myth_bust_poster(brand, photo_path, setup_lines, struck_word, correction_lines,
                      attribution, out_path, grayscale=True):
    """Vintage-quote-poster-inspired myth-busting template."""
    canvas = render.make_paper(W, H, base=brand.CREAM)
    draw = ImageDraw.Draw(canvas)

    photo = Image.open(photo_path).convert("RGB")
    glitched = render.chromatic_aberration(photo, dx=9, dy=5, grayscale=grayscale)
    target_w = 620
    target_h = int(glitched.height * target_w / glitched.width)
    photo_r = glitched.resize((target_w, target_h), Image.LANCZOS)
    px, py = W - target_w - 40, H - target_h - 40
    canvas.paste(photo_r, (px, py))

    margin = 70
    y = 110
    f_setup = brand.font("bold", 46)
    y = render.draw_stacked_lines(draw, (margin, y), [(t, brand.BLACK) for t in setup_lines], f_setup, line_gap=4)

    f_strike = brand.font("anton", 64)
    y_strike = y + 14
    sb_bottom = render.strike_word(draw, (margin, y_strike), struck_word, f_strike,
                                    text_color=(120, 116, 108), strike_color=brand.CORAL)
    y3 = sb_bottom + 18

    f_big = brand.font("anton", 92)
    yb2 = render.draw_stacked_lines(draw, (margin, y3), [(t, brand.CORAL) for t in correction_lines], f_big, line_gap=2)

    attr_y = yb2 + 26
    f_attr = brand.font("medium", 26)
    draw.text((margin, attr_y), f"— {attribution}", font=f_attr, fill=(70, 68, 62))

    draw.rectangle([margin, 70, margin + 70, 76], fill=brand.CORAL)
    canvas.save(out_path, quality=95)
    return out_path


def myth_bust_poster_svg(brand, photo_path, setup_lines, struck_word, correction_lines,
                          attribution, out_path, grayscale=True):
    """Vector sibling of myth_bust_poster -- same params/layout, SVG output."""
    canvas = SvgCanvas(W, H)
    canvas.embed_paper(brand, W, H)

    target_w = 620
    src = Image.open(photo_path).convert("RGB")
    glitched_probe_h = int(src.height * target_w / src.width)
    px, py = W - target_w - 40, H - glitched_probe_h - 40
    canvas.embed_photo(photo_path, px, py, target_w, glitched_probe_h,
                       chromatic=True, grayscale=grayscale)

    margin = 70
    y = 110
    y = canvas.draw_stacked_lines(brand, margin, y, [(t, brand.BLACK) for t in setup_lines],
                                   "bold", 46, line_gap=4)

    y_strike = y + 14
    sb_bottom = canvas.strike_word(brand, margin, y_strike, struck_word, "anton", 64,
                                    text_color=(120, 116, 108), strike_color=brand.CORAL)
    y3 = sb_bottom + 18

    yb2 = canvas.draw_stacked_lines(brand, margin, y3, [(t, brand.CORAL) for t in correction_lines],
                                     "anton", 92, line_gap=2)

    attr_y = yb2 + 26
    canvas.text(brand, margin, attr_y, f"— {attribution}", "medium", 26, (70, 68, 62))

    canvas.rect(margin, 70, 70, 6, fill=brand.CORAL)
    canvas.save(out_path)
    return out_path


register_svg("myth-bust", myth_bust_poster_svg)
