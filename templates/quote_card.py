"""
Usage example:
    from design_system import Brand
    from templates.quote_card import quote_card
    quote_card(
        brand=Brand.load("growth-academy"),
        photo_path="clients/growth-academy/assets/photos/chris_solo.jpg",
        handle="@chrislapagrowth",
        quote_lines=["This changed how I think", "about outreach.", "Simple, honestly."],
        cta_text="Link in bio",
        out_path="clients/growth-academy/outputs/quote_01.jpg",
    )
"""

from PIL import Image, ImageDraw

from design_system.render_svg import SvgCanvas
from .registry import template, Param, register_svg

W, H = 1080, 1350


@template(
    key="quote-card",
    label="Quote Card",
    description="Tweet-style card over an event/BTS photo: avatar + handle + quote + optional CTA.",
    params=[
        Param("photo_path", "photo", "Photo"),
        Param("handle", "text", "Handle", required=False, default="@handle"),
        Param("quote_lines", "lines", "Quote lines", help="Every line but the last is bold."),
        Param("cta_text", "text", "CTA text", required=False, default=None),
    ],
)
def quote_card(brand, photo_path, handle, quote_lines, out_path, cta_text=None, card_box=None):
    """The 'tweet-style' quote card over an event photo: avatar + handle + quote + optional CTA.
    quote_lines: list of strings — every line but the last renders bold."""
    photo = Image.open(photo_path).convert("RGBA")
    photo = photo.resize((W, H), Image.LANCZOS) if photo.size != (W, H) else photo
    draw = ImageDraw.Draw(photo)

    if card_box is None:
        card_box = (60, 580, W - 60, 1040)
    cx0, cy0, cx1, cy1 = card_box
    draw.rounded_rectangle(card_box, radius=28, fill=(*brand.CREAM, 245))

    avatar_d = 64
    ax, ay = cx0 + 40, cy0 + 40
    draw.ellipse([ax, ay, ax + avatar_d, ay + avatar_d], fill=(210, 208, 200))

    f_handle = brand.font("bold", 28)
    draw.text((ax + avatar_d + 20, ay + 16), handle, font=f_handle, fill=brand.BLACK)

    f_quote_bold = brand.font("bold", 32)
    f_quote_reg = brand.font("medium", 30)
    qy = ay + avatar_d + 40
    for i, text in enumerate(quote_lines):
        bold = i < len(quote_lines) - 1
        f = f_quote_bold if bold else f_quote_reg
        draw.text((cx0 + 40, qy), text, font=f, fill=brand.BLACK)
        qy = draw.textbbox((cx0 + 40, qy), text, font=f)[3] + 10

    if cta_text:
        f_cta = brand.font("italic", 28)
        draw.text((cx0 + 40, qy + 20), cta_text, font=f_cta, fill=brand.BLACK)

    photo.convert("RGB").save(out_path, quality=95)
    return out_path


def quote_card_svg(brand, photo_path, handle, quote_lines, out_path, cta_text=None, card_box=None):
    """Vector sibling of quote_card -- same params/layout, SVG output."""
    canvas = SvgCanvas(W, H)
    canvas.embed_photo_cropped(photo_path, 0, 0, W, H)

    if card_box is None:
        card_box = (60, 580, W - 60, 1040)
    cx0, cy0, cx1, cy1 = card_box
    canvas.rounded_rect(cx0, cy0, cx1 - cx0, cy1 - cy0, radius=28, fill=(*brand.CREAM, 245))

    avatar_d = 64
    ax, ay = cx0 + 40, cy0 + 40
    canvas.ellipse(ax, ay, ax + avatar_d, ay + avatar_d, fill=(210, 208, 200))

    canvas.text(brand, ax + avatar_d + 20, ay + 16, handle, "bold", 28, brand.BLACK)

    f_quote_bold = brand.font("bold", 32)
    f_quote_reg = brand.font("medium", 30)
    qy = ay + avatar_d + 40
    for i, s in enumerate(quote_lines):
        bold = i < len(quote_lines) - 1
        role, size, f = ("bold", 32, f_quote_bold) if bold else ("medium", 30, f_quote_reg)
        canvas.text(brand, cx0 + 40, qy, s, role, size, brand.BLACK)
        qy = qy + f.getbbox(s)[3] + 10

    if cta_text:
        canvas.text(brand, cx0 + 40, qy + 20, cta_text, "italic", 28, brand.BLACK)

    canvas.save(out_path)
    return out_path


register_svg("quote-card", quote_card_svg)
