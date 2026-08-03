"""
Filesystem storage helpers for the web app — everything reads/writes
directly under clients/<slug>/, the same tree the CLI and Claude Code use.
No database: the client directory tree is the single source of truth.

(The Creative Organizer feature — Drive-synced workspaces, Canva links,
tags — needs a real database and lives in workspace_storage.py/
google_drive.py/models.py instead. This module stays scoped to the local
filesystem concerns it already owns.)
"""

import json
import os
import re
import time
import uuid

from werkzeug.utils import secure_filename

from design_system.brand import CLIENTS_DIR, DEFAULT_TOKENS

FONT_ROLES = ("anton", "bold", "medium", "italic", "regular")


SLUG_RE = re.compile(r"^[a-z0-9-]+$")


def slugify(name):
    return re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")


def is_valid_slug(slug):
    return bool(slug) and bool(SLUG_RE.match(slug))


def client_dir(slug):
    return os.path.join(CLIENTS_DIR, slug)


def list_clients():
    if not os.path.isdir(CLIENTS_DIR):
        return []
    slugs = sorted(
        name for name in os.listdir(CLIENTS_DIR)
        if os.path.isfile(os.path.join(CLIENTS_DIR, name, "tokens", "colors.json"))
    )
    return slugs


def client_exists(slug):
    return os.path.isfile(os.path.join(client_dir(slug), "tokens", "colors.json"))


def scaffold_client(slug, display_name):
    base = client_dir(slug)
    for sub in ("tokens", "assets/logo", "assets/fonts", "assets/photos", "assets/samples", "outputs"):
        os.makedirs(os.path.join(base, sub), exist_ok=True)

    save_json(os.path.join(base, "tokens", "colors.json"), dict(DEFAULT_TOKENS))
    write_text(os.path.join(base, "tokens", "typography.md"),
               f"# {display_name} — Typography\n\n_(add sizing/role notes as they're decided)_\n")
    write_text(os.path.join(base, "guidelines.md"),
               f"# {display_name} — Brand Guidelines\n\n_(voice, tone, and visual rules go here)_\n\n"
               "## Reference ideas\n_(free text or links)_\n")
    write_text(os.path.join(base, "LEARNINGS.md"),
               f"# {display_name} — Learnings\n\n"
               "Updated interactively via Claude Code as samples/ideas are dropped in.\n\n"
               "_No learnings recorded yet._\n")
    save_json(os.path.join(base, "assets", "samples", "manifest.json"), [])
    save_json(os.path.join(base, "assets", "fonts", "manifest.json"), {})


# -- generic file helpers --------------------------------------------------

def read_text(path, default=""):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as f:
        return f.read()


def write_text(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def load_json(path, default=None):
    if not os.path.isfile(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


# -- client-scoped helpers --------------------------------------------------

def colors_path(slug):
    return os.path.join(client_dir(slug), "tokens", "colors.json")


def guidelines_path(slug):
    return os.path.join(client_dir(slug), "guidelines.md")


def learnings_path(slug):
    return os.path.join(client_dir(slug), "LEARNINGS.md")


def logo_dir(slug):
    return os.path.join(client_dir(slug), "assets", "logo")


def fonts_dir(slug):
    return os.path.join(client_dir(slug), "assets", "fonts")


def font_manifest_path(slug):
    return os.path.join(fonts_dir(slug), "manifest.json")


def photos_dir(slug):
    return os.path.join(client_dir(slug), "assets", "photos")


def samples_dir(slug):
    return os.path.join(client_dir(slug), "assets", "samples")


def sample_manifest_path(slug):
    return os.path.join(samples_dir(slug), "manifest.json")


def outputs_dir(slug):
    return os.path.join(client_dir(slug), "outputs")


def list_logos(slug):
    d = logo_dir(slug)
    if not os.path.isdir(d):
        return []
    return sorted(f for f in os.listdir(d) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))


def get_primary_logo(slug):
    marker = os.path.join(logo_dir(slug), "primary.txt")
    return read_text(marker, default="").strip() or None


def set_primary_logo(slug, filename):
    write_text(os.path.join(logo_dir(slug), "primary.txt"), filename)


def logo_manifest_path(slug):
    return os.path.join(logo_dir(slug), "manifest.json")


def load_logo_tags(slug):
    return load_json(logo_manifest_path(slug), {})


def set_logo_tags(slug, filename, tags):
    manifest = load_logo_tags(slug)
    manifest[filename] = {"tags": tags}
    save_json(logo_manifest_path(slug), manifest)


def save_logo_bytes(slug, image_bytes, extension="png"):
    d = logo_dir(slug)
    os.makedirs(d, exist_ok=True)
    filename = f"logo-{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}.{extension}"
    with open(os.path.join(d, filename), "wb") as f:
        f.write(image_bytes)
    return filename


def list_photos(slug):
    d = photos_dir(slug)
    if not os.path.isdir(d):
        return []
    return sorted(f for f in os.listdir(d) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))


def ai_photos_dir(slug):
    return os.path.join(photos_dir(slug), "ai-generated")


def list_ai_photos(slug):
    """Returns values like 'ai-generated/20260728-153000-sunset-a1b2c3.jpg' —
    ready to use directly as a <select> option value (joins onto photos_dir()
    the same way a plain filename does)."""
    d = ai_photos_dir(slug)
    if not os.path.isdir(d):
        return []
    files = sorted(f for f in os.listdir(d) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))
    return [f"ai-generated/{f}" for f in files]


def save_ai_image(slug, image_bytes, prompt):
    d = ai_photos_dir(slug)
    os.makedirs(d, exist_ok=True)
    slug_prompt = re.sub(r"[^a-z0-9]+", "-", prompt.strip().lower())[:40].strip("-") or "image"
    filename = f"{time.strftime('%Y%m%d-%H%M%S')}-{slug_prompt}-{uuid.uuid4().hex[:6]}.jpg"
    with open(os.path.join(d, filename), "wb") as f:
        f.write(image_bytes)
    return f"ai-generated/{filename}"


def list_samples(slug, kind=None):
    manifest = load_json(sample_manifest_path(slug), [])
    for entry in manifest:
        entry.setdefault("kind", "inspiration")  # entries saved before the kind split default here
    if kind is not None:
        manifest = [entry for entry in manifest if entry["kind"] == kind]
    return manifest


def add_sample(slug, filename, note, kind="inspiration"):
    manifest = load_json(sample_manifest_path(slug), [])
    manifest.append({
        "file": filename, "note": note, "kind": kind, "uploaded_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })
    save_json(sample_manifest_path(slug), manifest)


def onboarding_extraction_path(slug):
    return os.path.join(client_dir(slug), "onboarding_extraction.json")


def append_learnings_entry(slug, diff_lines, note):
    """One of two code paths allowed to write LEARNINGS.md automatically —
    scoped to the brand-onboarding extraction-review flow (see also
    append_sample_learning_entry for the Samples-tab flow). Everywhere else in
    the app, LEARNINGS.md stays read-only (edited interactively via Claude Code)."""
    existing = read_text(learnings_path(slug))
    section = [f"\n## Brand onboarding update — {time.strftime('%Y-%m-%d %H:%M:%S')}\n"]
    section.extend(f"- {line}" for line in diff_lines)
    if note and note.strip():
        section.append(f"\n**Why:** {note.strip()}")
    section.append("")
    write_text(learnings_path(slug), existing.rstrip("\n") + "\n" + "\n".join(section) + "\n")


def sample_learning_draft_path(slug):
    return os.path.join(samples_dir(slug), "pending_takeaways.json")


def set_sample_learning_draft(slug, filename, takeaway):
    drafts = load_json(sample_learning_draft_path(slug), {})
    drafts[filename] = takeaway
    save_json(sample_learning_draft_path(slug), drafts)


def load_sample_learning_drafts(slug):
    return load_json(sample_learning_draft_path(slug), {})


def pop_sample_learning_draft(slug, filename):
    drafts = load_json(sample_learning_draft_path(slug), {})
    drafts.pop(filename, None)
    save_json(sample_learning_draft_path(slug), drafts)


def append_sample_learning_entry(slug, sample_file, takeaway, kind="inspiration"):
    """The other of two code paths allowed to write LEARNINGS.md automatically
    — scoped to the Samples-tab style-takeaway review flow (see also
    append_learnings_entry for the brand-onboarding flow)."""
    header = "Past creative reference" if kind == "past_creative" else "Sample style note"
    existing = read_text(learnings_path(slug))
    section = (
        f"\n## {header} — {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"- From {sample_file}: {takeaway.strip()}\n"
    )
    write_text(learnings_path(slug), existing.rstrip("\n") + "\n" + section)


def project_history_path(slug):
    return os.path.join(client_dir(slug), "project_history.json")


def list_project_history(slug, template_key=None):
    """Newest-first. Optionally filtered to one template_key."""
    entries = load_json(project_history_path(slug), [])
    if template_key:
        entries = [e for e in entries if e.get("template_key") == template_key]
    return list(reversed(entries))


def add_project_history_entry(slug, template_key, copy_values, output_path):
    entries = load_json(project_history_path(slug), [])
    entry_id = f"{time.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:6]}"
    entries.append({
        "id": entry_id,
        "template_key": template_key,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "output_path": output_path,
        "copy_values": copy_values,
    })
    save_json(project_history_path(slug), entries)
    return entry_id


def delete_project_history_entry(slug, entry_id):
    entries = load_json(project_history_path(slug), [])
    kept = [e for e in entries if e.get("id") != entry_id]
    save_json(project_history_path(slug), kept)
    return len(kept) != len(entries)


def next_output_path(slug, template_key, ext="jpg"):
    d = os.path.join(outputs_dir(slug), template_key)
    os.makedirs(d, exist_ok=True)
    filename = f"{time.strftime('%Y%m%d-%H%M%S')}.{ext}"
    return os.path.join(d, filename)


def save_upload(file_storage, dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    filename = secure_filename(file_storage.filename)
    dest = os.path.join(dest_dir, filename)
    file_storage.save(dest)
    return filename
