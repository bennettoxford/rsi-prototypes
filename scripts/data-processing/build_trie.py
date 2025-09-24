#!/usr/bin/env python3
"""Build a trie (prefix tree) from a JSON object mapping keys to values.

Usage:
  python scripts/build_trie.py input.json [output.json]

If no output path is provided the trie is written to stdout.

The trie format uses character keys for each node and stores terminal values
under the reserved key "_". This allows nodes to be both terminals and
internal nodes (so a key may be a prefix of other keys).
Example:
  { "10092": "foo" }
becomes
  {
    "1": { "0": { "0": { "9": { "2": { "_": "foo" } } } } }
  }
"""

from __future__ import annotations

import brotli
import json
import sys
from pathlib import Path
from typing import Any, Dict


def build_trie(mapping: Dict[str, Any]) -> Dict[str, Any]:
    """Build and return a trie from mapping (keys -> values).

    Keys will be coerced to strings. Terminal node values are stored under
    the reserved key "_".
    """
    root: Dict[str, Any] = {}
    for raw_key, value in mapping.items():
        key = str(raw_key)
        node = root
        for ch in key:
            node = node.setdefault(ch, {})
        # set terminal value; allow existing children to remain
        node["_"] = value
    return root


def main(argv=None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    if not argv:
        print("Usage: build_trie.py input.json [output.json]", file=sys.stderr)
        return 2

    input_path = Path(argv[0])
    output_path = Path(argv[1]) if len(argv) > 1 else None
    output_br_path = f"{Path(argv[1])}.br" if len(argv) > 1 else None

    if not input_path.exists():
        print(f"Input file not found: {input_path}", file=sys.stderr)
        return 2

    print(f"Loading data from {input_path}")
    with input_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, dict):
        print("Input JSON must be an object mapping keys to values", file=sys.stderr)
        return 2

    print("Building trie...")
    trie = build_trie(data)

    if output_path:
        print(f"Writing trie to {output_path}")
        with output_path.open("w", encoding="utf-8") as f:
            json.dump(trie, f, ensure_ascii=False, indent=2)
        print(f"Writing brotli-compressed trie to {output_br_path}")
        data = json.dumps(trie, ensure_ascii=False).encode("utf-8")
        compressed = brotli.compress(data)
        with open(output_br_path, "wb") as f:
            f.write(compressed)
    else:
        json.dump(trie, sys.stdout, ensure_ascii=False, indent=2)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
