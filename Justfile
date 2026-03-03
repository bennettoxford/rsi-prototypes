# Justfile for rsi-prototypes
# Usage:
#   just devenv        # create (if needed) and open a shell with .venv activated
#   just run     # run the Flask app
#   just test          # run tests (automatically starts/stops server)

export VIRTUAL_ENV  := `echo ${VIRTUAL_ENV:-.venv}`
export BIN := VIRTUAL_ENV + "/bin"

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

devenv: _check_venv && install-precommit
  uv sync --inexact --extra dev || true
  npm install --include=dev

# ensure precommit is installed
install-precommit:
    #!/usr/bin/env bash
    set -euo pipefail

    BASE_DIR=$(git rev-parse --show-toplevel)
    test -f $BASE_DIR/.git/hooks/pre-commit || uv run pre-commit install

run: devenv
  #!/usr/bin/env bash
  set -e
  if [ -z "$PORT" ]; then
    PORT="5000"
  fi
  echo "Starting Flask server on port $PORT..."
  FLASK_APP=app.py flask run --host=127.0.0.1 --port=$PORT

test *args: devenv
  #!/usr/bin/env bash
  set -e

  if [ -z "$PORT" ]; then
    PORT="5001"
  fi

  # Check if Flask server is already running on the specified port
  SERVER_RUNNING=0
  if lsof -i :$PORT > /dev/null 2>&1; then
    echo "Server already running on port $PORT, restarting..."
    # Kill the existing server
    kill $(lsof -t -i :$PORT) 2>/dev/null || true
    sleep 1
  fi

  # Start Flask server in background
  echo "Starting Flask server on port $PORT..."
  FLASK_APP=app.py flask run --host=127.0.0.1 --port=$PORT > /tmp/flask-test.log 2>&1 &
  FLASK_PID=$!

  # Wait for server to be ready
  echo "Waiting for server to start..."
  for i in {1..10}; do
    if lsof -i :$PORT > /dev/null 2>&1; then
      echo "Server ready!"
      break
    fi
    sleep 1
  done

  # Verify server is actually running
  if ! lsof -i :$PORT > /dev/null 2>&1; then
    echo "Error: Server failed to start. Check /tmp/flask-test.log for details."
    exit 1
  fi

  # Run tests
  echo "Running tests..."
  pytest tests/test_codelist_explorer.py -v --base-url="http://127.0.0.1:$PORT" {{ args }} || TEST_EXIT=$?

  # Cleanup: kill the Flask server we started
  echo "Stopping Flask server (PID: $FLASK_PID)..."
  kill $FLASK_PID 2>/dev/null || true
  # Also kill by port in case PID changed
  kill $(lsof -t -i :$PORT) 2>/dev/null || true

  # Exit with test result code
  exit ${TEST_EXIT:-0}

check:
    uv run ruff check .
    uv run ruff format --check .
    npx prettier --check 'templates/**/*.html'

fix:
    uv run ruff check --fix .
    uv run ruff format .
    npx prettier --write 'templates/**/*.html'

create:
    #!/usr/bin/env bash
    set -e
    ./scripts/scaffold_prototype.py
