from flask import Blueprint, abort, redirect, request, url_for

from app import storage, workspace_storage

bp = Blueprint("canva", __name__)


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


@bp.route("/clients/<slug>/workspace/canva-links", methods=["POST"])
def add_link(slug):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    if workspace is None:
        abort(404)

    title = (request.form.get("title") or "").strip()
    url_value = (request.form.get("url") or "").strip()
    notes = (request.form.get("notes") or "").strip()
    category_id = request.form.get("category_id") or None
    if category_id:
        category_id = int(category_id)

    if title and url_value:
        workspace_storage.add_canva_link(workspace, title, url_value, notes, category_id)

    return redirect(url_for("workspace.view_workspace", slug=slug))


@bp.route("/clients/<slug>/workspace/canva-links/<int:link_id>/delete", methods=["POST"])
def delete_link(slug, link_id):
    _require_client(slug)
    workspace = workspace_storage.get_workspace(slug)
    if workspace is None:
        abort(404)

    from app.models import CanvaLink
    link = CanvaLink.query.filter_by(workspace_id=workspace.id, id=link_id).first()
    if link is None:
        abort(404)
    workspace_storage.delete_canva_link(link)
    return redirect(url_for("workspace.view_workspace", slug=slug))
