# Copilot Instructions for rsi-prototypes

This repo is a small Flask app that auto-discovers and mounts prototype mini-apps (blueprints) from `prototypes/<kebab-name>/`. Each prototype renders namespaced templates from `templates/<kebab-name>/` and exposes its routes under `/<kebab-name>`.

Keep suggestions minimal, consistent, and aligned with this structure.

## Project map

- `app.py` — Flask app bootstrap. Dynamically registers all blueprints found under `prototypes/*/routes.py` where the blueprint variable is named `bp`. Also reads `prototypes/*/info.json` for metadata displayed on the home page.
- `wsgi.py` — WSGI entrypoint for production.
- `prototypes/<kebab-name>/routes.py` — Defines a Flask `Blueprint` named `bp` and its routes.
- `prototypes/<kebab-name>/info.json` — `{ "name": str, "description": str }` shown on the landing page.
- `templates/<kebab-name>/index.html` — Namespaced template for the prototype. Other templates may live in the same folder.
- `templates/prototype_list.html` — Home page listing all discovered prototypes.
- `scripts/scaffold_prototype.py` — Creates the prototype and template skeleton.
- `requirements.txt` — Python deps (Flask, gunicorn) for production
- `requirements-dev.txt` — Python dev dependencies (e.g., dotenv)

## Conventions (important)

- Prototype folder name: kebab-case (e.g., `hello-world`).
- Blueprint name: snake_case, variable must be `bp` in `routes.py` so `app.py` can import it.
- URL prefix: registered automatically as `/<kebab-name>`.
- Templates: referenced with namespaced paths, e.g. `render_template("hello-world/index.html", ...)`.
- Metadata: `info.json` must include `name` and `description`.
- Styling: templates commonly use Tailwind via CDN. Prefer CDN or inline CSS over additional build steps.
- Dependencies: avoid adding new pip packages unless necessary. If you must, update `requirements-dev.txt` and keep it lean.
- State: do not rely on local filesystem persistence at runtime; deployment is stateless.

## Do this when adding a new prototype

1. Prefer using the scaffold script:
   - Interactive: `./scripts/scaffold_prototype.py`
   - Non-interactive: `./scripts/scaffold_prototype.py --name "Nice Feature" --description "What it does"`
2. Ensure `routes.py` exports a `bp` blueprint and has at least an index route rendering `templates/<kebab-name>/index.html`.
3. Keep all templates under `templates/<kebab-name>/`.
4. Do not modify `app.py` to register manually; registration is dynamic.

## Shared assets and API

This project exposes a small shared API and serves shared static assets from the application's `static/` folder:

- Shared static files: place assets in the repo `static/` folder. Prototypes can reference them directly (for example `/static/shared.css`) or with Flask helpers: `url_for('static', filename='shared.css')`.
- Shared API: a small shared blueprint is implemented in `shared/api.py` (exports `api_bp`) and is registered under the `/api` prefix. A simple health endpoint exists at `/api/ping` which returns JSON like `{ "ok": true, "source": "shared-api" }`. Prototypes may call this endpoint.

### Minimal example `routes.py`

```python
from flask import Blueprint, render_template

bp = Blueprint("my_feature", __name__)

@bp.route("/")
def index():
    return render_template("my-feature/index.html", title="My feature")

# Additional routes are fine
@bp.route("/api/ping")
def ping():
    return {"ok": True}
```

### Minimal example `info.json`

```json
{ "name": "My feature", "description": "Short, human-facing summary." }
```

## Anti-patterns (don’t suggest)

- Registering blueprints directly in `app.py` or renaming the exported `bp` symbol.
- Rendering templates without the namespaced path.
- Writing runtime files to the repo or assuming persistent local storage.
- Introducing heavy frameworks or build steps (Webpack, npm pipelines) for simple UI.

## Running locally

- Use the README for full setup. Typical flow:
  - `python3 -m venv .venv && source .venv/bin/activate`
  - `pip install -r requirements-dev.txt`
  - `FLASK_APP=app.py flask run --host=127.0.0.1 --port=5000`

## Other notes

- Keep answers concise, show only the changed snippets or files, and follow the above structure strictly.
- Keep this instruction file up to date with any changes to conventions or structure.
