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


DEFAULT_INBOX_ROWS = [
    {"sender": "LinkedIn",                    "subject": "5 new connection requests",          "time": "1d"},
    {"sender": "Support Coordinator Network",  "subject": "Weekly digest: NDIS updates",         "time": "2d"},
    {"sender": "Provider Portal",              "subject": "Your listing needs updating",         "time": "3d"},
    {"sender": "Capacity Alert",               "subject": "Capacity Available — {suburb}",  "time": "Just now", "highlight": True},
    {"sender": "Xero",                         "subject": "Invoice #2291 overdue",               "time": "4d"},
    {"sender": "Facebook Ads",                 "subject": "Your campaign performance report",    "time": "5d"},
    {"sender": "S. Coordinator — J. Wallace", "subject": "Re: referral enquiry",            "time": "6d"},
]


def inbox_hook_post(photo_path, hook_lines, subhead_lines, accent_color, out_path,
                     kicker_text="COLD OUTREACH, FIXED", suburb="Parramatta NSW",
                     unread_count=52, inbox_rows=None, name_text="Chris Lapa",
                     role_text="The Growth Academy — NDIS Growth Coach",
                     bg_color=(17, 16, 15)):
    """Dark 'scroll-stopping' hook post: kicker pill, huge mixed-color Anton hook,
    Poppins subhead, mock inbox-UI graphic with one highlighted email, avatar + logo footer.

    hook_lines: list of run-lists for ds.draw_mixed_lines, e.g.
        [[("WHY ", ds.WHITE), ("80%", accent), (" OF SUPPORT", ds.WHITE)],
         [("COORDINATORS IGNORE", ds.WHITE)]]
    subhead_lines: list of plain strings (single muted-light color).
    accent_color: the scroll-stopping accent used for highlights across the design —
        vary this between renders to A/B test color treatment on identical copy/layout.
    """
    inbox_rows = inbox_rows or DEFAULT_INBOX_ROWS
    canvas = Image.new("RGBA", (W, H), (*bg_color, 255))
    draw = ImageDraw.Draw(canvas)

    margin = 70

    f_kicker = ds.font("bold", 26)
    kb = draw.textbbox((0, 0), kicker_text, font=f_kicker)
    kw, kh = kb[2] - kb[0], kb[3] - kb[1]
    pad_x, pad_y = 22, 12
    draw.rounded_rectangle([margin, 66, margin + kw + pad_x * 2, 66 + kh + pad_y * 2],
                            radius=28, fill=accent_color)
    draw.text((margin + pad_x, 66 + pad_y - 2), kicker_text, font=f_kicker, fill=ds.WHITE)

    f_hook = ds.font("anton", 76)
    y = ds.draw_mixed_lines(draw, (margin, 160), hook_lines, f_hook, line_gap=6)

    f_sub = ds.font("medium", 32)
    y += 14
    for line in subhead_lines:
        draw.text((margin, y), line, font=f_sub, fill=(198, 196, 190))
        y = draw.textbbox((margin, y), line, font=f_sub)[3] + 8

    card_box = (margin, y + 30, W - margin, y + 30 + 540)
    cx0, cy0, cx1, cy1 = card_box
    draw.rounded_rectangle(card_box, radius=24, fill=(30, 29, 28, 255), outline=(58, 56, 53, 255), width=2)

    dot_colors = [(255, 95, 87), (255, 189, 46), (40, 200, 64)]
    for i, c in enumerate(dot_colors):
        dx = cx0 + 34 + i * 26
        draw.ellipse([dx, cy0 + 26, dx + 14, cy0 + 40], fill=c)

    f_header = ds.font("bold", 24)
    draw.text((cx0 + 128, cy0 + 22), "INBOX", font=f_header, fill=ds.WHITE)

    badge_text = f"{unread_count} UNREAD"
    f_badge = ds.font("bold", 22)
    bb = draw.textbbox((0, 0), badge_text, font=f_badge)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    badge_x1 = cx1 - 30
    draw.rounded_rectangle([badge_x1 - bw - 28, cy0 + 20, badge_x1, cy0 + 20 + bh + 18],
                            radius=20, fill=accent_color)
    draw.text((badge_x1 - bw - 14, cy0 + 27), badge_text, font=f_badge, fill=ds.WHITE)

    header_bottom = cy0 + 74
    draw.line([(cx0 + 30, header_bottom), (cx1 - 30, header_bottom)], fill=(58, 56, 53), width=2)

    f_sender = ds.font("bold", 25)
    f_subject = ds.font("regular", 24)
    f_time = ds.font("medium", 20)
    row_h = (cy1 - header_bottom - 20) / len(inbox_rows)
    ry = header_bottom + 10
    for row in inbox_rows:
        highlighted = row.get("highlight", False)
        subject = row["subject"].format(suburb=suburb)
        if highlighted:
            band = Image.new("RGBA", (int(cx1 - cx0 - 12), int(row_h - 6)), (*accent_color, 40))
            canvas.alpha_composite(band, (int(cx0 + 6), int(ry)))
            draw.rectangle([cx0 + 6, ry, cx0 + 12, ry + row_h - 6], fill=accent_color)

        dot_c = accent_color if highlighted else (110, 108, 104)
        draw.ellipse([cx0 + 34, ry + row_h / 2 - 5, cx0 + 44, ry + row_h / 2 + 5], fill=dot_c)

        sender_c = accent_color if highlighted else (235, 234, 230)
        subject_c = ds.WHITE if highlighted else (135, 133, 129)
        draw.text((cx0 + 60, ry + 8), row["sender"], font=f_sender, fill=sender_c)
        draw.text((cx0 + 60, ry + 8 + 30), subject, font=f_subject, fill=subject_c)

        tb = draw.textbbox((0, 0), row["time"], font=f_time)
        tw = tb[2] - tb[0]
        draw.text((cx1 - 30 - tw, ry + 12), row["time"], font=f_time, fill=(120, 118, 114))

        ry += row_h

    avatar_d = 96
    avatar_y = cy1 + 40
    avatar = ds.circle_crop(photo_path, avatar_d, focus=(0.47, 0.42))
    canvas.alpha_composite(avatar, (margin, avatar_y))
    draw.ellipse([margin, avatar_y, margin + avatar_d, avatar_y + avatar_d], outline=accent_color, width=4)

    f_name = ds.font("bold", 30)
    f_role = ds.font("regular", 24)
    draw.text((margin + avatar_d + 24, avatar_y + 10), name_text, font=f_name, fill=ds.WHITE)
    draw.text((margin + avatar_d + 24, avatar_y + 48), role_text, font=f_role, fill=(160, 158, 154))

    logo_w = 190
    logo_img_probe = Image.open(ds.LOGO_PATH)
    logo_h = int(logo_img_probe.height * (logo_w / logo_img_probe.width))
    ds.paste_logo(canvas, W - margin - logo_w, avatar_y + (avatar_d - logo_h) // 2, logo_width=logo_w)

    canvas.convert("RGB").save(out_path, quality=95)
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
