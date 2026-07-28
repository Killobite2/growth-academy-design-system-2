from flask import Blueprint, abort, redirect, render_template, request, url_for

from app import storage
from design_system.brand import FONT_ROLES, DEFAULT_TOKENS

bp = Blueprint("brand", __name__)

COLOR_FIELDS = ["coral", "coral_bright", "olive", "black", "cream", "white"]


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


@bp.route("/clients/<slug>/brand", methods=["GET", "POST"])
def edit_brand(slug):
    _require_client(slug)

    if request.method == "POST":
        action = request.form.get("action")

        if action == "colors":
            colors = {field: request.form.get(field, DEFAULT_TOKENS.get(field, "#000000")) for field in COLOR_FIELDS}
            storage.save_json(storage.colors_path(slug), colors)

        elif action == "guidelines":
            storage.write_text(storage.guidelines_path(slug), request.form.get("guidelines", ""))

        elif action == "logo_upload":
            file = request.files.get("logo")
            if file and file.filename:
                filename = storage.save_upload(file, storage.logo_dir(slug))
                if not storage.get_primary_logo(slug):
                    storage.set_primary_logo(slug, filename)

        elif action == "logo_set_primary":
            filename = request.form.get("filename")
            if filename in storage.list_logos(slug):
                storage.set_primary_logo(slug, filename)

        elif action == "font":
            role = request.form.get("role")
            if role in FONT_ROLES:
                manifest = storage.load_json(storage.font_manifest_path(slug), {})
                file = request.files.get("font_file")
                if file and file.filename:
                    filename = storage.save_upload(file, storage.fonts_dir(slug))
                    manifest[role] = {"file": filename}
                else:
                    name = request.form.get("font_name", "").strip()
                    fallback_role = request.form.get("fallback_role") or role
                    if name:
                        manifest[role] = {"name": name, "fallback_role": fallback_role}
                storage.save_json(storage.font_manifest_path(slug), manifest)

        return redirect(url_for("brand.edit_brand", slug=slug))

    colors = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
    guidelines = storage.read_text(storage.guidelines_path(slug))
    learnings = storage.read_text(storage.learnings_path(slug))
    logos = storage.list_logos(slug)
    primary_logo = storage.get_primary_logo(slug)
    font_manifest = storage.load_json(storage.font_manifest_path(slug), {})

    return render_template(
        "brand.html",
        slug=slug,
        colors=colors,
        guidelines=guidelines,
        learnings=learnings,
        logos=logos,
        primary_logo=primary_logo,
        font_roles=FONT_ROLES,
        font_manifest=font_manifest,
    )
