# The Growth Academy — Design System

A code-based design system for Chris Lapa / The Growth Academy's social content:
brand tokens (colors, fonts, logo) + reusable templates for the content formats
already in rotation, runnable from the command line, Claude Code, or any Python
environment.

## Structure

```
tokens/           Brand colors (CSS + JSON) and typography rules
assets/
  fonts/          Anton (headlines) + Poppins family (body/UI), bundled so
                  designs render identically anywhere this repo is cloned
  logo/           The real transparent-PNG logo — always use this file,
                  never recreate the logo with type
  photos/         Drop source photos here (not tracked by git — see .gitignore)
src/
  design_system.py   Core primitives: paper texture, photo scrim, glitch
                      effect, logo compositing, text layout helpers
  templates.py       One function per content format (see below)
  generate.py        CLI — generate designs without writing Python
examples/output/  Sample renders (git-ignored except a few reference shots)
```

## Setup

```bash
pip install -r requirements.txt
```

## Templates currently available

| Template | Function | What it's for |
|---|---|---|
| Myth-bust quote poster | `myth_bust_poster()` | Vintage-quote-poster-style myth-busting series (strikethrough correction gimmick) |
| Podcast-style thumbnail | `podcast_thumbnail()` | Talking-head video thumbnails, bold headline + tag pill + logo |
| Quote card | `quote_card()` | Tweet-style card over event/BTS photos |

Each is documented with a usage example at the top of `src/templates.py`.

## Usage

### From the command line
```bash
cd src
python generate.py myth-bust \
  --photo ../assets/photos/chris_solo.jpg \
  --setup "YOUR WEBSITE" "IS A" \
  --struck BROCHURE \
  --correction "SALES" "TOOL" \
  --attribution "Chris Lapa, NDIS Marketing Consultant" \
  --out ../examples/output/myth_bust_new.jpg
```

Run `python generate.py --help` and `python generate.py <template> --help` for
every option.

### From Claude Code
Point Claude Code at this repo and ask it to generate a design — it can read
`src/templates.py` for the available functions/parameters, or call
`src/generate.py` directly as a CLI. Because the brand tokens, fonts, and logo
are all bundled in the repo, output stays on-brand without needing to re-paste
brand context into a fresh chat.

### As a Python library
```python
import sys; sys.path.insert(0, "src")
import templates as t

t.podcast_thumbnail(
    photo_path="assets/photos/chris_solo.jpg",
    tag_text="AI FOR NDIS BUSINESS",
    headline_lines=[("HOW AI FINDS", (255,255,255)), ("CONTENT IDEAS", (255,90,90))],
    subtext="in less than 5 minutes a day",
    out_path="examples/output/thumb.jpg",
)
```

## Adding a new template
1. Add a function to `src/templates.py` using the primitives in `design_system.py`
   (don't duplicate color/font/logo logic — pull from tokens).
2. Add a subcommand to `src/generate.py` if it should be CLI-runnable.
3. Drop a sample render in `examples/output/` and note it here.
4. Commit — this repo is the single source of truth for brand visuals, so
   keeping it updated means every future session (chat or Claude Code) works
   from the same on-brand baseline instead of rebuilding context from scratch.

## Brand rules (see `tokens/typography.md` for full detail)
- Logo: always use `assets/logo/growth-academy-logo.png` as-is. Never
  recreate it with type.
- Anton (all caps) for punch headlines only; Poppins for everything else.
- Coral marks the one most important word/phrase per design — don't overuse.
- Photos should stay "raw"/authentic rather than over-polished — this
  matches both the brand's existing style and 2026 platform trends favoring
  unpolished, human content over high production value.
