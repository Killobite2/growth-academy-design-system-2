"""
DB-facing helpers for the Creative Organizer feature — workspaces,
categories, tags, and Canva links. Procedural style, matching app/storage.py.

Drive file listings are never cached here; search_files() always asks Drive
live for a category's files, then applies filename/type filtering and
intersects with FileTag rows for the tag filter.
"""

from app import google_drive
from app.db import db
from app.models import CanvaLink, Category, ClientWorkspace, FileTag, Tag

DEFAULT_CATEGORIES = ["Reels", "Ads", "Raw Footage", "Final Exports"]


# -- workspace --------------------------------------------------------------

def get_workspace(slug):
    return ClientWorkspace.query.filter_by(slug=slug).first()


def get_or_create_workspace(slug):
    workspace = get_workspace(slug)
    if workspace is None:
        workspace = ClientWorkspace(slug=slug)
        db.session.add(workspace)
        db.session.commit()
    return workspace


def link_folder(workspace, folder_id, folder_url):
    workspace.drive_root_folder_id = folder_id
    workspace.drive_root_folder_url = folder_url
    db.session.commit()


def setup_workspace(slug, display_name, existing_folder_id=None):
    """Link-or-create a client's Drive root folder and seed default categories."""
    workspace = get_or_create_workspace(slug)

    if existing_folder_id:
        folder_id = existing_folder_id
    else:
        app_root = google_drive.ensure_app_root_folder()
        folder_id = google_drive.create_folder(display_name, parent_id=app_root)

    folder_url = google_drive.get_folder_url(folder_id)
    link_folder(workspace, folder_id, folder_url)

    for name in DEFAULT_CATEGORIES:
        create_category(workspace, name)

    return workspace


# -- categories ---------------------------------------------------------

def list_categories(workspace):
    return Category.query.filter_by(workspace_id=workspace.id).order_by(Category.position, Category.id).all()


def get_category(workspace, category_id):
    return Category.query.filter_by(workspace_id=workspace.id, id=category_id).first()


def create_category(workspace, name):
    drive_folder_id = google_drive.create_folder(name, parent_id=workspace.drive_root_folder_id)
    position = Category.query.filter_by(workspace_id=workspace.id).count()
    category = Category(workspace_id=workspace.id, name=name, drive_folder_id=drive_folder_id, position=position)
    db.session.add(category)
    db.session.commit()
    return category


def rename_category(category, name):
    category.name = name
    db.session.commit()


def delete_category(category):
    """Deletes the DB row only — the Drive subfolder is left in place,
    a non-destructive default for an internal tool."""
    db.session.delete(category)
    db.session.commit()


# -- tags -----------------------------------------------------------------

def list_tags(workspace):
    return Tag.query.filter_by(workspace_id=workspace.id).order_by(Tag.name).all()


def get_or_create_tag(workspace, name):
    name = name.strip().lower()
    tag = Tag.query.filter_by(workspace_id=workspace.id, name=name).first()
    if tag is None:
        tag = Tag(workspace_id=workspace.id, name=name)
        db.session.add(tag)
        db.session.commit()
    return tag


def tag_file(workspace, drive_file_id, tag_name):
    tag = get_or_create_tag(workspace, tag_name)
    existing = FileTag.query.filter_by(drive_file_id=drive_file_id, tag_id=tag.id).first()
    if existing is None:
        db.session.add(FileTag(workspace_id=workspace.id, drive_file_id=drive_file_id, tag_id=tag.id))
        db.session.commit()
    return tag


def untag_file(drive_file_id, tag_id):
    FileTag.query.filter_by(drive_file_id=drive_file_id, tag_id=tag_id).delete()
    db.session.commit()


def tags_for_file(drive_file_id):
    return (
        Tag.query.join(FileTag, FileTag.tag_id == Tag.id)
        .filter(FileTag.drive_file_id == drive_file_id)
        .all()
    )


def _file_ids_with_tag(workspace, tag_name):
    tag = Tag.query.filter_by(workspace_id=workspace.id, name=tag_name.strip().lower()).first()
    if tag is None:
        return set()
    rows = FileTag.query.filter_by(workspace_id=workspace.id, tag_id=tag.id).all()
    return {row.drive_file_id for row in rows}


# -- search/filter --------------------------------------------------------

def search_files(workspace, category, q=None, mime_type=None, tag=None):
    files, _ = google_drive.list_children(category.drive_folder_id, page_size=1000)

    if q:
        needle = q.strip().lower()
        files = [f for f in files if needle in f["name"].lower()]

    if mime_type:
        files = [f for f in files if f.get("mimeType", "").startswith(mime_type)]

    if tag:
        tagged_ids = _file_ids_with_tag(workspace, tag)
        files = [f for f in files if f["id"] in tagged_ids]

    file_ids = [f["id"] for f in files]
    tags_by_file = {}
    if file_ids:
        rows = (
            db.session.query(FileTag.drive_file_id, Tag.id, Tag.name)
            .join(Tag, Tag.id == FileTag.tag_id)
            .filter(FileTag.drive_file_id.in_(file_ids))
            .all()
        )
        for file_id, tag_id, tag_name in rows:
            tags_by_file.setdefault(file_id, []).append({"id": tag_id, "name": tag_name})

    for f in files:
        f["tags"] = sorted(tags_by_file.get(f["id"], []), key=lambda t: t["name"])

    return files


# -- Canva links ------------------------------------------------------------

def list_canva_links(workspace, category_id=None):
    query = CanvaLink.query.filter_by(workspace_id=workspace.id)
    if category_id is not None:
        query = query.filter_by(category_id=category_id)
    return query.order_by(CanvaLink.created_at.desc()).all()


def add_canva_link(workspace, title, url, notes="", category_id=None):
    link = CanvaLink(workspace_id=workspace.id, category_id=category_id, title=title, url=url, notes=notes)
    db.session.add(link)
    db.session.commit()
    return link


def delete_canva_link(link):
    db.session.delete(link)
    db.session.commit()
