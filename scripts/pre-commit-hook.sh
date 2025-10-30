#!/bin/bash
# Pre-commit hook to keep requirements.txt in sync with pyproject.toml

# Check if pyproject.toml or uv.lock is being committed
if git diff --cached --name-only | grep -qE '^(pyproject\.toml|uv\.lock)$'; then
    echo "Detected changes to pyproject.toml or uv.lock"
    echo "Regenerating requirements.txt..."
    
    # Generate requirements.txt (production dependencies only)
    uv pip compile pyproject.toml -o requirements.txt
    
    if [ $? -eq 0 ]; then
        # Add the updated requirements.txt to the commit
        git add requirements.txt
        echo "✓ requirements.txt updated and staged"
    else
        echo "✗ Failed to generate requirements.txt"
        exit 1
    fi
fi

exit 0
