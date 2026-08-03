"""
DB models for the Creative Organizer feature (Drive-synced workspaces, Canva
links, tags, and the single Google OAuth token). This is deliberately
separate from clients/<slug>/ — that filesystem tree stays the source of
truth for whether a client exists at all (brand tokens, fonts, logo). A
ClientWorkspace row only exists once a client opts into the Drive feature.

No Drive file listing is cached here — Drive itself stays the source of
truth for "what files exist" in a category, the same way the filesystem is
for local assets. Tags are the one exception: they're stored here, keyed by
drive_file_id, and joined against a live Drive listing at query time.
"""

from datetime import datetime

from app.db import db


class ClientWorkspace(db.Model):
    __tablename__ = "client_workspaces"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(120), unique=True, nullable=False, index=True)
    drive_root_folder_id = db.Column(db.String(128))
    drive_root_folder_url = db.Column(db.String(512))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    categories = db.relationship("Category", backref="workspace", cascade="all, delete-orphan")
    canva_links = db.relationship("CanvaLink", backref="workspace", cascade="all, delete-orphan")
    tags = db.relationship("Tag", backref="workspace", cascade="all, delete-orphan")


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = (db.UniqueConstraint("workspace_id", "name", name="uq_category_workspace_name"),)

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("client_workspaces.id"), nullable=False)
    name = db.Column(db.String(120), nullable=False)
    drive_folder_id = db.Column(db.String(128))
    position = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class CanvaLink(db.Model):
    __tablename__ = "canva_links"

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("client_workspaces.id"), nullable=False)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=True)  # null = client-level
    title = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(1000), nullable=False)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    category = db.relationship("Category")


class Tag(db.Model):
    __tablename__ = "tags"
    __table_args__ = (db.UniqueConstraint("workspace_id", "name", name="uq_tag_workspace_name"),)

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("client_workspaces.id"), nullable=False)
    name = db.Column(db.String(60), nullable=False)


class FileTag(db.Model):
    __tablename__ = "file_tags"
    __table_args__ = (db.UniqueConstraint("drive_file_id", "tag_id", name="uq_file_tag"),)

    id = db.Column(db.Integer, primary_key=True)
    workspace_id = db.Column(db.Integer, db.ForeignKey("client_workspaces.id"), nullable=False)
    drive_file_id = db.Column(db.String(128), nullable=False, index=True)
    tag_id = db.Column(db.Integer, db.ForeignKey("tags.id"), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    tag = db.relationship("Tag")


class GoogleOAuthToken(db.Model):
    """Singleton row (enforced in application code, not a DB constraint) —
    one freelancer, one connected Drive account."""
    __tablename__ = "google_oauth_tokens"

    id = db.Column(db.Integer, primary_key=True)
    account_email = db.Column(db.String(255))
    access_token = db.Column(db.Text, nullable=False)   # Fernet-encrypted
    refresh_token = db.Column(db.Text, nullable=False)  # Fernet-encrypted
    token_expiry = db.Column(db.DateTime)
    scopes = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class AppSetting(db.Model):
    """Small key/value store — used to cache the single app-level Drive
    root folder ID that all client folders nest under."""
    __tablename__ = "app_settings"

    key = db.Column(db.String(120), primary_key=True)
    value = db.Column(db.Text)
