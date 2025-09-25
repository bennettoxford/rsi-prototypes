import brotli
import json
from pathlib import Path
from typing import Any


def write_json(data: Any, dir: Path) -> None:
    dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing JSON to {dir}...")
    with open(dir, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"JSON written to {dir}")


def write_json_compressed(data: Any, dir: Path) -> None:
    dir.parent.mkdir(parents=True, exist_ok=True)
    print(f"Writing brotli-compressed JSON to {dir}...")
    json_data = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    compressed = brotli.compress(json_data)
    with open(dir, "wb") as f:
        f.write(compressed)
    print(f"Brotli-compressed JSON written to {dir}")
