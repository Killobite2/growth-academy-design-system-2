from flask import Blueprint, abort, redirect, render_template, request, send_from_directory, url_for

from app import storage

bp = Blueprint("clients", __name__)


@bp.route("/")
def index():
    slugs = storage.list_clients()
    return render_template("index.html", slugs=slugs)


@bp.route("/clients/new", methods=["GET", "POST"])
def new_client():
    if request.method == "POST":
        display_name = request.form.get("display_name", "").strip()
        slug = storage.slugify(request.form.get("slug") or display_name)
        if not display_name or not storage.is_valid_slug(slug):
            return render_template("new_client.html", error="Enter a name that produces a valid slug."), 400
        if storage.client_exists(slug):
            return render_template("new_client.html", error=f"Client '{slug}' already exists."), 400
        storage.scaffold_client(slug, display_name)
        return redirect(url_for("brand.edit_brand", slug=slug))
    return render_template("new_client.html", error=None)


@bp.route("/clients/<slug>/files/<path:relpath>")
def client_file(slug, relpath):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)
    return send_from_directory(storage.client_dir(slug), relpath)
