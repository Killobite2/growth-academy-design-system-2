import os

from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for

from app import onboarding, smart_fill, storage

bp = Blueprint("samples", __name__)

MEDIA_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
SAMPLE_KINDS = {"inspiration", "past_creative"}


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


def _existing_samples(slug, entries):
    """Drops manifest entries whose file isn't actually on disk -- sample
    binaries are gitignored by design, so a fresh checkout with a committed
    manifest.json would otherwise show permanent broken-image cards."""
    samples_dir = storage.samples_dir(slug)
    return [e for e in entries if os.path.isfile(os.path.join(samples_dir, e["file"]))]


@bp.route("/clients/<slug>/samples", methods=["GET"])
def view_samples(slug):
    _require_client(slug)
    drafts = storage.load_sample_learning_drafts(slug)
    cache = onboarding.load_cache(slug)
    token_suggestion_files = {e["sample_file"] for e in cache.get("samples_extracted") or []}
    inspiration = _existing_samples(slug, storage.list_samples(slug, kind="inspiration"))
    past_creative = _existing_samples(slug, storage.list_samples(slug, kind="past_creative"))
    return render_template(
        "samples.html",
        slug=slug,
        inspiration_samples=list(reversed(inspiration)),
        past_creative_samples=list(reversed(past_creative)),
        drafts=drafts,
        token_suggestion_files=token_suggestion_files,
    )


@bp.route("/clients/<slug>/samples/upload", methods=["POST"])
def upload_sample(slug):
    _require_client(slug)
    file = request.files.get("file")
    note = request.form.get("note", "").strip()
    kind = request.form.get("kind", "inspiration")
    if kind not in SAMPLE_KINDS:
        kind = "inspiration"
    if not file or not file.filename:
        return jsonify({"error": "No file provided"}), 400

    ext = os.path.splitext(file.filename)[1].lower()
    image_bytes = file.read()
    file.stream.seek(0)
    filename = storage.save_upload(file, storage.samples_dir(slug))
    storage.add_sample(slug, filename, note, kind=kind)

    media_type = MEDIA_TYPES.get(ext)
    if media_type:
        try:
            result = smart_fill.summarize_sample(slug, image_bytes, media_type, note, kind=kind)
            if result["style_takeaway"]:
                storage.set_sample_learning_draft(slug, filename, result["style_takeaway"])
            onboarding.save_sample_extraction(slug, filename, result["suggested_colors"], result["suggested_fonts"])
        except smart_fill.SmartFillError:
            pass  # best-effort — the sample itself is already saved either way

    return jsonify({"ok": True, "file": filename})


@bp.route("/clients/<slug>/samples/<path:filename>/learn", methods=["POST"])
def learn_sample(slug, filename):
    _require_client(slug)
    action = request.form.get("action")
    if action == "save":
        takeaway = request.form.get("takeaway", "").strip()
        if takeaway:
            entry = next((s for s in storage.list_samples(slug) if s["file"] == filename), None)
            kind = entry["kind"] if entry else "inspiration"
            storage.append_sample_learning_entry(slug, filename, takeaway, kind=kind)
    storage.pop_sample_learning_draft(slug, filename)
    onboarding.clear_sample_extraction(slug, filename)
    return redirect(url_for("samples.view_samples", slug=slug))
