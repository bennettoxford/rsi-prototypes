#!/usr/bin/env python3
"""Scaffold a new prototype using namespaced templates.

Creates:
- prototypes/<kebab-name>/routes.py
- prototypes/<kebab-name>/info.json
- templates/<kebab-name>/index.html

Prompts for a display name and a short description.
Converts display name to kebab-case for folders and snake_case for blueprint.
Checks for existing prototype or template and asks for a different name.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Optional, Tuple

name_help_text = (
    "Enter the name to display (e.g. 'Code navigator', 'ICD10 SNOMED converter')"
)


def to_kebab(s: str) -> str:
    s = s.strip()
    s = re.sub(r"[^A-Za-z0-9]+", " ", s)
    parts = [p for p in re.split(r"\s+", s) if p]
    return "-".join(p.lower() for p in parts)


def to_snake(s: str) -> str:
    s = s.strip()
    s = re.sub(r"[^A-Za-z0-9]+", " ", s)
    parts = [p for p in re.split(r"\s+", s) if p]
    return "_".join(p.lower() for p in parts)


def prompt_display_name(initial: Optional[str] = None) -> str:
    while True:
        if initial is not None:
            display = initial.strip()
            initial = None
        else:
            display = input(f"{name_help_text}: ").strip()

        if not display:
            print("Please enter a non-empty display name.")
            continue

        return display


RESERVED_NAMES = {"static", "api"}


def make_scaffold(
    display_name: str, description: str
) -> Tuple[bool, str, Optional[str]]:
    kebab = to_kebab(display_name)
    snake = to_snake(display_name)

    repo_root = Path(__file__).resolve().parents[1]
    prototypes_dir = repo_root / "prototypes"
    templates_dir = repo_root / "templates"

    proto_target = prototypes_dir / kebab
    template_target = templates_dir / kebab

    # Disallow reserved top-level names that conflict with app routes
    if kebab.lower() in RESERVED_NAMES:
        return False, kebab, "reserved"

    if proto_target.exists() or template_target.exists():
        return False, kebab, "exists"

    proto_target.mkdir(parents=True, exist_ok=True)
    template_target.mkdir(parents=True, exist_ok=True)

    # info.json
    info = {"name": display_name, "description": description}
    with open(proto_target / "info.json", "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)

    # routes.py
    routes_py = f"""from flask import Blueprint, render_template

bp = Blueprint("{snake}", __name__)


@bp.route("/")
def index():
    return render_template("{kebab}/index.html", title="{display_name}")
"""
    with open(proto_target / "routes.py", "w", encoding="utf-8") as f:
        f.write(routes_py)

    # template
    html = f"""<!doctype html>
<html lang=\"en\">
  <head>
    <meta charset=\"utf-8\" />
    <meta name=\"viewport\" content=\"width=device-width,initial-scale=1\" />
    <link rel="stylesheet" href="/static/prototype-banner.css" />
    <title>{display_name}</title>
  </head>
  <body>
    <div id="prototype-banner" data-collapsible="true"></div>
    <div class="prototype-content">
      <h1>{display_name}</h1>
      <p>{description}</p>
      <p><em>Placeholder index.html for the prototype.</em></p>
    </div>
    <script src="/static/prototype-banner.js"></script>
    <script type="text/javascript">
      console.log("Replace this with your prototype's JavaScript. This file is served from templates/{kebab}/index.html");
    </script>
  </body>
</html>
"""
    with open(template_target / "index.html", "w", encoding="utf-8") as f:
        f.write(html)

    return True, kebab, None


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(
        description="Scaffold a new prototype. Prompts for name and description if not provided."
    )
    parser.add_argument("--name", help=name_help_text)
    parser.add_argument("--description", help="Short description")
    args = parser.parse_args()

    if args.name:
        display = args.name.strip()
    else:
        display = prompt_display_name()

    if args.description:
        desc = args.description
    else:
        desc = input("Enter a short description: ").strip()

    while True:
        ok, kebab, reason = make_scaffold(display, desc)
        if ok:
            print(f"Scaffolded prototype '{display}' as '{kebab}'")
            print("Run the app and visit the new prototype's URL to verify.")
            break
        else:
            if reason == "reserved":
                print(
                    f"The name '{kebab}' is reserved and cannot be used. Please choose a different display name."
                )
            elif reason == "exists":
                print(f"A prototype or template named '{kebab}' already exists.")
            else:
                print(
                    f"Could not create prototype with name '{kebab}'. Please choose a different name."
                )
            display = prompt_display_name(None)


if __name__ == "__main__":
    main()
