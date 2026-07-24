"""
The Growth Academy — Templates.

Each function renders one on-brand design and saves it to `out_path`.
All templates are 1080x1350 (IG portrait 4:5) unless noted.

Usage example:
    from templates import myth_bust_poster
    myth_bust_poster(
        photo_path="assets/photos/chris_solo.jpg",
        setup_lines=["YOUR WEBSITE", "IS A"],
        struck_word="BROCHURE",
        correction_lines=["SALES", "TOOL"],
        attribution="Chris Lapa, NDIS Marketing Consultant",
        out_path="examples/output/myth_bust_01.jpg",
        grayscale=True,
    )
"""

from PIL import Image, ImageDraw
import design_system as ds

W, H = 1080, 1350


def myth_bust_poster(photo_path, setup_lines, struck_word, correction_lines,
                      attribution, out_path, grayscale=True):
    """Vintage-quote-poster-inspired myth-busting template (see /examples for reference)."""
    canvas = ds.make_paper(W, H)
    draw = ImageDraw.Draw(canvas)

    photo = Image.open(photo_path).convert("RGB")
    glitched = ds.chromatic_aberration(photo, dx=9, dy=5, grayscale=grayscale)
    target_w = 620
    target_h = int(glitched.height * target_w / glitched.width)
    photo_r = glitched.resize((target_w, target_h), Image.LANCZOS)
    px, py = W - target_w - 40, H - target_h - 40
    canvas.paste(photo_r, (px, py))

    margin = 70
    y = 110
    f_setup = ds.font("bold", 46)
    y = ds.draw_stacked_lines(draw, (margin, y), [(t, ds.BLACK) for t in setup_lines], f_setup, line_gap=4)

    f_strike = ds.font("anton", 64)
    y_strike = y + 14
    sb_bottom = ds.strike_word(draw, (margin, y_strike), struck_word, f_strike,
                                text_color=(120, 116, 108), strike_color=ds.CORAL)
    y3 = sb_bottom + 18

    f_big = ds.font("anton", 92)
    yb2 = ds.draw_stacked_lines(draw, (margin, y3), [(t, ds.CORAL) for t in correction_lines], f_big, line_gap=2)

    attr_y = yb2 + 26
    f_attr = ds.font("medium", 26)
    draw.text((margin, attr_y), f"\u2014 {attribution}", font=f_attr, fill=(70, 68, 62))

    draw.rectangle([margin, 70, margin + 70, 76], fill=ds.CORAL)
    canvas.save(out_path, quality=95)
    return out_path


def podcast_thumbnail(photo_path, tag_text, headline_lines, subtext, out_path,
                       crop_box=None, focus=(0.60, 0.55)):
    """Talking-head thumbnail: tag pill + Anton headline + subtext + logo, dark scrim on photo.
    headline_lines: list of (text, color) — color should be ds.WHITE or ds.CORAL_BRIGHT."""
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
    img = ds.apply_bottom_scrim(img, start_frac=0.34, max_alpha=220, power=1.2)
    draw = ImageDraw.Draw(img)

    f_tag = ds.font("bold", 28)
    pad_x, pad_y = 22, 12
    tb = draw.textbbox((0, 0), tag_text, font=f_tag)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    tag_x, tag_y = 60, 70
    draw.rounded_rectangle([tag_x, tag_y, tag_x + tw + pad_x * 2, tag_y + th + pad_y * 2 + 10],
                            radius=30, fill=ds.CORAL_BRIGHT)
    draw.text((tag_x + pad_x, tag_y + pad_y - 2), tag_text, font=f_tag, fill=ds.WHITE)

    f_headline = ds.font("anton", 84)
    y = ds.draw_stacked_lines(draw, (60, 660), headline_lines, f_headline, line_gap=2)

    line_y = y + 20
    draw.rectangle([60, line_y, 60 + 90, line_y + 8], fill=ds.OLIVE)

    f_sub = ds.font("medium", 28)
    draw.text((60, line_y + 24), subtext, font=f_sub, fill=ds.CREAM)

    logo_w, logo_h = 230, None
    plate_x, plate_y = 60, H - 55  # placeholder, corrected below
    from PIL import ImageOps as _io
    logo_img = Image.open(ds.LOGO_PATH)
    scale = logo_w / logo_img.width
    logo_h = int(logo_img.height * scale)
    plate_y = H - logo_h - 55
    ds.paste_logo(img, plate_x, plate_y, logo_width=logo_w)

    img.convert("RGB").save(out_path, quality=95)
    return out_path


def quote_card(photo_path, handle, quote_lines, out_path, cta_text=None, card_box=None):
    """The 'tweet-style' quote card over an event photo: avatar + handle + quote + optional CTA."""
    photo = Image.open(photo_path).convert("RGBA")
    photo = photo.resize((W, H), Image.LANCZOS) if photo.size != (W, H) else photo
    draw = ImageDraw.Draw(photo)

    if card_box is None:
        card_box = (60, 580, W - 60, 1040)
    cx0, cy0, cx1, cy1 = card_box
    draw.rounded_rectangle(card_box, radius=28, fill=(*ds.CREAM, 245))

    avatar_d = 64
    ax, ay = cx0 + 40, cy0 + 40
    draw.ellipse([ax, ay, ax + avatar_d, ay + avatar_d], fill=(210, 208, 200))

    f_handle = ds.font("bold", 28)
    draw.text((ax + avatar_d + 20, ay + 16), handle, font=f_handle, fill=ds.BLACK)

    f_quote_bold = ds.font("bold", 32)
    f_quote_reg = ds.font("medium", 30)
    qy = ay + avatar_d + 40
    for text, bold in quote_lines:
        f = f_quote_bold if bold else f_quote_reg
        draw.text((cx0 + 40, qy), text, font=f, fill=ds.BLACK)
        qy = draw.textbbox((cx0 + 40, qy), text, font=f)[3] + 10

    if cta_text:
        f_cta = ds.font("italic", 28)
        draw.text((cx0 + 40, qy + 20), cta_text, font=f_cta, fill=ds.BLACK)

    photo.convert("RGB").save(out_path, quality=95)
    return out_path
