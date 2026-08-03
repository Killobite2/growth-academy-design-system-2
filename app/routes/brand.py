import io
import os
import re
import time
import zipfile

from flask import Blueprint, Response, abort, redirect, render_template, request, url_for
from PIL import Image

import templates as t
from app import ai_image, onboarding, smart_fill, storage, website_scan
from design_system import Brand
from design_system.brand import BrandAssetMissingError, FONT_ROLES, DEFAULT_TOKENS

SAMPLE_THUMB_MAX = (800, 800)
SAMPLES_PER_KIND_IN_BUNDLE = 4
RECENT_OUTPUTS_IN_BUNDLE = 2

bp = Blueprint("brand", __name__)

COLOR_FIELDS = ["coral", "coral_bright", "olive", "black", "cream", "white"]
HEX_COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _slugify_color_name(raw):
    return re.sub(r"[^a-z0-9]+", "_", raw.strip().lower()).strip("_")


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


def _build_brand_export_markdown(slug):
    """Bundles everything this app knows about the brand into one Markdown
    file — meant to be pasted/dropped into an external AI design tool (Bloom,
    a Claude.ai chat, etc.) that doesn't share this app's storage."""
    colors = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
    font_manifest = storage.load_json(storage.font_manifest_path(slug), {})
    primary_logo = storage.get_primary_logo(slug)
    history = storage.list_project_history(slug)[:10]

    lines = [f"# {slug} — Brand summary", f"_Exported from Design System Generator on {time.strftime('%Y-%m-%d %H:%M:%S')}_", ""]

    lines += ["## Guidelines", storage.read_text(storage.guidelines_path(slug)).strip() or "_(none recorded)_", ""]

    lines += ["## Colors"]
    for field in COLOR_FIELDS:
        lines.append(f"- {field}: {colors.get(field, DEFAULT_TOKENS.get(field, '#000000'))}")
    for field, hex_value in colors.items():
        if field not in COLOR_FIELDS:
            lines.append(f"- {field}: {hex_value}")
    lines.append("")

    lines += ["## Fonts"]
    for role in FONT_ROLES:
        entry = font_manifest.get(role)
        if entry and entry.get("file"):
            lines.append(f"- {role}: {entry['file']} (uploaded font file)")
        elif entry and entry.get("name"):
            lines.append(f"- {role}: \"{entry['name']}\"")
        else:
            lines.append(f"- {role}: (default)")
    lines.append("")

    lines += ["## Logo", (f"Primary logo file: {primary_logo}" if primary_logo else "_(no logo uploaded yet)_"), ""]

    lines += ["## Learnings", storage.read_text(storage.learnings_path(slug)).strip() or "_(none recorded)_", ""]

    lines += ["## Recent projects (style examples)"]
    if history:
        for entry in history:
            summary = ", ".join(f"{k}: {v}" for k, v in entry.get("copy_values", {}).items())
            lines.append(f"- [{entry['template_key']}] {summary} ({entry['timestamp']})")
    else:
        lines.append("_(none yet)_")
    lines.append("")

    return "\n".join(lines)


def _build_brand_bundle_zip(slug):
    """Zips the same brand summary as _build_brand_export_markdown together
    with the actual files it references (tokens, uploaded fonts, logo, a few
    representative sample thumbnails, recent outputs). Unlike the plain
    Markdown export, this is meant to be unzipped and individual files
    attached to an external AI chat -- most tools (Claude.ai included) don't
    accept .zip uploads directly, so the bundle exists for that manual step,
    not for the zip itself to be dropped in as one attachment."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        markdown = _build_brand_export_markdown(slug) + (
            "\n## Bundle contents\n"
            "This zip also includes the real files behind the summary above: "
            "`tokens/colors.json`, any uploaded font files under `assets/fonts/`, "
            "the primary logo under `assets/logo/`, a handful of representative "
            "sample images under `assets/samples/`, and the most recent generated "
            "output(s) under `outputs/`. Unzip and attach whichever files are "
            "relevant to an AI chat -- most tools don't accept `.zip` uploads directly.\n"
        )
        zf.writestr("brand-summary.md", markdown)

        colors_path = storage.colors_path(slug)
        if os.path.isfile(colors_path):
            zf.write(colors_path, "tokens/colors.json")

        font_manifest = storage.load_json(storage.font_manifest_path(slug), {})
        for entry in font_manifest.values():
            if entry.get("file"):
                path = os.path.join(storage.fonts_dir(slug), entry["file"])
                if os.path.isfile(path):
                    zf.write(path, f"assets/fonts/{entry['file']}")

        primary_logo = storage.get_primary_logo(slug)
        if primary_logo:
            path = os.path.join(storage.logo_dir(slug), primary_logo)
            if os.path.isfile(path):
                zf.write(path, f"assets/logo/{primary_logo}")

        pending = set(storage.load_sample_learning_drafts(slug).keys())
        for kind in ("past_creative", "inspiration"):
            resolved = [s for s in storage.list_samples(slug, kind=kind) if s["file"] not in pending]
            for entry in resolved[-SAMPLES_PER_KIND_IN_BUNDLE:]:
                path = os.path.join(storage.samples_dir(slug), entry["file"])
                if not os.path.isfile(path):
                    continue
                try:
                    img = Image.open(path)
                    img.thumbnail(SAMPLE_THUMB_MAX)
                    thumb_buf = io.BytesIO()
                    img.convert("RGB").save(thumb_buf, format="JPEG", quality=85)
                    zf.writestr(f"assets/samples/{entry['file']}", thumb_buf.getvalue())
                except OSError:
                    zf.write(path, f"assets/samples/{entry['file']}")

        for entry in storage.list_project_history(slug)[:RECENT_OUTPUTS_IN_BUNDLE]:
            path = os.path.join(storage.client_dir(slug), entry["output_path"])
            if os.path.isfile(path):
                zf.write(path, f"outputs/{os.path.basename(entry['output_path'])}")

    buf.seek(0)
    return buf


def _auto_generate_concept(slug, concept):
    """Runs one PDF-derived concept through the full pipeline with no human step
    in between: template pick + copy, an AI-generated photo, the actual render,
    and a project-history entry — mirrors run_template's `generate` branch in
    app/routes/generate.py, but batched and hands-off per this feature's design."""
    result = {"concept": concept, "template_key": None, "output_url": None, "error": None}
    try:
        template_key, values = smart_fill.suggest_template_and_copy(slug, concept)
        spec = t.get(template_key)
        result["template_key"] = template_key

        photo_param = next((p for p in spec.params if p.kind == "photo"), None)
        kwargs = {}
        for p in spec.params:
            if p is photo_param:
                continue
            kwargs[p.name] = values.get(p.name, p.default)

        if photo_param is not None:
            image_bytes = ai_image.generate_image(concept)
            rel_photo = storage.save_ai_image(slug, image_bytes, concept)
            kwargs[photo_param.name] = os.path.join(storage.photos_dir(slug), rel_photo)

        brand = Brand.load(slug)
        out_path = storage.next_output_path(slug, template_key)
        spec.func(brand=brand, out_path=out_path, **kwargs)
        rel = os.path.relpath(out_path, storage.client_dir(slug)).replace(os.sep, "/")
        result["output_url"] = f"/clients/{slug}/files/{rel}"

        copy_values = {p.name: kwargs[p.name] for p in smart_fill.fillable_params(spec)}
        storage.add_project_history_entry(slug, template_key, copy_values, rel)
    except (smart_fill.SmartFillError, ai_image.AIImageError, BrandAssetMissingError) as e:
        result["error"] = str(e)
    except Exception as e:
        result["error"] = f"Couldn't generate: {e}"
    return result


@bp.route("/clients/<slug>/brand", methods=["GET", "POST"])
def edit_brand(slug):
    _require_client(slug)

    if request.method == "POST":
        action = request.form.get("action")

        if action == "colors":
            existing = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
            colors = {field: request.form.get(field, DEFAULT_TOKENS.get(field, "#000000")) for field in COLOR_FIELDS}
            for field, current in existing.items():
                if field not in COLOR_FIELDS:
                    colors[field] = request.form.get(field, current)
            storage.save_json(storage.colors_path(slug), colors)

        elif action == "add_color":
            name = _slugify_color_name(request.form.get("name", ""))
            hex_value = request.form.get("hex", "").strip()
            if name and name not in COLOR_FIELDS and HEX_COLOR_RE.match(hex_value):
                colors = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
                colors[name] = hex_value.upper()
                storage.save_json(storage.colors_path(slug), colors)

        elif action == "remove_color":
            name = request.form.get("name", "")
            if name and name not in COLOR_FIELDS:
                colors = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
                colors.pop(name, None)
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

        elif action == "delete_project_history":
            entry_id = request.form.get("entry_id")
            if entry_id:
                storage.delete_project_history_entry(slug, entry_id)

        elif action == "logo_use_website_candidate":
            cache = onboarding.load_cache(slug)
            logo_url = (cache.get("website_extracted") or {}).get("logo_url")
            try:
                data, ext = website_scan.fetch_logo_bytes(logo_url)
                filename = storage.save_logo_bytes(slug, data, ext)
                if not storage.get_primary_logo(slug):
                    storage.set_primary_logo(slug, filename)
            except website_scan.WebsiteScanError:
                pass  # manual upload is always the fallback; silently no-op here

        elif action == "logo_tag":
            filename = request.form.get("filename")
            if filename in storage.list_logos(slug):
                tags = [tag.strip() for tag in request.form.get("tags", "").split(",") if tag.strip()]
                storage.set_logo_tags(slug, filename, tags)

        elif action == "onboarding_save_learnings":
            cache = onboarding.load_cache(slug)
            diff_lines = onboarding.compute_learnings_diff(slug, cache)
            if diff_lines:
                storage.append_learnings_entry(slug, diff_lines, request.form.get("note", ""))
            onboarding.clear_cache(slug)

        return redirect(url_for("brand.edit_brand", slug=slug))

    return render_template("brand.html", **_brand_page_context(slug))


def _brand_page_context(slug, pdf_error=None, guidelines_draft=None, concept_results=None, website_error=None):
    saved_colors = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
    colors = {field: saved_colors.get(field, DEFAULT_TOKENS.get(field, "#000000")) for field in COLOR_FIELDS}
    custom_colors = {k: v for k, v in saved_colors.items() if k not in COLOR_FIELDS}
    colors.update(custom_colors)
    cache = onboarding.load_cache(slug)
    color_suggestions, font_suggestions, color_conflicts, font_conflicts = onboarding.build_suggestions(cache)
    return dict(
        slug=slug,
        colors=colors,
        custom_color_names=list(custom_colors.keys()),
        guidelines=storage.read_text(storage.guidelines_path(slug)),
        learnings=storage.read_text(storage.learnings_path(slug)),
        logos=storage.list_logos(slug),
        primary_logo=storage.get_primary_logo(slug),
        logo_tags=storage.load_logo_tags(slug),
        font_roles=FONT_ROLES,
        font_manifest=storage.load_json(storage.font_manifest_path(slug), {}),
        project_history=storage.list_project_history(slug),
        pdf_error=pdf_error,
        guidelines_draft=guidelines_draft,
        concept_results=concept_results or [],
        website_error=website_error,
        guidelines_extracted=cache.get("guidelines_extracted"),
        website_extracted=cache.get("website_extracted"),
        color_suggestions=color_suggestions,
        font_suggestions=font_suggestions,
        color_conflicts=color_conflicts,
        font_conflicts=font_conflicts,
        onboarding_diff=onboarding.compute_learnings_diff(slug, cache),
    )


@bp.route("/clients/<slug>/brand/guidelines-extract", methods=["POST"])
def extract_guidelines(slug):
    _require_client(slug)
    file = request.files.get("guidelines_file")
    pasted_text = request.form.get("guidelines_text", "")
    error = None
    draft = None
    concept_results = []

    try:
        result = smart_fill.extract_brand_info(slug, file_storage=file, pasted_text=pasted_text)
    except smart_fill.SmartFillError as e:
        error = str(e)
    else:
        draft = result["guidelines_draft"]
        source_label = (file.filename if file and file.filename else "pasted text")
        onboarding.save_guidelines_extraction(slug, result, source_label)
        for concept in result["concepts"]:
            concept_results.append(_auto_generate_concept(slug, concept))

    return render_template(
        "brand.html",
        **_brand_page_context(slug, pdf_error=error, guidelines_draft=draft, concept_results=concept_results),
    )


@bp.route("/clients/<slug>/brand/website-scan", methods=["POST"])
def website_scan_view(slug):
    _require_client(slug)
    url = request.form.get("website_url", "")
    error = None

    try:
        result = website_scan.scan_website(slug, url)
    except website_scan.WebsiteScanError as e:
        error = str(e)
    else:
        onboarding.save_website_extraction(slug, result)

    return render_template("brand.html", **_brand_page_context(slug, website_error=error))


@bp.route("/clients/<slug>/brand/export", methods=["GET"])
def export_brand(slug):
    _require_client(slug)
    markdown = _build_brand_export_markdown(slug)
    return Response(
        markdown,
        mimetype="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{slug}-brand-summary.md"'},
    )


@bp.route("/clients/<slug>/brand/export.zip", methods=["GET"])
def export_brand_bundle(slug):
    _require_client(slug)
    buf = _build_brand_bundle_zip(slug)
    return Response(
        buf.getvalue(),
        mimetype="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{slug}-brand-bundle.zip"'},
    )
