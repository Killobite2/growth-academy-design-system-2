"""
Client-agnostic template functions. Each renders one on-brand design and
saves it to `out_path`. All templates take a `design_system.Brand` instance
as their first argument and are 1080x1350 (IG portrait 4:5) unless noted.

Adding a new template:
  1. Create templates/<name>.py with a function taking `brand` as the first
     parameter, decorated with @template(key=..., label=..., params=[...]).
  2. Add an import for it below — that's it. The CLI and the web app both
     read the registry and pick it up automatically.
"""

from . import myth_bust_poster  # noqa: F401
from . import podcast_thumbnail  # noqa: F401
from . import quote_card  # noqa: F401
from . import inbox_hook_post  # noqa: F401
from . import brand_summary  # noqa: F401

from .registry import all_templates, get, template, Param, TemplateSpec

__all__ = ["all_templates", "get", "template", "Param", "TemplateSpec"]
