"""
Usage example:
    from design_system import Brand
    from templates.inbox_hook_post import inbox_hook_post
    inbox_hook_post(
        brand=Brand.load("growth-academy"),
        photo_path="clients/growth-academy/assets/photos/chris_solo.jpg",
        hook_lines=[[["WHY ", "white"], ["80%", "accent"], [" OF SUPPORT", "white"]],
                    [["COORDINATORS IGNORE", "white"]]],
        subhead_lines=["The inbox trick that gets replies."],
        accent_color="#FF5A5A",
        out_path="clients/growth-academy/outputs/inbox_hook_01.jpg",
    )

hook_lines is a list of run-lists for a mixed-color multi-line headline. Each
run is [text, color_name] where color_name is "white" or "accent" — kept as a
small named palette (rather than raw RGB) so the JSON stays human-writable in
the web form / CLI. accent_color is meant to be varied between renders to
A/B test color treatment on identical copy/layout.
"""

from PIL import Image, ImageDraw

from design_system import render
from design_system.render_svg import SvgCanvas
from .registry import template, Param, register_svg

W, H = 1080, 1350

DEFAULT_INBOX_ROWS = [
    {"sender": "LinkedIn",                    "subject": "5 new connection requests",          "time": "1d"},
    {"sender": "Support Coordinator Network",  "subject": "Weekly digest: NDIS updates",         "time": "2d"},
    {"sender": "Provider Portal",              "subject": "Your listing needs updating",         "time": "3d"},
    {"sender": "Capacity Alert",               "subject": "Capacity Available — {suburb}",  "time": "Just now", "highlight": True},
    {"sender": "Xero",                         "subject": "Invoice #2291 overdue",               "time": "4d"},
    {"sender": "Facebook Ads",                 "subject": "Your campaign performance report",    "time": "5d"},
    {"sender": "S. Coordinator — J. Wallace", "subject": "Re: referral enquiry",            "time": "6d"},
]


def _hex_to_rgb(hex_str):
    hex_str = hex_str.lstrip("#")
    return tuple(int(hex_str[i:i + 2], 16) for i in (0, 2, 4))


@template(
    key="inbox-hook-post",
    label="Inbox Hook Post",
    description="Dark 'scroll-stopping' hook post with a mock inbox UI and a highlighted email.",
    params=[
        Param("photo_path", "photo", "Avatar photo"),
        Param("hook_lines", "json", "Hook lines",
              help='List of run-lists: [[["WHY ", "white"], ["80%%", "accent"]], [["OTHERS IGNORE", "white"]]]'),
        Param("subhead_lines", "lines", "Subhead lines"),
        Param("accent_color", "color", "Accent color", default="#FF5A5A"),
        Param("kicker_text", "text", "Kicker", required=False, default="COLD OUTREACH, FIXED"),
        Param("suburb", "text", "Suburb", required=False, default="Parramatta NSW"),
        Param("unread_count", "text", "Unread count", required=False, default="52"),
        Param("name_text", "text", "Name", required=False, default="Chris Lapa"),
        Param("role_text", "text", "Role", required=False, default="The Growth Academy — NDIS Growth Coach"),
        Param("inbox_rows", "json", "Inbox rows (optional)", required=False, default=None,
              help="List of {sender, subject, time, highlight?} — defaults to a built-in sample inbox."),
    ],
)
def inbox_hook_post(brand, photo_path, hook_lines, subhead_lines, accent_color, out_path,
                     kicker_text="COLD OUTREACH, FIXED", suburb="Parramatta NSW",
                     unread_count=52, inbox_rows=None, name_text="Chris Lapa",
                     role_text="The Growth Academy — NDIS Growth Coach",
                     bg_color=(17, 16, 15)):
    """Dark 'scroll-stopping' hook post: kicker pill, huge mixed-color Anton hook,
    Poppins subhead, mock inbox-UI graphic with one highlighted email, avatar + logo footer."""
    if isinstance(accent_color, str):
        accent_color = _hex_to_rgb(accent_color)
    named_colors = {"white": brand.WHITE, "accent": accent_color}
    resolved_hook_lines = [[(text, named_colors[color_name]) for text, color_name in run] for run in hook_lines]

    inbox_rows = inbox_rows or DEFAULT_INBOX_ROWS
    canvas = Image.new("RGBA", (W, H), (*bg_color, 255))
    draw = ImageDraw.Draw(canvas)

    margin = 70

    f_kicker = brand.font("bold", 26)
    kb = draw.textbbox((0, 0), kicker_text, font=f_kicker)
    kw, kh = kb[2] - kb[0], kb[3] - kb[1]
    pad_x, pad_y = 22, 12
    draw.rounded_rectangle([margin, 66, margin + kw + pad_x * 2, 66 + kh + pad_y * 2],
                            radius=28, fill=accent_color)
    draw.text((margin + pad_x, 66 + pad_y - 2), kicker_text, font=f_kicker, fill=brand.WHITE)

    f_hook = brand.font("anton", 76)
    y = render.draw_mixed_lines(draw, (margin, 160), resolved_hook_lines, f_hook, line_gap=6)

    f_sub = brand.font("medium", 32)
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

    f_header = brand.font("bold", 24)
    draw.text((cx0 + 128, cy0 + 22), "INBOX", font=f_header, fill=brand.WHITE)

    badge_text = f"{unread_count} UNREAD"
    f_badge = brand.font("bold", 22)
    bb = draw.textbbox((0, 0), badge_text, font=f_badge)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    badge_x1 = cx1 - 30
    draw.rounded_rectangle([badge_x1 - bw - 28, cy0 + 20, badge_x1, cy0 + 20 + bh + 18],
                            radius=20, fill=accent_color)
    draw.text((badge_x1 - bw - 14, cy0 + 27), badge_text, font=f_badge, fill=brand.WHITE)

    header_bottom = cy0 + 74
    draw.line([(cx0 + 30, header_bottom), (cx1 - 30, header_bottom)], fill=(58, 56, 53), width=2)

    f_sender = brand.font("bold", 25)
    f_subject = brand.font("regular", 24)
    f_time = brand.font("medium", 20)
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
        subject_c = brand.WHITE if highlighted else (135, 133, 129)
        draw.text((cx0 + 60, ry + 8), row["sender"], font=f_sender, fill=sender_c)
        draw.text((cx0 + 60, ry + 8 + 30), subject, font=f_subject, fill=subject_c)

        tb = draw.textbbox((0, 0), row["time"], font=f_time)
        tw = tb[2] - tb[0]
        draw.text((cx1 - 30 - tw, ry + 12), row["time"], font=f_time, fill=(120, 118, 114))

        ry += row_h

    avatar_d = 96
    avatar_y = cy1 + 40
    avatar = render.circle_crop(photo_path, avatar_d, focus=(0.47, 0.42))
    canvas.alpha_composite(avatar, (margin, avatar_y))
    draw.ellipse([margin, avatar_y, margin + avatar_d, avatar_y + avatar_d], outline=accent_color, width=4)

    f_name = brand.font("bold", 30)
    f_role = brand.font("regular", 24)
    draw.text((margin + avatar_d + 24, avatar_y + 10), name_text, font=f_name, fill=brand.WHITE)
    draw.text((margin + avatar_d + 24, avatar_y + 48), role_text, font=f_role, fill=(160, 158, 154))

    logo_w, logo_h = brand.logo_dimensions(190)
    brand.paste_logo(canvas, W - margin - logo_w, avatar_y + (avatar_d - logo_h) // 2, logo_width=logo_w)

    canvas.convert("RGB").save(out_path, quality=95)
    return out_path


def inbox_hook_post_svg(brand, photo_path, hook_lines, subhead_lines, accent_color, out_path,
                         kicker_text="COLD OUTREACH, FIXED", suburb="Parramatta NSW",
                         unread_count=52, inbox_rows=None, name_text="Chris Lapa",
                         role_text="The Growth Academy — NDIS Growth Coach",
                         bg_color=(17, 16, 15)):
    """Vector sibling of inbox_hook_post -- same params/layout, SVG output."""
    if isinstance(accent_color, str):
        accent_color = _hex_to_rgb(accent_color)
    named_colors = {"white": brand.WHITE, "accent": accent_color}
    resolved_hook_lines = [[(text, named_colors[color_name]) for text, color_name in run] for run in hook_lines]

    inbox_rows = inbox_rows or DEFAULT_INBOX_ROWS
    canvas = SvgCanvas(W, H)
    canvas.rect(0, 0, W, H, fill=bg_color)

    margin = 70

    f_kicker = brand.font("bold", 26)
    kb = f_kicker.getbbox(kicker_text)
    kw, kh = kb[2] - kb[0], kb[3] - kb[1]
    pad_x, pad_y = 22, 12
    canvas.rounded_rect(margin, 66, kw + pad_x * 2, kh + pad_y * 2, radius=28, fill=accent_color)
    canvas.text(brand, margin + pad_x, 66 + pad_y - 2, kicker_text, "bold", 26, brand.WHITE)

    y = canvas.draw_mixed_lines(brand, margin, 160, resolved_hook_lines, "anton", 76, line_gap=6)

    f_sub = brand.font("medium", 32)
    y += 14
    for line in subhead_lines:
        canvas.text(brand, margin, y, line, "medium", 32, (198, 196, 190))
        y = y + f_sub.getbbox(line)[3] + 8

    card_box = (margin, y + 30, W - margin, y + 30 + 540)
    cx0, cy0, cx1, cy1 = card_box
    canvas.rounded_rect(cx0, cy0, cx1 - cx0, cy1 - cy0, radius=24,
                         fill=(30, 29, 28, 255), outline=(58, 56, 53, 255), outline_width=2)

    dot_colors = [(255, 95, 87), (255, 189, 46), (40, 200, 64)]
    for i, c in enumerate(dot_colors):
        dx = cx0 + 34 + i * 26
        canvas.ellipse(dx, cy0 + 26, dx + 14, cy0 + 40, fill=c)

    canvas.text(brand, cx0 + 128, cy0 + 22, "INBOX", "bold", 24, brand.WHITE)

    badge_text = f"{unread_count} UNREAD"
    f_badge = brand.font("bold", 22)
    bb = f_badge.getbbox(badge_text)
    bw, bh = bb[2] - bb[0], bb[3] - bb[1]
    badge_x1 = cx1 - 30
    canvas.rounded_rect(badge_x1 - bw - 28, cy0 + 20, bw + 28, bh + 18, radius=20, fill=accent_color)
    canvas.text(brand, badge_x1 - bw - 14, cy0 + 27, badge_text, "bold", 22, brand.WHITE)

    header_bottom = cy0 + 74
    canvas.line(cx0 + 30, header_bottom, cx1 - 30, header_bottom, (58, 56, 53), width=2)

    f_sender = brand.font("bold", 25)
    f_subject = brand.font("regular", 24)
    f_time = brand.font("medium", 20)
    row_h = (cy1 - header_bottom - 20) / len(inbox_rows)
    ry = header_bottom + 10
    for row in inbox_rows:
        highlighted = row.get("highlight", False)
        subject = row["subject"].format(suburb=suburb)
        if highlighted:
            canvas.rect(cx0 + 6, ry, cx1 - cx0 - 12, row_h - 6, fill=(*accent_color, 40))
            canvas.rect(cx0 + 6, ry, 6, row_h - 6, fill=accent_color)

        dot_c = accent_color if highlighted else (110, 108, 104)
        canvas.ellipse(cx0 + 34, ry + row_h / 2 - 5, cx0 + 44, ry + row_h / 2 + 5, fill=dot_c)

        sender_c = accent_color if highlighted else (235, 234, 230)
        subject_c = brand.WHITE if highlighted else (135, 133, 129)
        canvas.text(brand, cx0 + 60, ry + 8, row["sender"], "bold", 25, sender_c)
        canvas.text(brand, cx0 + 60, ry + 8 + 30, subject, "regular", 24, subject_c)

        tb = f_time.getbbox(row["time"])
        tw = tb[2] - tb[0]
        canvas.text(brand, cx1 - 30 - tw, ry + 12, row["time"], "medium", 20, (120, 118, 114))

        ry += row_h

    avatar_d = 96
    avatar_y = cy1 + 40
    canvas.embed_photo_circle(photo_path, margin, avatar_y, avatar_d, focus=(0.47, 0.42))
    canvas.ellipse(margin, avatar_y, margin + avatar_d, avatar_y + avatar_d, outline=accent_color, outline_width=4)

    canvas.text(brand, margin + avatar_d + 24, avatar_y + 10, name_text, "bold", 30, brand.WHITE)
    canvas.text(brand, margin + avatar_d + 24, avatar_y + 48, role_text, "regular", 24, (160, 158, 154))

    logo_w, logo_h = brand.logo_dimensions(190)
    canvas.embed_logo(brand, W - margin - logo_w, avatar_y + (avatar_d - logo_h) // 2, logo_width=logo_w)

    canvas.save(out_path)
    return out_path


register_svg("inbox-hook-post", inbox_hook_post_svg)
