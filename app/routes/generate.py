import json
import os

from flask import Blueprint, abort, render_template, request, send_from_directory

import templates as t
from app import storage
from design_system import Brand
from design_system.brand import BrandAssetMissingError

bp = Blueprint("generate", __name__)


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


@bp.route("/clients/<slug>/generate")
def picker(slug):
    _require_client(slug)
    specs = t.all_templates()
    return render_template("generate_picker.html", slug=slug, specs=specs.values())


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

    photos = storage.list_photos(slug)
    error = None
    output_url = None

    if request.method == "POST":
        form = request.form.copy()
        form["_slug"] = slug
        try:
            kwargs = {param.name: _parse_param(param, form, request.files) for param in spec.params}
            missing = [p.label for p in spec.params if p.required and not kwargs[p.name]]
            if missing:
                error = f"Required: {', '.join(missing)}"
            else:
                brand = Brand.load(slug)
                out_path = storage.next_output_path(slug, template_key)
                spec.func(brand=brand, out_path=out_path, **kwargs)
                rel = os.path.relpath(out_path, storage.client_dir(slug)).replace(os.sep, "/")
                output_url = f"/clients/{slug}/files/{rel}"
        except BrandAssetMissingError as e:
            error = str(e)
        except (ValueError, json.JSONDecodeError) as e:
            error = f"Invalid input: {e}"
        except Exception as e:
            error = f"Couldn't generate: {e}"

    return render_template(
        "generate_form.html",
        slug=slug,
        spec=spec,
        photos=photos,
        error=error,
        output_url=output_url,
    )
