import json
import os

from flask import Blueprint, abort, jsonify, render_template, request, send_from_directory

import templates as t
from app import ai_image, smart_fill, storage
from design_system import Brand
from design_system.brand import BrandAssetMissingError

bp = Blueprint("generate", __name__)


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


def _default_form_context(slug, spec):
    return dict(
        slug=slug,
        spec=spec,
        photos=storage.list_photos(slug),
        ai_photos=storage.list_ai_photos(slug),
        error=None,
        output_url=None,
        values={p.name: p.default for p in spec.params},
        brief="",
        ai_prompt="",
        format="jpg",
    )


CONSTRAINT_FIELDS = ("headline", "sub_headline", "tone", "cta", "avoid_words")


@bp.route("/clients/<slug>/generate", methods=["GET", "POST"])
def picker(slug):
    _require_client(slug)
    specs = t.all_templates()
    error = None
    brief = ""
    raw_constraints = {field: "" for field in CONSTRAINT_FIELDS}

    if request.method == "POST":
        brief = request.form.get("brief", "")
        raw_constraints = {field: request.form.get(field, "") for field in CONSTRAINT_FIELDS}
        constraints = {k: v.strip() for k, v in raw_constraints.items() if v.strip()}
        if "avoid_words" in constraints:
            constraints["avoid_words"] = [w.strip() for w in constraints["avoid_words"].split(",") if w.strip()]

        try:
            template_key, values = smart_fill.suggest_template_and_copy(slug, brief, constraints)
        except smart_fill.SmartFillError as e:
            error = str(e)
        else:
            spec = t.get(template_key)
            ctx = _default_form_context(slug, spec)
            ctx["values"].update(values)
            return render_template("generate_form.html", **ctx)

    return render_template(
        "generate_picker.html",
        slug=slug,
        specs=specs.values(),
        error=error,
        brief=brief,
        photos=storage.list_photos(slug),
        ai_photos=storage.list_ai_photos(slug),
        idea_results=None,
        idea_error=None,
        **raw_constraints,
    )


def _summarize_idea(spec, values):
    fillable_names = [p.name for p in smart_fill.fillable_params(spec)]
    parts = []
    for name in fillable_names:
        v = values.get(name)
        if v:
            parts.append(str(v).splitlines()[0][:80])
        if len(parts) >= 2:
            break
    return " — ".join(parts) or "(no preview)"


@bp.route("/clients/<slug>/generate/suggest-ideas", methods=["POST"])
def suggest_ideas(slug):
    _require_client(slug)
    specs = t.all_templates()
    idea_results = None
    idea_error = None
    try:
        ideas = smart_fill.suggest_ideas(slug)
    except smart_fill.SmartFillError as e:
        idea_error = str(e)
    else:
        idea_results = [
            {
                "template_key": key,
                "label": specs[key].label,
                "summary": _summarize_idea(specs[key], values),
                "values_json": json.dumps(values),
            }
            for key, values in ideas
        ]

    return render_template(
        "generate_picker.html",
        slug=slug,
        specs=specs.values(),
        error=None,
        brief="",
        photos=storage.list_photos(slug),
        ai_photos=storage.list_ai_photos(slug),
        idea_results=idea_results,
        idea_error=idea_error,
        **{field: "" for field in CONSTRAINT_FIELDS},
    )


@bp.route("/clients/<slug>/generate/suggest-ideas/use", methods=["POST"])
def suggest_ideas_use(slug):
    _require_client(slug)
    template_key = request.form.get("template_key")
    try:
        spec = t.get(template_key)
        values = json.loads(request.form.get("values_json", "{}"))
    except (KeyError, json.JSONDecodeError):
        abort(400)

    ctx = _default_form_context(slug, spec)
    ctx["values"].update(values)
    return render_template("generate_form.html", **ctx)


@bp.route("/clients/<slug>/generate/assets/upload", methods=["POST"])
def upload_asset(slug):
    _require_client(slug)
    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"error": "No file provided"}), 400
    filename = storage.save_upload(file, storage.photos_dir(slug))
    return jsonify({"ok": True, "file": filename})


def _parse_param(param, form, files):
    if param.kind == "lines":
        raw = form.get(param.name, "")
        return [line.strip() for line in raw.splitlines() if line.strip()]
    if param.kind == "bool":
        return form.get(param.name) == "on"
    if param.kind == "json":
        raw = form.get(param.name, "").strip()
        return json.loads(raw) if raw else param.default
    if param.kind == "photo":
        upload = files.get(param.name + "_upload")
        if upload and upload.filename:
            filename = storage.save_upload(upload, storage.photos_dir(form.get("_slug")))
            return os.path.join(storage.photos_dir(form.get("_slug")), filename)
        selected = form.get(param.name, "")
        if selected:
            return os.path.join(storage.photos_dir(form.get("_slug")), selected)
        return None
    value = form.get(param.name, "")
    return value if value != "" else param.default


@bp.route("/clients/<slug>/generate/<template_key>", methods=["GET", "POST"])
def run_template(slug, template_key):
    _require_client(slug)
    try:
        spec = t.get(template_key)
    except KeyError:
        abort(404)

    ctx = _default_form_context(slug, spec)
    values = ctx["values"]

    if request.method == "POST":
        action = request.form.get("action", "generate")
        form = request.form.copy()
        form["_slug"] = slug
        ctx["brief"] = request.form.get("_brief", "")
        ctx["ai_prompt"] = request.form.get("_ai_prompt", "")

        # All buttons live on the same <form>, so every field posts regardless
        # of which one was clicked — carry forward whatever the user had typed.
        for p in spec.params:
            if p.kind != "photo":
                posted = request.form.get(p.name)
                if posted is not None:
                    values[p.name] = posted

        if action == "smart_fill":
            try:
                suggested = smart_fill.suggest_copy(slug, spec, ctx["brief"])
                values.update(suggested)
            except smart_fill.SmartFillError as e:
                ctx["error"] = str(e)

        elif action == "generate_ai_photo":
            photo_param = next((p for p in spec.params if p.kind == "photo"), None)
            try:
                if photo_param is None:
                    raise ai_image.AIImageError("This template has no photo field.")
                style = request.form.get("_ai_style", "")
                preset = ai_image.STYLE_PRESETS.get(style, "")
                prompt = f"{ctx['ai_prompt']}, {preset}" if preset else ctx["ai_prompt"]
                image_bytes = ai_image.generate_image(prompt)
                rel = storage.save_ai_image(slug, image_bytes, ctx["ai_prompt"])
                values[photo_param.name] = rel
                ctx["ai_photos"] = storage.list_ai_photos(slug)
            except ai_image.AIImageError as e:
                ctx["error"] = str(e)

        else:
            requested_format = request.form.get("_format", "jpg")
            ctx["format"] = requested_format
            use_svg = requested_format == "svg" and spec.svg_func is not None
            try:
                kwargs = {param.name: _parse_param(param, form, request.files) for param in spec.params}
                missing = [p.label for p in spec.params if p.required and not kwargs[p.name]]
                if missing:
                    ctx["error"] = f"Required: {', '.join(missing)}"
                else:
                    brand = Brand.load(slug)
                    func = spec.svg_func if use_svg else spec.func
                    out_path = storage.next_output_path(slug, template_key, ext="svg" if use_svg else "jpg")
                    func(brand=brand, out_path=out_path, **kwargs)
                    rel = os.path.relpath(out_path, storage.client_dir(slug)).replace(os.sep, "/")
                    ctx["output_url"] = f"/clients/{slug}/files/{rel}"

                    copy_values = {p.name: kwargs[p.name] for p in smart_fill.fillable_params(spec)}
                    storage.add_project_history_entry(slug, template_key, copy_values, rel)
            except BrandAssetMissingError as e:
                ctx["error"] = str(e)
            except (ValueError, json.JSONDecodeError) as e:
                ctx["error"] = f"Invalid input: {e}"
            except Exception as e:
                ctx["error"] = f"Couldn't generate: {e}"

    return render_template("generate_form.html", **ctx)
