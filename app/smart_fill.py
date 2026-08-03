"""
AI-assisted copy suggestions for the generate form.

Given a short creative brief, asks Claude to fill in a template's copy-bearing
fields (not photo/bool/color — those stay user-controlled), grounded in the
client's guidelines.md, LEARNINGS.md, and recent past projects for that same
template. Works generically off any TemplateSpec's declared Param list, so a
new template needs zero changes here to support smart-fill.

Never renders an image — callers get back form-ready string values to
pre-fill the existing generate form for review before the user hits Generate.

Provider split: the actual creative work (copy/idea generation in
suggest_copy/suggest_template_and_copy/suggest_ideas) and the two functions
needing native PDF/image understanding (extract_brand_info, summarize_sample)
stay on Anthropic. summarize_website_findings is pure text classification
(mapping scraped hex codes/font names onto existing brand roles) with no
creative judgment involved, so it runs on Groq's free tier instead — see
_create_groq_message.
"""

import base64
import io
import json
import os

import anthropic
import docx
import groq

import templates as t
from app import storage
from design_system.brand import DEFAULT_TOKENS, FONT_ROLES

MODEL = os.environ.get("ANTHROPIC_SMART_FILL_MODEL", "claude-opus-4-8")
GROQ_MODEL = os.environ.get("GROQ_SMART_FILL_MODEL", "llama-3.3-70b-versatile")
HISTORY_EXAMPLES_LIMIT = 5
AI_FILLABLE_KINDS = {"text", "textarea", "lines", "json"}
GUIDELINES_PDF_MAX_BYTES = 15 * 1024 * 1024  # keep base64 payload well under Anthropic's 32MB request cap
COLOR_FIELDS = tuple(DEFAULT_TOKENS.keys())


class SmartFillError(Exception):
    """Message is safe to show directly in the form's error slot."""


def fillable_params(spec):
    return [p for p in spec.params if p.kind in AI_FILLABLE_KINDS]


def _param_schema(param):
    if param.kind == "lines":
        schema = {"type": "array", "items": {"type": "string"}}
    elif param.kind == "json":
        schema = {"type": ["array", "object"]}
    else:  # text, textarea
        schema = {"type": "string"}
    schema["description"] = param.help or param.label
    return schema


def _build_tool(spec, name="suggest_copy"):
    fillable = fillable_params(spec)
    return {
        "name": name,
        "description": f"Return copy suggestions for the '{spec.label}' template.",
        "input_schema": {
            "type": "object",
            "properties": {p.name: _param_schema(p) for p in fillable},
            "required": [p.name for p in fillable if p.required],
        },
    }


def _format_example(entry):
    lines = [f"- template: {entry['template_key']}"]
    for k, v in entry.get("copy_values", {}).items():
        lines.append(f"  {k}: {json.dumps(v)}")
    return "\n".join(lines)


def _brand_context(slug):
    guidelines = storage.read_text(storage.guidelines_path(slug)) or "(none recorded)"
    learnings = storage.read_text(storage.learnings_path(slug)) or "(none recorded)"
    return guidelines, learnings


def _build_system_prompt(slug, spec, examples):
    fillable = fillable_params(spec)
    field_docs = "\n".join(
        f"- {p.name} ({p.kind}): {p.label}. {p.help}".rstrip() for p in fillable
    )
    guidelines, learnings = _brand_context(slug)
    examples_block = "\n\n".join(_format_example(e) for e in examples) or "(no past projects yet)"
    return f"""You are a copywriting assistant for the client '{slug}'s marketing creative generator.

Brand guidelines:
{guidelines}

Learnings from past work:
{learnings}

You are filling in copy for the "{spec.label}" template ({spec.description}).
Return values ONLY for these fields, matching their shape exactly:
{field_docs}

Recent past projects for this template, for style grounding:
{examples_block}

Call the suggest_copy tool with your suggestions. Do not attempt to fill photo,
color, or boolean fields — they are not part of this tool's schema and stay
user-controlled. Keep copy on-brand and consistent with the guidelines/examples above."""


def _format_constraints(constraints):
    if not constraints:
        return ""
    lines = []
    if constraints.get("headline"):
        lines.append(
            f"- Headline (use verbatim in the closest matching field, e.g. a headline/hook field — "
            f"split across lines if that field expects multiple lines): {constraints['headline']}"
        )
    if constraints.get("sub_headline"):
        lines.append(
            f"- Sub-headline (use verbatim in the closest matching field, e.g. subtext/subhead): "
            f"{constraints['sub_headline']}"
        )
    if constraints.get("cta"):
        lines.append(
            f"- Call to action (use verbatim in the closest matching field, e.g. cta_text, if the "
            f"chosen template has one): {constraints['cta']}"
        )
    if constraints.get("tone"):
        lines.append(f"- Tone to match: {constraints['tone']}")
    if constraints.get("avoid_words"):
        lines.append(f"- Do not use these words/phrases anywhere in the copy: {', '.join(constraints['avoid_words'])}")
    if not lines:
        return ""
    return "\nUser-specified constraints for this creative (these take priority over the brief below):\n" + "\n".join(lines) + "\n"


def _build_router_system_prompt(slug, specs, constraints=None):
    guidelines, learnings = _brand_context(slug)
    catalog = "\n".join(f"- {s.key}: {s.label} — {s.description}" for s in specs)
    return f"""You are a creative-direction assistant for the client '{slug}'.

Brand guidelines:
{guidelines}

Learnings from past work:
{learnings}

Available templates:
{catalog}
{_format_constraints(constraints)}
Given the user's creative brief, pick the single best-fitting template and call
its matching tool with copy suggestions for that template's fields. Call exactly
one tool — the one whose name matches your chosen template's key. Do not attempt
to fill photo, color, or boolean fields; they stay user-controlled."""


def _coerce_to_form_values(spec, raw):
    """Map each fillable param's JSON value to the string the form field expects."""
    values = {}
    for p in fillable_params(spec):
        if p.name not in raw:
            continue
        v = raw[p.name]
        if p.kind == "lines":
            values[p.name] = "\n".join(str(x) for x in v) if isinstance(v, list) else str(v)
        elif p.kind == "json":
            values[p.name] = json.dumps(v, indent=2)
        else:
            values[p.name] = str(v)
    return values


def _create_message(**kwargs):
    """Shared Anthropic call + error mapping used by both suggest_copy and
    suggest_template_and_copy."""
    try:
        client = anthropic.Anthropic()
        return client.messages.create(model=MODEL, max_tokens=2048, **kwargs)
    except anthropic.AuthenticationError:
        raise SmartFillError("Smart-fill isn't configured: missing or invalid ANTHROPIC_API_KEY.")
    except anthropic.RateLimitError:
        raise SmartFillError("Smart-fill is rate-limited right now — try again shortly.")
    except anthropic.APIConnectionError:
        raise SmartFillError("Couldn't reach the Anthropic API — check your network connection.")
    except anthropic.APIStatusError as e:
        raise SmartFillError(f"Smart-fill request failed: {e.message}")


def _create_groq_message(system, tool, user_content):
    """Groq call + error mapping for summarize_website_findings -- OpenAI-style
    chat completions (system/user messages, tools wrapped in {"type": "function"},
    arguments returned as a JSON string) rather than Anthropic's shape."""
    try:
        client = groq.Groq()
        response = client.chat.completions.create(
            model=GROQ_MODEL,
            max_tokens=1024,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user_content},
            ],
            tools=[{"type": "function", "function": tool}],
            tool_choice={"type": "function", "function": {"name": tool["name"]}},
        )
    except groq.AuthenticationError:
        raise SmartFillError("Smart-fill isn't configured: missing or invalid GROQ_API_KEY.")
    except groq.RateLimitError:
        raise SmartFillError("Smart-fill is rate-limited right now — try again shortly.")
    except groq.APIConnectionError:
        raise SmartFillError("Couldn't reach the Groq API — check your network connection.")
    except groq.APIStatusError as e:
        raise SmartFillError(f"Smart-fill request failed: {e.message}")

    tool_calls = response.choices[0].message.tool_calls
    if not tool_calls:
        return None
    return json.loads(tool_calls[0].function.arguments)


def suggest_copy(slug, spec, brief):
    if not brief or not brief.strip():
        raise SmartFillError("Enter a creative brief first.")

    fillable = fillable_params(spec)
    if not fillable:
        return {}

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SmartFillError("Smart-fill isn't configured: missing or invalid ANTHROPIC_API_KEY.")

    examples = storage.list_project_history(slug, template_key=spec.key)[:HISTORY_EXAMPLES_LIMIT]
    system = _build_system_prompt(slug, spec, examples)
    tool = _build_tool(spec)

    response = _create_message(
        system=system,
        tools=[tool],
        tool_choice={"type": "tool", "name": "suggest_copy"},
        messages=[{"role": "user", "content": brief}],
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise SmartFillError("Smart-fill didn't return structured suggestions — try rephrasing the brief.")

    return _coerce_to_form_values(spec, tool_use.input)


def suggest_template_and_copy(slug, brief, constraints=None):
    """Picks the best-fitting template for a free-form brief and drafts its copy.

    `constraints` is an optional {headline, sub_headline, cta, tone, avoid_words}
    dict of user-specified overrides (only non-empty keys expected) that take
    priority over the brief's phrasing. If brief is empty but constraints has
    content, a fallback brief is synthesized from it rather than requiring the
    free-form box to be filled in too.

    Returns (template_key, values_dict) — values_dict is form-ready, same shape
    suggest_copy() returns, safe to drop straight into generate_form.html's `values`.
    """
    if not brief or not brief.strip():
        fallback_parts = [(constraints or {}).get(k, "") for k in ("headline", "sub_headline", "cta")]
        fallback = ", ".join(p for p in fallback_parts if p)
        if fallback:
            brief = fallback
        else:
            raise SmartFillError("Describe what you need first.")

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SmartFillError("Smart-fill isn't configured: missing or invalid ANTHROPIC_API_KEY.")

    specs = sorted(t.all_templates().values(), key=lambda s: s.key)
    tools = [_build_tool(spec, name=spec.key) for spec in specs]
    tool_names = {tool["name"] for tool in tools}
    system = _build_router_system_prompt(slug, specs, constraints)

    response = _create_message(
        system=system,
        tools=tools,
        tool_choice={"type": "any"},
        messages=[{"role": "user", "content": brief}],
    )

    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None or tool_use.name not in tool_names:
        raise SmartFillError("Couldn't match your brief to a format — try adding detail, or pick one directly below.")

    spec = t.get(tool_use.name)
    return spec.key, _coerce_to_form_values(spec, tool_use.input)


IDEA_COUNT = 3


def _build_ideas_system_prompt(slug, specs, prior_picks):
    guidelines, learnings = _brand_context(slug)
    catalog = "\n".join(f"- {s.key}: {s.label} — {s.description}" for s in specs)
    prior_block = (
        "\n".join(f"- [{key}] {summary}" for key, summary in prior_picks)
        if prior_picks else "(none yet)"
    )
    return f"""You are a creative-direction assistant for the client '{slug}'.

Brand guidelines:
{guidelines}

Learnings from past work:
{learnings}

Available templates:
{catalog}

Already suggested this session:
{prior_block}

Propose ONE new, concrete creative concept for this client, grounded in the guidelines/learnings
above — pick the single best-fitting template and call its matching tool with copy suggestions for
that template's fields. Call exactly one tool — the one whose name matches your chosen template's
key. Make it genuinely different from what's already been suggested this session: a new template,
a new angle, or both — don't repeat the same idea with slightly reworded copy. Do not attempt to
fill photo, color, or boolean fields; they stay user-controlled."""


def suggest_ideas(slug, count=IDEA_COUNT):
    """No user brief — proposes `count` new creative concepts unprompted, each
    grounded in guidelines + LEARNINGS.md + recent project history and paired
    with a template pick + drafted copy for that template. Returns a list of
    (template_key, values_dict) tuples — same values_dict shape suggest_copy()
    returns, safe to drop straight into generate_form.html's `values` via
    generate.suggest_ideas_use.

    Implemented as `count` separate single-tool-call requests (each recapping
    prior picks to encourage variety) rather than one batched call, so it
    reuses _build_tool/_create_message exactly as suggest_template_and_copy
    does — the tradeoff is `count` sequential API calls instead of one."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SmartFillError("Smart-fill isn't configured: missing or invalid ANTHROPIC_API_KEY.")

    specs = sorted(t.all_templates().values(), key=lambda s: s.key)
    tools = [_build_tool(spec, name=spec.key) for spec in specs]
    tool_names = {tool["name"] for tool in tools}

    results = []
    prior_picks = []
    for _ in range(count):
        system = _build_ideas_system_prompt(slug, specs, prior_picks)
        response = _create_message(
            system=system,
            tools=tools,
            tool_choice={"type": "any"},
            messages=[{"role": "user", "content": "Propose one new creative concept for this client."}],
        )
        tool_use = next((b for b in response.content if b.type == "tool_use"), None)
        if tool_use is None or tool_use.name not in tool_names:
            continue
        spec = t.get(tool_use.name)
        values = _coerce_to_form_values(spec, tool_use.input)
        results.append((spec.key, values))
        summary = ", ".join(f"{k}: {v}" for k, v in list(values.items())[:2])
        prior_picks.append((spec.key, summary))

    if not results:
        raise SmartFillError("Couldn't come up with ideas right now — try again shortly.")
    return results


def _build_extraction_tool():
    return {
        "name": "extract_brand_info",
        "description": "Return brand guidelines, creative concepts, and logo/color/font findings from the document.",
        "input_schema": {
            "type": "object",
            "properties": {
                "guidelines_draft": {
                    "type": "string",
                    "description": "Brand voice/tone/rules text, written in the same style as an existing "
                                   "guidelines.md — prose/markdown.",
                },
                "concepts": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Each item is a short, self-contained creative brief string for ONE concrete "
                                   "creative/campaign idea described in the document (same shape a user would "
                                   "type into the 'What do you need?' brief box). Omit or leave empty if the "
                                   "document contains only abstract brand voice/guidelines with no concrete ideas.",
                },
                "logo_desc": {
                    "type": "string",
                    "description": "Short description of the logo if shown/described (style, colors, shape). "
                                   "Empty string if not found.",
                },
                "colors": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "hex": {"type": "string", "description": "e.g. #D8442D"},
                            "label": {"type": "string", "description": "what this color is called/used for"},
                            "suggested_role": {"type": ["string", "null"], "enum": list(COLOR_FIELDS) + [None]},
                        },
                        "required": ["hex"],
                    },
                    "description": "Only colors actually mentioned or shown in the document — do not invent any.",
                },
                "fonts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "suggested_role": {"type": ["string", "null"], "enum": list(FONT_ROLES) + [None]},
                        },
                        "required": ["name"],
                    },
                    "description": "Only font/typeface names actually mentioned in the document — do not invent any.",
                },
            },
            "required": ["guidelines_draft"],
        },
    }


def _extraction_system_prompt(slug):
    guidelines, learnings = _brand_context(slug)
    color_roles = ", ".join(COLOR_FIELDS)
    font_roles = ", ".join(FONT_ROLES)
    return f"""You are a brand-strategy assistant for the client '{slug}'.

Existing brand guidelines (may be sparse or a placeholder — you are refining/extending this):
{guidelines}

Learnings from past work:
{learnings}

You will be given brand material (a brand deck, style guide, or campaign brief). Read it and call the
extract_brand_info tool with:
- guidelines_draft: brand voice/tone/messaging rules as prose/markdown, merging with what's already
  recorded above where sensible.
- concepts: a short list of concrete creative/campaign ideas explicitly described in the document, each
  phrased as a standalone brief. Empty list if the document is guidelines-only.
- logo_desc: a short description of the logo if one is shown or described; empty string if not found.
- colors: any specific colors mentioned or shown (hex codes, named swatches, or clearly described colors),
  each with a suggested_role guess from exactly these existing roles: {color_roles} (or null if unclear).
  Do not invent colors that aren't actually in the document.
- fonts: any specific font/typeface names mentioned, each with a suggested_role guess from exactly these
  existing roles: {font_roles} (or null if unclear). Do not invent fonts that aren't actually in the document."""


def _run_extraction_tool_call(slug, content_blocks):
    tool = _build_extraction_tool()
    response = _create_message(
        system=_extraction_system_prompt(slug),
        tools=[tool],
        tool_choice={"type": "tool", "name": "extract_brand_info"},
        messages=[{"role": "user", "content": content_blocks}],
    )
    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise SmartFillError("Couldn't read that document — try a different file or check it isn't corrupted/encrypted.")

    draft = (tool_use.input.get("guidelines_draft") or "").strip()
    if not draft:
        raise SmartFillError("Didn't find any brand content in that document.")
    concepts = [c.strip() for c in tool_use.input.get("concepts") or [] if isinstance(c, str) and c.strip()]
    colors = [c for c in tool_use.input.get("colors") or [] if isinstance(c, dict) and c.get("hex")]
    fonts = [f for f in tool_use.input.get("fonts") or [] if isinstance(f, dict) and f.get("name")]
    logo_desc = (tool_use.input.get("logo_desc") or "").strip()
    return {
        "guidelines_draft": draft,
        "concepts": concepts,
        "logo_desc": logo_desc,
        "colors": colors,
        "fonts": fonts,
    }


def _extract_from_pdf_bytes(slug, pdf_bytes):
    if not pdf_bytes:
        raise SmartFillError("No PDF content received.")
    data = base64.standard_b64encode(pdf_bytes).decode("utf-8")
    content = [
        {"type": "document", "source": {"type": "base64", "media_type": "application/pdf", "data": data}},
        {"type": "text", "text": "Extract brand guidelines, creative concepts, and logo/color/font findings "
                                  "from this document."},
    ]
    return _run_extraction_tool_call(slug, content)


def _extract_from_text(slug, text, source_label):
    if not text or not text.strip():
        raise SmartFillError(f"No readable text found in the {source_label}.")
    content = [
        {"type": "text", "text": f"Extract brand guidelines, creative concepts, and logo/color/font findings "
                                  f"from this {source_label}:\n\n{text}"},
    ]
    return _run_extraction_tool_call(slug, content)


def _text_from_docx(file_bytes):
    document = docx.Document(io.BytesIO(file_bytes))
    parts = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip():
                    parts.append(cell.text.strip())
    return "\n".join(parts)


def extract_brand_info(slug, file_storage=None, pasted_text=None):
    """Reads brand material from an uploaded PDF/TXT/DOCX file or pasted text
    and returns {guidelines_draft, concepts, logo_desc, colors, fonts}.
    concepts/colors/fonts are normally empty when the source has none — that's
    expected, not an error. file_storage wins if both are given."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SmartFillError("Smart-fill isn't configured: missing or invalid ANTHROPIC_API_KEY.")

    if file_storage is not None and file_storage.filename:
        filename = file_storage.filename.lower()
        data = file_storage.read()
        if not data:
            raise SmartFillError("That file appears to be empty.")
        if len(data) > GUIDELINES_PDF_MAX_BYTES:
            raise SmartFillError("File is too large (max 15MB) — try a smaller or text-only export.")

        if filename.endswith(".pdf"):
            return _extract_from_pdf_bytes(slug, data)
        if filename.endswith(".docx"):
            return _extract_from_text(slug, _text_from_docx(data), "docx upload")
        if filename.endswith(".txt"):
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                text = data.decode("latin-1")
            return _extract_from_text(slug, text, "txt upload")
        raise SmartFillError("Unsupported file type — use PDF, TXT, or DOCX.")

    if pasted_text and pasted_text.strip():
        return _extract_from_text(slug, pasted_text.strip(), "pasted text")

    raise SmartFillError("Upload a file or paste some text first.")


def summarize_website_findings(slug, *, candidate_colors, candidate_fonts, page_text):
    """Maps raw scraped colors/fonts onto the existing brand roles and drafts a
    short tone/style summary from visible page text. Returns
    {"colors": [...], "fonts": [...], "style_notes": str}. Raises SmartFillError
    on API failure — callers (website_scan.py) should degrade gracefully rather
    than fail the whole scan just because the AI role-mapping step failed.

    Runs on Groq (free tier) rather than Anthropic -- this is plain text
    classification (map a hex code / font name onto an existing role), not
    creative work, so it doesn't need the model tier the rest of this module
    reserves for actual copy/idea generation."""
    if not os.environ.get("GROQ_API_KEY"):
        raise SmartFillError("Smart-fill isn't configured: missing or invalid GROQ_API_KEY.")

    color_roles = ", ".join(COLOR_FIELDS)
    font_roles = ", ".join(FONT_ROLES)
    system = f"""You are a brand-strategy assistant for the client '{slug}'.

You are given colors and font names scraped from a website's CSS, plus some visible page text.
Map each color/font onto a suggested_role guess from exactly these existing roles:
Colors: {color_roles}
Fonts: {font_roles}
(use null if unclear). Also write a short 1-2 sentence style_notes summary of the site's tone/voice
based on the page text. Call the summarize_findings tool with your results."""

    tool = {
        "name": "summarize_findings",
        "description": "Return role-mapped colors/fonts and a tone summary.",
        "parameters": {
            "type": "object",
            "properties": {
                "colors": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "hex": {"type": "string"},
                            "suggested_role": {"type": ["string", "null"], "enum": list(COLOR_FIELDS) + [None]},
                        },
                        "required": ["hex"],
                    },
                },
                "fonts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "suggested_role": {"type": ["string", "null"], "enum": list(FONT_ROLES) + [None]},
                        },
                        "required": ["name"],
                    },
                },
                "style_notes": {"type": "string"},
            },
            "required": [],
        },
    }

    user_content = (
        f"Candidate colors: {json.dumps(candidate_colors)}\n"
        f"Candidate fonts: {json.dumps(candidate_fonts)}\n"
        f"Page text sample: {page_text[:2000]}"
    )
    args = _create_groq_message(system, tool, user_content)
    if args is None:
        return {"colors": [], "fonts": [], "style_notes": ""}
    return {
        "colors": args.get("colors") or [],
        "fonts": args.get("fonts") or [],
        "style_notes": (args.get("style_notes") or "").strip(),
    }


def summarize_sample(slug, image_bytes, media_type, note, kind="inspiration"):
    """Looks at a dropped reference image (Samples tab) and drafts a short
    'style takeaway' for the user to review/edit before it's saved — callers
    should never write it to LEARNINGS.md unconfirmed. Raises SmartFillError on
    API failure; callers (samples.py) should degrade gracefully — the sample
    itself must still save even if this fails.

    kind="inspiration": someone else's work saved as a reference — extract
    transferable STYLE technique only (layout, type treatment, color/contrast,
    motifs), never the actual wording/content, and frame it as subordinate to
    brand guidelines.
    kind="past_creative": the client's OWN previously-published work — real
    precedent, so voice/phrasing patterns are fair game to note too, not just
    layout. Current guidelines still win if they've since evolved.

    Returns {"style_takeaway": str, "suggested_colors": [...], "suggested_fonts": [...]}
    — the latter two are usually empty and, like style_takeaway, are drafts a
    human reviews (via the brand-edit page's suggestion chips) before anything
    is written to tokens/colors.json or the font manifest."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SmartFillError("Smart-fill isn't configured: missing or invalid ANTHROPIC_API_KEY.")

    guidelines, learnings = _brand_context(slug)
    if kind == "past_creative":
        source_desc = (
            "You are shown one of the client's OWN previously-published creatives (a real example of "
            "their actual voice/style already used), plus an optional note on why it was saved."
        )
        extraction_rule = (
            "Identify 1-3 sentences of transferable pattern worth reinforcing for future creatives: "
            "layout structure, typography treatment, color/contrast, visual motifs, AND voice/phrasing "
            "patterns (e.g. tone, sentence rhythm, how CTAs are phrased) — since this is the client's own "
            "validated work, not third-party content. Current brand guidelines still take priority if "
            "they've since evolved beyond what this creative shows."
        )
    else:
        source_desc = (
            "You are shown a reference image the user dropped in as style inspiration (not a client asset "
            "— a screenshot/ad/creative made by someone else), plus an optional note on why they saved it."
        )
        extraction_rule = (
            "Identify 1-3 sentences of transferable STYLE technique only: layout structure, typography "
            "treatment, color/contrast tricks, visual motifs. Do NOT describe or suggest reusing the "
            "image's actual wording, copy, or specific imagery/content — only the technique. This is "
            "inspiration to weigh against the brand guidelines above, not a rule to follow."
        )
    color_roles = ", ".join(COLOR_FIELDS)
    font_roles = ", ".join(FONT_ROLES)
    token_rule = (
        "Only if this image shows a clear, specific, non-speculative color or typography choice worth "
        "flagging for the brand's own tokens — e.g. a dominant accent color used deliberately, or an "
        "obvious display-type treatment — also propose it via suggested_colors/suggested_fonts, each "
        "with a suggested_role guess from exactly these existing roles "
        f"(colors: {color_roles}; fonts: {font_roles}; or null if unclear). Leave both empty by default; "
        "do not invent a color/font that isn't actually visible in the image, and do not suggest one just "
        "because the image has *a* color palette — only when it's a strong, specific signal."
    )
    system = f"""You are a creative-direction assistant for the client '{slug}'.

Brand guidelines (these always take priority — never suggest anything that conflicts with them):
{guidelines}

Learnings from past work:
{learnings}

{source_desc} {extraction_rule} {token_rule} Call the suggest_style_takeaway tool with your answer."""

    data = base64.standard_b64encode(image_bytes).decode("utf-8")
    content = [
        {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}},
        {"type": "text", "text": f"Note from the user on why this matters: {note}" if note else
                                  "No note was given for this one."},
    ]
    tool = {
        "name": "suggest_style_takeaway",
        "description": "Return a short, style-only takeaway from this reference image, plus optional "
                       "brand-token suggestions if the image shows a clear, specific color/typography signal.",
        "input_schema": {
            "type": "object",
            "properties": {
                "style_takeaway": {"type": "string"},
                "suggested_colors": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "hex": {"type": "string", "description": "e.g. #D8442D"},
                            "suggested_role": {"type": ["string", "null"], "enum": list(COLOR_FIELDS) + [None]},
                        },
                        "required": ["hex"],
                    },
                    "description": "Empty by default — only populate for a clear, specific, confident signal.",
                },
                "suggested_fonts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "suggested_role": {"type": ["string", "null"], "enum": list(FONT_ROLES) + [None]},
                        },
                        "required": ["name"],
                    },
                    "description": "Empty by default — only populate for a clear, specific, confident signal.",
                },
            },
            "required": ["style_takeaway"],
        },
    }
    response = _create_message(
        system=system,
        tools=[tool],
        tool_choice={"type": "tool", "name": "suggest_style_takeaway"},
        messages=[{"role": "user", "content": content}],
    )
    tool_use = next((b for b in response.content if b.type == "tool_use"), None)
    if tool_use is None:
        raise SmartFillError("Couldn't read that image — try a different file.")
    suggested_colors = [c for c in tool_use.input.get("suggested_colors") or [] if isinstance(c, dict) and c.get("hex")]
    suggested_fonts = [f for f in tool_use.input.get("suggested_fonts") or [] if isinstance(f, dict) and f.get("name")]
    return {
        "style_takeaway": (tool_use.input.get("style_takeaway") or "").strip(),
        "suggested_colors": suggested_colors,
        "suggested_fonts": suggested_fonts,
    }
