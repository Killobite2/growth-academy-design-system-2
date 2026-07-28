"""
Declarative registry so a new template (one function + one decorator) is
automatically renderable from both the CLI and the web app's dynamic form,
without hand-writing an argparse subcommand or an HTML form per template.
"""

from dataclasses import dataclass, field
from typing import Any, Callable, List


@dataclass
class Param:
    name: str
    kind: str  # "text" | "textarea" | "lines" | "color" | "photo" | "bool" | "json"
    label: str
    required: bool = True
    default: Any = None
    help: str = ""


@dataclass
class TemplateSpec:
    key: str
    label: str
    func: Callable
    params: List[Param] = field(default_factory=list)
    description: str = ""


_REGISTRY = {}


def template(key, label, params, description=""):
    def decorator(func):
        _REGISTRY[key] = TemplateSpec(key=key, label=label, func=func, params=params, description=description)
        return func
    return decorator


def all_templates():
    return dict(_REGISTRY)


def get(key):
    return _REGISTRY[key]
