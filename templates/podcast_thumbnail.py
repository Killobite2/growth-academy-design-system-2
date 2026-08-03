"""
Usage example:
    from design_system import Brand
    from templates.podcast_thumbnail import podcast_thumbnail
    podcast_thumbnail(
        brand=Brand.load("growth-academy"),
        photo_path="clients/growth-academy/assets/photos/chris_solo.jpg",
        tag_text="AI FOR NDIS BUSINESS",
        headline_lines=["HOW AI FINDS", "YOUR NEXT", "CONTENT IDEA"],
        subtext="in less than 5 minutes a day",
        out_path="clients/growth-academy/outputs/thumbnail_01.jpg",
    )
"""

from PIL import Image, ImageDraw

from design_system import render
from design_system.render_svg import SvgCanvas
from .registry import template, Param, register_svg

W, H = 1080, 1350


@template(
    key="thumbnail",
    label="Podcast-Style Thumbnail",
    description="Talking-head video thumbnail: tag pill + bold headline + logo, dark scrim on photo.",
    params=[
        Param("photo_path", "photo", "Photo"),
        Param("tag_text", "text", "Tag"),
        Param("headline_lines", "lines", "Headline lines", help="Last line is highlighted in the accent color."),
        Param("subtext", "text", "Subtext"),
    ],
)
def podcast_thumbnail(brand, photo_path, tag_text, headline_lines, subtext, out_path,
                       crop_box=None, focus=(0.60, 0.55)):
    """Talking-head thumbnail: tag pill + Anton headline + subtext + logo, dark scrim on photo.
    headline_lines: list of strings — the last line is highlighted in the brand's bright accent."""
    src = Image.open(photo_path).convert("RGB")
    sw, sh = src.size

    if crop_box:
        crop = src.crop(crop_box)
    else:
        target_aspect = W / H
        crop_h = sh
        crop_w = int(crop_h * target_aspect)
        if crop_w > sw:
            crop_w = sw
            crop_h = int(crop_w / target_aspect)
        cx, cy = focus[0] * sw, focus[1] * sh
        left = max(0, min(int(cx - crop_w / 2), sw - crop_w))
        top = max(0, min(int(cy - crop_h / 2), sh - crop_h))
        crop = src.crop((left, top, left + crop_w, top + crop_h))

    img = crop.resize((W, H), Image.LANCZOS).convert("RGBA")
    img = render.apply_bottom_scrim(img, start_frac=0.34, max_alpha=220, power=1.2)
    draw = ImageDraw.Draw(img)

    f_tag = brand.font("bold", 28)
    pad_x, pad_y = 22, 12
    tb = draw.textbbox((0, 0), tag_text, font=f_tag)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    tag_x, tag_y = 60, 70
    draw.rounded_rectangle([tag_x, tag_y, tag_x + tw + pad_x * 2, tag_y + th + pad_y * 2 + 10],
                            radius=30, fill=brand.CORAL_BRIGHT)
    draw.text((tag_x + pad_x, tag_y + pad_y - 2), tag_text, font=f_tag, fill=brand.WHITE)

    f_headline = brand.font("anton", 84)
    colored_lines = [(t, brand.CORAL_BRIGHT if i == len(headline_lines) - 1 else brand.WHITE)
                      for i, t in enumerate(headline_lines)]
    y = render.draw_stacked_lines(draw, (60, 660), colored_lines, f_headline, line_gap=2)

    line_y = y + 20
    draw.rectangle([60, line_y, 60 + 90, line_y + 8], fill=brand.OLIVE)

    f_sub = brand.font("medium", 28)
    draw.text((60, line_y + 24), subtext, font=f_sub, fill=brand.CREAM)

    logo_w, logo_h = brand.logo_dimensions(230)
    plate_x, plate_y = 60, H - logo_h - 55
    brand.paste_logo(img, plate_x, plate_y, logo_width=logo_w)

    img.convert("RGB").save(out_path, quality=95)
    return out_path


def podcast_thumbnail_svg(brand, photo_path, tag_text, headline_lines, subtext, out_path,
                           crop_box=None, focus=(0.60, 0.55)):
    """Vector sibling of podcast_thumbnail -- same params/layout, SVG output."""
    canvas = SvgCanvas(W, H)
    canvas.embed_photo_cropped(photo_path, 0, 0, W, H, focus=focus, crop_box=crop_box)
    canvas.apply_bottom_scrim(0, 0, W, H, start_frac=0.34, max_alpha=220, power=1.2)

    f_tag = brand.font("bold", 28)
    tb = f_tag.getbbox(tag_text)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = 22, 12
    tag_x, tag_y = 60, 70
    canvas.rounded_rect(tag_x, tag_y, tw + pad_x * 2, th + pad_y * 2 + 10, radius=30, fill=brand.CORAL_BRIGHT)
    canvas.text(brand, tag_x + pad_x, tag_y + pad_y - 2, tag_text, "bold", 28, brand.WHITE)

    colored_lines = [(t, brand.CORAL_BRIGHT if i == len(headline_lines) - 1 else brand.WHITE)
                      for i, t in enumerate(headline_lines)]
    y = canvas.draw_stacked_lines(brand, 60, 660, colored_lines, "anton", 84, line_gap=2)

    line_y = y + 20
    canvas.rect(60, line_y, 90, 8, fill=brand.OLIVE)

    canvas.text(brand, 60, line_y + 24, subtext, "medium", 28, brand.CREAM)

    logo_w, logo_h = brand.logo_dimensions(230)
    plate_x, plate_y = 60, H - logo_h - 55
    canvas.embed_logo(brand, plate_x, plate_y, logo_width=logo_w)

    canvas.save(out_path)
    return out_path


register_svg("thumbnail", podcast_thumbnail_svg)
