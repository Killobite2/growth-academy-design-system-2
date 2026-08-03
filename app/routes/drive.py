import os

from flask import Blueprint, Response, abort, redirect, request, session, url_for

from app import google_drive, storage

bp = Blueprint("drive", __name__)


def _require_client(slug):
    if not storage.is_valid_slug(slug) or not storage.client_exists(slug):
        abort(404)


def _redirect_uri():
    return os.environ.get("GOOGLE_OAUTH_REDIRECT_URI") or url_for("drive.oauth2callback", _external=True)


@bp.route("/drive/connect")
def connect():
    next_slug = request.args.get("next")
    flow = google_drive.build_flow(_redirect_uri())
    auth_url, state = flow.authorization_url(access_type="offline", prompt="consent", include_granted_scopes="true")
    session["drive_oauth_state"] = state
    if next_slug:
        session["drive_oauth_next"] = next_slug
    return redirect(auth_url)


@bp.route("/drive/oauth2callback")
def oauth2callback():
    state = session.pop("drive_oauth_state", None)
    if not state or state != request.args.get("state"):
        abort(400, "Invalid OAuth state")

    flow = google_drive.build_flow(_redirect_uri(), state=state)
    flow.fetch_token(authorization_response=request.url)
    google_drive.save_credentials(flow.credentials)
    google_drive.record_account_email()

    next_slug = session.pop("drive_oauth_next", None)
    if next_slug and storage.is_valid_slug(next_slug) and storage.client_exists(next_slug):
        return redirect(url_for("workspace.view_workspace", slug=next_slug))
    return redirect(url_for("clients.index"))


@bp.route("/drive/disconnect", methods=["POST"])
def disconnect():
    google_drive.disconnect()
    return redirect(url_for("clients.index"))


@bp.route("/clients/<slug>/workspace/files/<file_id>/thumbnail")
def file_thumbnail(slug, file_id):
    _require_client(slug)
    content, content_type = google_drive.download_thumbnail(file_id)
    if content is None:
        abort(404)
    return Response(content, mimetype=content_type)
