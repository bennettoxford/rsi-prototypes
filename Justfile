# Justfile for rsi-prototypes
# Usage:
#   just devenv        # create (if needed) and open a shell with .venv activated
#   just run PORT=5000  # run the Flask app

_check_venv:
  #!/usr/bin/env bash

  # If .venv doesn't exist, use uv to create it
  if [ ! -d ".venv" ]; then
      echo ".venv virtual environment not found. Creating..."
      uv sync --inexact --extra dev || true
  fi

  # If not in an active virtual environment, warn the user
  if [ -z "$VIRTUAL_ENV" ]; then
      echo "Please run this command inside the virtual environment. Run:"
      echo ""
      echo "  source .venv/bin/activate"
      echo ""
      echo "to activate the virtual environment."
      exit 1
  fi

  # If the virtual environment is active, but is not the rsi-prototypes one, warn the user
  if [ "$VIRTUAL_ENV" != "$(pwd)/.venv" ]; then
      echo "Warning: You are running this command inside a different virtual environment: $VIRTUAL_ENV"
      echo "Please activate the rsi-prototypes virtual environment by running:"
      echo ""
      echo "  source .venv/bin/activate"
      echo ""
      exit 1
  fi

clean:
  rm -rf .venv

devenv: _check_venv
  uv sync --inexact --extra dev || true

run PORT="5000": devenv
  FLASK_APP=app.py flask run --host=127.0.0.1 --port={{PORT}}
