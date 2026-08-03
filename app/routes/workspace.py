from flask import Blueprint, abort, jsonify, redirect, render_template, request, url_for

from app import google_drive, storage, workspace_storage

bp = Blueprint("workspace", __name__)


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


def _wants_partial():
    return request.headers.get("X-Requested-With") == "XMLHttpRequest" or request.args.get("partial") == "1"


@bp.route("/clients/<slug>/workspace")
def view_workspace(slug):
    _require_client(slug)

    if not google_drive.is_connected():
        return render_template("workspace.html", slug=slug, connected=False, workspace=None)

    account_email = google_drive.get_account_email()
    workspace = workspace_storage.get_workspace(slug)
    if workspace is None or not workspace.drive_root_folder_id:
        return render_template("workspace.html", slug=slug, connected=True, account_email=account_email, workspace=None)

    categories = workspace_storage.list_categories(workspace)
    canva_links = workspace_storage.list_canva_links(workspace, category_id=None)
    active_category = categories[0] if categories else None
    files = workspace_storage.search_files(workspace, active_category) if active_category else []

    return render_template(
        "workspace.html",
        slug=slug,
        connected=True,
        account_email=account_email,
        workspace=workspace,
        categories=categories,
        active_category=active_category,
        files=files,
        canva_links=canva_links,
    )


@bp.route("/clients/<slug>/workspace/setup", methods=["POST"])
def setup_workspace(slug):
    _require_client(slug)
    if not google_drive.is_connected():
        return redirect(url_for("drive.connect", next=slug))

    existing_folder_id = (request.form.get("existing_folder_id") or "").strip() or None
    if existing_folder_id and "/" in existing_folder_id:
        # Accept a pasted Drive folder URL, not just a bare ID.
        existing_folder_id = existing_folder_id.rstrip("/").split("/")[-1].split("?")[0]

    workspace_storage.setup_workspace(slug, slug, existing_folder_id)
    return redirect(url_for("workspace.view_workspace", slug=slug))


@bp.route("/clients/<slug>/workspace/categories", methods=["POST"])
def create_category(slug):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    if workspace is None:
        abort(404)
    name = (request.form.get("name") or "").strip()
    if name:
        workspace_storage.create_category(workspace, name)
    return redirect(url_for("workspace.view_workspace", slug=slug))


@bp.route("/clients/<slug>/workspace/categories/<int:category_id>/rename", methods=["POST"])
def rename_category(slug, category_id):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    category = workspace_storage.get_category(workspace, category_id) if workspace else None
    if category is None:
        abort(404)
    name = (request.form.get("name") or "").strip()
    if name:
        workspace_storage.rename_category(category, name)
    return redirect(url_for("workspace.view_workspace", slug=slug))


@bp.route("/clients/<slug>/workspace/categories/<int:category_id>/delete", methods=["POST"])
def delete_category(slug, category_id):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    category = workspace_storage.get_category(workspace, category_id) if workspace else None
    if category is None:
        abort(404)
    workspace_storage.delete_category(category)
    return redirect(url_for("workspace.view_workspace", slug=slug))


@bp.route("/clients/<slug>/workspace/categories/<int:category_id>")
def view_category(slug, category_id):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    category = workspace_storage.get_category(workspace, category_id) if workspace else None
    if category is None:
        abort(404)

    files = workspace_storage.search_files(
        workspace, category,
        q=request.args.get("q"),
        mime_type=request.args.get("type"),
        tag=request.args.get("tag"),
    )

    if _wants_partial():
        return render_template("_file_grid.html", slug=slug, category=category, files=files)

    categories = workspace_storage.list_categories(workspace)
    canva_links = workspace_storage.list_canva_links(workspace, category_id=None)
    return render_template(
        "workspace.html",
        slug=slug,
        connected=True,
        account_email=google_drive.get_account_email(),
        workspace=workspace,
        categories=categories,
        active_category=category,
        files=files,
        canva_links=canva_links,
    )


@bp.route("/clients/<slug>/workspace/categories/<int:category_id>/upload", methods=["POST"])
def upload_file(slug, category_id):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    category = workspace_storage.get_category(workspace, category_id) if workspace else None
    if category is None:
        abort(404)

    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"error": "No file provided"}), 400

    file_id = google_drive.upload_file(category.drive_folder_id, file)
    return jsonify({"ok": True, "file_id": file_id})


@bp.route("/clients/<slug>/workspace/files/<file_id>/delete", methods=["POST"])
def delete_file(slug, file_id):
    _require_client(slug)
    google_drive.trash_file(file_id)
    return jsonify({"ok": True})


@bp.route("/clients/<slug>/workspace/files/<file_id>/tags", methods=["POST"])
def add_tag(slug, file_id):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    if workspace is None:
        abort(404)
    name = (request.form.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Tag name required"}), 400
    tag = workspace_storage.tag_file(workspace, file_id, name)
    return jsonify({"ok": True, "tag": {"id": tag.id, "name": tag.name}})


@bp.route("/clients/<slug>/workspace/files/<file_id>/tags/<int:tag_id>/delete", methods=["POST"])
def remove_tag(slug, file_id, tag_id):
    _require_client(slug)
    workspace_storage.untag_file(file_id, tag_id)
    return jsonify({"ok": True})
