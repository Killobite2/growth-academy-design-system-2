"""
Google Drive OAuth + API access for the freelancer's single connected
account. Full `drive` scope is used (not `drive.file`) so that files added
directly in Drive — outside this app — are visible here too; that's only
safe because this is one person's own account, not a multi-tenant product,
and the OAuth consent screen is kept in Testing mode in Google Cloud Console.

Tokens are encrypted at rest (Fernet, key from TOKEN_ENCRYPTION_KEY) and
stored as a singleton row in GoogleOAuthToken, enforced in application code.
"""

import io
import os
from datetime import datetime, timedelta

from cryptography.fernet import Fernet
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

from app.db import db
from app.models import AppSetting, GoogleOAuthToken

SCOPES = ["https://www.googleapis.com/auth/drive"]
APP_ROOT_FOLDER_SETTING = "drive_app_root_folder_id"
FOLDER_MIME = "application/vnd.google-apps.folder"


class DriveNotConnectedError(Exception):
    """Raised when no Google account has been connected yet."""


def _fernet():
    key = os.environ.get("TOKEN_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not set")
    return Fernet(key.encode() if isinstance(key, str) else key)


def _encrypt(value):
    return _fernet().encrypt(value.encode()).decode()


def _decrypt(value):
    return _fernet().decrypt(value.encode()).decode()


# -- OAuth flow ---------------------------------------------------------

def build_flow(redirect_uri, state=None):
    client_config = {
        "web": {
            "client_id": os.environ["GOOGLE_OAUTH_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_OAUTH_CLIENT_SECRET"],
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    }
    return Flow.from_client_config(client_config, scopes=SCOPES, state=state, redirect_uri=redirect_uri)


def is_connected():
    return GoogleOAuthToken.query.first() is not None


def save_credentials(creds):
    row = GoogleOAuthToken.query.first()
    if row is None:
        row = GoogleOAuthToken()
        db.session.add(row)

    row.access_token = _encrypt(creds.token)
    if creds.refresh_token:
        row.refresh_token = _encrypt(creds.refresh_token)
    row.token_expiry = creds.expiry
    row.scopes = " ".join(creds.scopes or SCOPES)
    db.session.commit()


def get_credentials():
    row = GoogleOAuthToken.query.first()
    if row is None:
        raise DriveNotConnectedError("No Google account connected")

    creds = Credentials(
        token=_decrypt(row.access_token),
        refresh_token=_decrypt(row.refresh_token),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["GOOGLE_OAUTH_CLIENT_ID"],
        client_secret=os.environ["GOOGLE_OAUTH_CLIENT_SECRET"],
        scopes=(row.scopes or " ".join(SCOPES)).split(),
    )
    creds.expiry = row.token_expiry

    if creds.expired:
        creds.refresh(Request())
        row.access_token = _encrypt(creds.token)
        row.token_expiry = creds.expiry
        db.session.commit()

    return creds


def record_account_email():
    """Best-effort: fetch and store the connected account's email for display in the UI."""
    row = GoogleOAuthToken.query.first()
    if row is None:
        return
    try:
        about = get_drive_service().about().get(fields="user").execute()
        row.account_email = about.get("user", {}).get("emailAddress")
        db.session.commit()
    except Exception:
        pass


def get_account_email():
    row = GoogleOAuthToken.query.first()
    return row.account_email if row else None


def disconnect():
    row = GoogleOAuthToken.query.first()
    if row is not None:
        db.session.delete(row)
        db.session.commit()


def get_drive_service():
    return build("drive", "v3", credentials=get_credentials(), cache_discovery=False)


# -- folders --------------------------------------------------------------

def ensure_app_root_folder():
    """The one Drive folder all client folders nest under, so the
    freelancer's Drive root doesn't get cluttered with one entry per client."""
    setting = AppSetting.query.get(APP_ROOT_FOLDER_SETTING)
    if setting and setting.value:
        return setting.value

    folder_id = create_folder("Client Creative Files", parent_id=None)
    if setting is None:
        setting = AppSetting(key=APP_ROOT_FOLDER_SETTING, value=folder_id)
        db.session.add(setting)
    else:
        setting.value = folder_id
    db.session.commit()
    return folder_id


def create_folder(name, parent_id=None):
    service = get_drive_service()
    metadata = {"name": name, "mimeType": FOLDER_MIME}
    if parent_id:
        metadata["parents"] = [parent_id]
    folder = service.files().create(body=metadata, fields="id, webViewLink").execute()
    return folder["id"]


def get_folder_url(folder_id):
    service = get_drive_service()
    folder = service.files().get(fileId=folder_id, fields="webViewLink").execute()
    return folder.get("webViewLink")


def list_children(folder_id, page_token=None, page_size=100):
    service = get_drive_service()
    response = service.files().list(
        q=f"'{folder_id}' in parents and trashed=false",
        fields="nextPageToken, files(id, name, mimeType, size, modifiedTime, thumbnailLink, webViewLink)",
        pageSize=page_size,
        pageToken=page_token,
        orderBy="folder,modifiedTime desc",
    ).execute()
    return response.get("files", []), response.get("nextPageToken")


def get_file_metadata(file_id):
    service = get_drive_service()
    return service.files().get(
        fileId=file_id,
        fields="id, name, mimeType, size, modifiedTime, thumbnailLink, webViewLink",
    ).execute()


def upload_file(folder_id, file_storage):
    service = get_drive_service()
    media = MediaIoBaseUpload(
        io.BytesIO(file_storage.read()),
        mimetype=file_storage.mimetype or "application/octet-stream",
        resumable=False,
    )
    metadata = {"name": file_storage.filename, "parents": [folder_id]}
    created = service.files().create(body=metadata, media_body=media, fields="id").execute()
    return created["id"]


def trash_file(file_id):
    """Soft-delete only — never a hard delete, safer default for an internal tool."""
    service = get_drive_service()
    service.files().update(fileId=file_id, body={"trashed": True}).execute()


def download_thumbnail(file_id):
    """Fetch thumbnail bytes server-side so the app never hotlinks Drive's
    short-lived signed thumbnailLink directly in an <img> tag."""
    import httplib2
    from google_auth_httplib2 import AuthorizedHttp

    metadata = get_file_metadata(file_id)
    thumbnail_link = metadata.get("thumbnailLink")
    if not thumbnail_link:
        return None, None

    authed_http = AuthorizedHttp(get_credentials(), http=httplib2.Http())
    response, content = authed_http.request(thumbnail_link)
    if response.status != 200:
        return None, None
    return content, response.get("content-type", "image/jpeg")
