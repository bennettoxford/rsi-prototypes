import os
import importlib
import json
from flask import Flask, render_template

from shared.api import api_bp as shared_api_bp


app = Flask(__name__)

PLAUSIBLE_SNIPPET = """
<script async src="https://plausible.io/js/pa-E7fJ5xwewV4AHjSZiZVgJ.js"></script>
<script>
  window.plausible=window.plausible||function(){(plausible.q=plausible.q||[]).push(arguments)},plausible.init=plausible.init||function(i){plausible.o=i||{}};
  plausible.init()
</script>
"""

# Register API blueprint under /api (shared)
app.register_blueprint(shared_api_bp, url_prefix="/api")

# This list will store the metadata for all prototypes, to be used on the main page.
PROTOTYPES = []
# The prototypes are listed here for the main page navigation
# It is built up from the directories in the "prototypes" folder
PROTOTYPES_DIR = "prototypes"


def register_prototypes():
    """
    Dynamically discovers and registers Flask blueprints for each prototype.
    It scans the 'prototypes' directory for subfolders, loads their configuration
    from info.json, and registers the blueprint from routes.py.
    """
    # Clear the list on each run to avoid duplicates if this function is called multiple times
    PROTOTYPES.clear()

    # Get a list of all subdirectories in the prototypes directory
    prototype_folders = [
        d
        for d in os.listdir(PROTOTYPES_DIR)
        if os.path.isdir(os.path.join(PROTOTYPES_DIR, d))
    ]

    for folder_name in prototype_folders:
        prototype_path = os.path.join(PROTOTYPES_DIR, folder_name)
        info_file_path = os.path.join(prototype_path, "info.json")
        routes_file_path = os.path.join(prototype_path, "routes.py")

        # Check if the required files exist for a valid prototype
        if os.path.exists(info_file_path) and os.path.exists(routes_file_path):
            try:
                # Load the prototype's metadata from info.json
                with open(info_file_path, "r") as f:
                    info = json.load(f)

                # Store the prototype's details for the main list
                PROTOTYPES.append(
                    {
                        "name": info.get("name", "Unnamed Prototype"),
                        "description": info.get(
                            "description", "No description provided."
                        ),
                        "link": f"/{folder_name}",
                    }
                )

                # Dynamically import the blueprint from the routes.py file
                # The import path must be relative to the application's root.
                module_name = f"{PROTOTYPES_DIR}.{folder_name}.routes"
                module = importlib.import_module(module_name)

                # Assuming the blueprint is named `bp` in each routes.py file
                blueprint = getattr(module, "bp", None)
                if blueprint:
                    app.register_blueprint(blueprint, url_prefix=f"/{folder_name}")
                    print(
                        f"Successfully registered blueprint for '{folder_name}' at /{folder_name}"
                    )
                else:
                    print(f"Warning: No blueprint named 'bp' found in {module_name}")
            except Exception as e:
                print(f"Error registering prototype '{folder_name}': {e}")
        else:
            print(
                f"Skipping directory '{folder_name}' as it's missing either info.json or routes.py."
            )


# Register all prototypes on application startup
register_prototypes()


@app.after_request
def inject_plausible_script(response):
    if os.environ.get("FLASK_ENV") != "production":
        return response

    if response.mimetype != "text/html" or response.is_streamed:
        return response

    html = response.get_data(as_text=True)
    if "pa-E7fJ5xwewV4AHjSZiZVgJ.js" in html:
        return response

    if "</head>" in html:
        html = html.replace("</head>", f"{PLAUSIBLE_SNIPPET}\n</head>", 1)
        response.set_data(html)

    return response


@app.route("/")
def home():
    """Renders the main page with a list of all discovered prototypes."""
    return render_template("prototype_list.html", prototypes=PROTOTYPES)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_ENV") != "production"
    app.run(host="0.0.0.0", port=port, debug=debug)
