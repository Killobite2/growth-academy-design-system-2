# Client Design System Generator

A code-based design system that stores and evolves a design system **per
client**, so on-brand advertisement creatives (posters, thumbnails, quote
cards, and more) can be generated faster and more consistently. No AI image
generation — templates composite each client's real logo, fonts, and colors
onto pre-built Pillow layouts, so output is pixel-consistent and always
reuses the actual uploaded assets.

Runnable from a local web UI, the command line, or Claude Code.

## Structure

```
clients/<slug>/
  tokens/
    colors.json       Brand color palette
    typography.md      Free-text sizing/role notes
  assets/
    logo/               Uploaded logo file(s) + primary.txt (which one is active)
    fonts/              Uploaded font files + manifest.json (role -> file, or name+fallback)
    photos/             Real content photos fed into templates (git-ignored)
    samples/            Dropped reference creatives + manifest.json (notes, for the learning loop)
  outputs/               Generated renders (git-ignored)
  guidelines.md          Brand voice/tone, free-text rules, reference ideas
  LEARNINGS.md            Accumulated notes on this client's brand (see "Learning loop" below)

design_system/            Client-agnostic core
  brand.py                 Brand class — loads a client's colors/fonts/logo
  render.py                 Pure rendering helpers (paper texture, scrim, glitch, text layout)
  default_fonts/            Fallback font set used when a client hasn't uploaded fonts

templates/                 Client-agnostic template functions — one file per template
  registry.py               @template decorator + Param/TemplateSpec — drives the CLI
                             and the web app's forms automatically

app/                        Flask web UI (python run.py)
generate.py                 CLI (python generate.py --client <slug> <template> ...)
```

Every template function takes a `Brand` instance as its first argument and
pulls colors/fonts/logo from it — the same layout code renders any client.

## Setup

```bash
pip install -r requirements.txt
```

## Running the web app

```bash
python run.py
```

Then open http://127.0.0.1:5000. From there:
- **Clients** (`/`) — list existing clients, create a new one.
- **Brand setup** (`/clients/<slug>/brand`) — colors, logo upload (with a
  "set primary" toggle if you upload more than one version), fonts (upload a
  file per role, or type a name + fallback if you don't have a file yet —
  see "Fonts without a file" below), guidelines free text. `LEARNINGS.md` is
  shown read-only here; see "Learning loop" below for how it actually gets
  updated.
- **Samples** (`/clients/<slug>/samples`) — drag-and-drop past ads,
  screenshots, or reference creatives, each with a short note on why it
  matters. This just stores the drop — it doesn't call any AI.
- **Generate** (`/clients/<slug>/generate`) — pick a template, fill in the
  form (built automatically from the template's declared parameters), get a
  preview and a download link.

## Usage from the command line

```bash
python generate.py --client growth-academy myth-bust \
  --photo-path clients/growth-academy/assets/photos/chris_solo.jpg \
  --setup-lines "YOUR WEBSITE" "IS A" \
  --struck-word BROCHURE \
  --correction-lines "SALES" "TOOL" \
  --attribution "Chris Lapa, NDIS Marketing Consultant" \
  --out clients/growth-academy/outputs/myth_bust_new.jpg
```

Run `python generate.py --help` and `python generate.py <template> --help`
for every option — flags are generated automatically from each template's
declared parameters (`--param-name`, underscores become dashes).

### As a Python library

```python
from design_system import Brand
from templates.podcast_thumbnail import podcast_thumbnail

podcast_thumbnail(
    brand=Brand.load("growth-academy"),
    photo_path="clients/growth-academy/assets/photos/chris_solo.jpg",
    tag_text="AI FOR NDIS BUSINESS",
    headline_lines=["HOW AI FINDS", "CONTENT IDEAS"],
    subtext="in less than 5 minutes a day",
    out_path="clients/growth-academy/outputs/thumb.jpg",
)
```

### From Claude Code

Point Claude Code at this repo and ask it to generate a design for a given
client — it can read `templates/` for the available functions/parameters, or
call `generate.py` directly as a CLI. Because each client's tokens, fonts,
and logo are bundled under `clients/<slug>/`, output stays on-brand without
re-pasting brand context into a fresh chat.

## Adding a new client

Either use the web UI (`/clients/new`), or scaffold manually:
```
clients/<slug>/tokens/colors.json         # starter palette
clients/<slug>/assets/{logo,fonts,photos,samples}/
clients/<slug>/guidelines.md
clients/<slug>/LEARNINGS.md
```
A brand-new client with no logo/fonts uploaded yet can still render any
template that doesn't call `brand.paste_logo()` (e.g. quote cards). Templates
that do need a logo raise a clear error until one is uploaded.

### Fonts without a file
Pillow can only rasterize an actual font file — it can't resolve a font by
name alone. If you record a font as "name + fallback" (no file uploaded),
`Brand.font()` renders through a bundled default font for that role until a
real file is uploaded; the typed name is kept as metadata only.

## Adding a new template

1. Create `templates/<name>.py` with a function whose first parameter is
   `brand`, decorated with `@template(key=..., label=..., params=[...])`
   (see any existing file in `templates/` for the pattern).
2. Add one import line for it in `templates/__init__.py`.

That's it — the CLI subcommand and the web app's generation form both appear
automatically, driven by the `params` you declared.

## Learning loop

Dropping in a new sample or note via the web UI's Samples page only *stores*
it — the app itself never calls an LLM. To turn accumulated samples/ideas
into updated brand learnings, work with Claude Code interactively: drop the
material in, then ask something like "update learnings for growth-academy."
Claude reads what's in `assets/samples/` (and any new guidelines/ideas) and
edits that client's `LEARNINGS.md` by hand. Future generations for that
client should draw on the full `guidelines.md` + `LEARNINGS.md`, not just
whatever's typed into a single session.

## Brand rules

Each client's rules live in its own `clients/<slug>/guidelines.md` — logo
usage, typography pairing, color usage, photography style, and reference
ideas. See `clients/growth-academy/guidelines.md` for an example.
