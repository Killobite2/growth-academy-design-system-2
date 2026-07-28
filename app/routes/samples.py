from flask import Blueprint, abort, jsonify, render_template, request

from app import storage

bp = Blueprint("samples", __name__)


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


@bp.route("/clients/<slug>/samples", methods=["GET"])
def view_samples(slug):
    _require_client(slug)
    samples = list(reversed(storage.list_samples(slug)))
    return render_template("samples.html", slug=slug, samples=samples)


@bp.route("/clients/<slug>/samples/upload", methods=["POST"])
def upload_sample(slug):
    _require_client(slug)
    file = request.files.get("file")
    note = request.form.get("note", "").strip()
    if not file or not file.filename:
        return jsonify({"error": "No file provided"}), 400
    filename = storage.save_upload(file, storage.samples_dir(slug))
    storage.add_sample(slug, filename, note)
    return jsonify({"ok": True, "file": filename})
