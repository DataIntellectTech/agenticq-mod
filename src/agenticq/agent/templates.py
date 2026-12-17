"""The roles' prompts, as templates: markdown files in prompts/ with {{name}} and {{a.b}} filled from
the turn's context. Strict: a name the context doesn't have is an error, never a blank - a prompt
that silently lost its limits or its primer would look fine and answer worse.

A value that is a dict or list is written as JSON; None as "none".
"""

from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

DIR = Path(__file__).parent / "prompts"
FIELD = re.compile(r"\{\{\s*([A-Za-z_][\w.]*)\s*\}\}")


class TemplateError(Exception):
    pass


@lru_cache(maxsize=None)
def load(name: str) -> str:
    p = DIR / f"{name}.md"
    if not p.is_file():
        raise TemplateError(f"no prompt template {name}")
    return p.read_text()


def lookup(ctx: dict, path: str) -> Any:
    v: Any = ctx
    for part in path.split("."):
        if not isinstance(v, dict) or part not in v:
            raise TemplateError(f"the prompt needs {{{{{path}}}}}, which this turn has no value for")
        v = v[part]
    return v


def text(v: Any) -> str:
    if v is None:
        return "none"
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (dict, list)):
        return json.dumps(v, default=str, indent=1)
    return str(v)


def render(template: str, ctx: dict) -> str:
    return FIELD.sub(lambda m: text(lookup(ctx, m.group(1))), template)


def prompt(name: str, ctx: dict) -> str:
    return render(load(name), ctx)


def fields(template: str) -> set[str]:
    return set(FIELD.findall(template))
