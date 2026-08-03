"""
Glue between cached extraction results (guidelines-source + website-scan) and
the Brand Setup page: builds suggestion/conflict lists for Colors/Fonts, and
computes the plain-English diff shown in the scoped Learnings-update flow.
Pure data-shuffling — no Flask, no Anthropic, no urllib.
"""

import time

from app import storage
from design_system.brand import DEFAULT_TOKENS, FONT_ROLES

COLOR_FIELDS = tuple(DEFAULT_TOKENS.keys())


def _load_cache(slug):
    return storage.load_json(storage.onboarding_extraction_path(slug), {})


def _save_cache(slug, cache):
    storage.save_json(storage.onboarding_extraction_path(slug), cache)


def load_cache(slug):
    return _load_cache(slug)


def clear_cache(slug):
    _save_cache(slug, {})


def save_guidelines_extraction(slug, result, source_label):
    cache = _load_cache(slug)
    cache["guidelines_extracted"] = {
        "source": source_label,
        "extracted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        **result,
    }
    _save_cache(slug, cache)


def save_website_extraction(slug, result):
    cache = _load_cache(slug)
    cache["website_extracted"] = {
        "extracted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        **result,
    }
    _save_cache(slug, cache)


def save_sample_extraction(slug, sample_file, colors, fonts):
    """Unlike guidelines/website (single-slot, latest-wins), samples accumulate
    over time in a list — a chip from an older sample shouldn't vanish just
    because a newer sample was uploaded. Dedups by sample_file (re-analyzing
    the same sample replaces its prior entry)."""
    if not colors and not fonts:
        return
    cache = _load_cache(slug)
    entries = [e for e in cache.get("samples_extracted") or [] if e.get("sample_file") != sample_file]
    entries.append({
        "sample_file": sample_file,
        "extracted_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "colors": colors,
        "fonts": fonts,
    })
    cache["samples_extracted"] = entries
    _save_cache(slug, cache)


def clear_sample_extraction(slug, sample_file):
    cache = _load_cache(slug)
    entries = cache.get("samples_extracted") or []
    filtered = [e for e in entries if e.get("sample_file") != sample_file]
    if len(filtered) != len(entries):
        cache["samples_extracted"] = filtered
        _save_cache(slug, cache)


def build_suggestions(cache):
    """Returns (color_suggestions, font_suggestions, color_conflicts, font_conflicts).
    Suggestions: {role: [{"source": "Guidelines"|"Website"|"Sample: <file>", "hex"/"name": ...}]}
    Conflicts: same shape, filtered to roles where sources actually disagree."""
    guidelines = cache.get("guidelines_extracted") or {}
    website = cache.get("website_extracted") or {}
    samples = cache.get("samples_extracted") or []

    color_suggestions = {role: [] for role in COLOR_FIELDS}
    font_suggestions = {role: [] for role in FONT_ROLES}

    for color in guidelines.get("colors") or []:
        role = color.get("suggested_role")
        if role in color_suggestions and color.get("hex"):
            color_suggestions[role].append({"source": "Guidelines", "hex": color["hex"]})
    for color in website.get("colors") or []:
        role = color.get("suggested_role")
        if role in color_suggestions and color.get("hex"):
            color_suggestions[role].append({"source": "Website", "hex": color["hex"]})
    for entry in samples:
        source = f"Sample: {entry['sample_file']}"
        for color in entry.get("colors") or []:
            role = color.get("suggested_role")
            if role in color_suggestions and color.get("hex"):
                color_suggestions[role].append({"source": source, "hex": color["hex"]})

    for font in guidelines.get("fonts") or []:
        role = font.get("suggested_role")
        if role in font_suggestions and font.get("name"):
            font_suggestions[role].append({"source": "Guidelines", "name": font["name"]})
    for font in website.get("fonts") or []:
        role = font.get("suggested_role")
        if role in font_suggestions and font.get("name"):
            font_suggestions[role].append({"source": "Website", "name": font["name"]})
    for entry in samples:
        source = f"Sample: {entry['sample_file']}"
        for font in entry.get("fonts") or []:
            role = font.get("suggested_role")
            if role in font_suggestions and font.get("name"):
                font_suggestions[role].append({"source": source, "name": font["name"]})

    color_conflicts = {
        role: items for role, items in color_suggestions.items()
        if len({i["hex"].upper() for i in items}) > 1
    }
    font_conflicts = {
        role: items for role, items in font_suggestions.items()
        if len({i["name"].lower() for i in items}) > 1
    }
    return color_suggestions, font_suggestions, color_conflicts, font_conflicts


def compute_learnings_diff(slug, cache):
    """Plain-English lines comparing what was extracted/suggested vs. what's
    currently actually saved. Empty list means nothing pending — hides the
    Learnings-update sub-block entirely."""
    if not cache:
        return []

    lines = []
    guidelines = cache.get("guidelines_extracted") or {}
    website = cache.get("website_extracted") or {}

    if guidelines.get("guidelines_draft"):
        current = storage.read_text(storage.guidelines_path(slug))
        source = guidelines.get("source", "a document")
        if current.strip() == guidelines["guidelines_draft"].strip():
            lines.append(f"Guidelines: extracted from {source} and saved as suggested.")
        else:
            lines.append(f"Guidelines: extracted from {source}, but the saved version differs from the draft.")

    saved_colors = storage.load_json(storage.colors_path(slug), dict(DEFAULT_TOKENS))
    saved_fonts = storage.load_json(storage.font_manifest_path(slug), {})
    color_suggestions, font_suggestions, _, _ = build_suggestions(cache)

    for role, items in color_suggestions.items():
        if not items:
            continue
        saved_hex = (saved_colors.get(role) or "").upper()
        suggested_hexes = {i["hex"].upper() for i in items}
        sources = ", ".join(sorted({i["source"] for i in items}))
        if saved_hex in suggested_hexes:
            lines.append(f"Color '{role}': kept the value suggested from {sources} ({saved_hex}).")
        else:
            lines.append(f"Color '{role}': suggested from {sources}, but changed to {saved_hex}.")

    for role, items in font_suggestions.items():
        if not items:
            continue
        saved_entry = saved_fonts.get(role) or {}
        saved_name = (saved_entry.get("name") or "").lower()
        suggested_names = {i["name"].lower() for i in items}
        sources = ", ".join(sorted({i["source"] for i in items}))
        if saved_name and saved_name in suggested_names:
            lines.append(f"Font '{role}': kept the name suggested from {sources} ({saved_entry.get('name')}).")
        elif saved_entry.get("file"):
            lines.append(f"Font '{role}': a file was uploaded instead of a suggested name from {sources}.")

    if website.get("style_notes"):
        lines.append(f"Website tone notes: {website['style_notes']}")

    return lines
