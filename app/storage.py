"""
Filesystem storage helpers for the web app — everything reads/writes
directly under clients/<slug>/, the same tree the CLI and Claude Code use.
No database: the client directory tree is the single source of truth.
"""

import json
import os
import re
import time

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


def list_photos(slug):
    d = photos_dir(slug)
    if not os.path.isdir(d):
        return []
    return sorted(f for f in os.listdir(d) if f.lower().endswith((".jpg", ".jpeg", ".png", ".webp")))


def list_samples(slug):
    return load_json(sample_manifest_path(slug), [])


def add_sample(slug, filename, note):
    manifest = list_samples(slug)
    manifest.append({"file": filename, "note": note, "uploaded_at": time.strftime("%Y-%m-%d %H:%M:%S")})
    save_json(sample_manifest_path(slug), manifest)


def next_output_path(slug, template_key):
    d = os.path.join(outputs_dir(slug), template_key)
    os.makedirs(d, exist_ok=True)
    filename = f"{time.strftime('%Y%m%d-%H%M%S')}.jpg"
    return os.path.join(d, filename)


def save_upload(file_storage, dest_dir):
    os.makedirs(dest_dir, exist_ok=True)
    filename = secure_filename(file_storage.filename)
    dest = os.path.join(dest_dir, filename)
    file_storage.save(dest)
    return filename
