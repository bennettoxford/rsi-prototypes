#!/usr/bin/env python3
"""Download and extract SNOMED CT Clinical relationship files (UK and international)
and produce a JSON file mapping each conceptId to its children and parents.

Usage:
  TRUD_API_KEY must be set in the environment

This script will:
 - Use the trud_utils.py helper to:
    - Download the most recent SNOMED CT release archive (unless already present)
    - Extract the relevant relationship files
 - Validate file structure, sorting, and contents
 - Produce JSON mapping conceptId -> children/parents and a brotli-compressed .br
   in the app static folder
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple
from output_utils import write_json, write_json_compressed
from trud_utils import get_last_row_per_id, get_processed_rows, get_trud_files


def validate_and_build(
    def_files: List[Path], expected_columns: List[Tuple[int, str, str]]
) -> Dict[str, str]:
    # We'll collect conceptId -> children and parents from all files
    relationships: Dict[str, Dict[str, List[str]]] = {}

    for f in def_files:
        processed_rows = get_processed_rows(f, expected_columns=expected_columns)
        last_per_id = get_last_row_per_id(f, processed_rows)

        for id_, row in last_per_id.items():
            _, _, active, sourceId, destinationId, typeId, _ = row
            # 116680003 - is-a relationship
            if active == "1" and typeId == "116680003":
                # sourceId is child, destinationId is parent
                # maintain mapping from snomed_code to a list of parents and a list of children
                if sourceId in relationships:
                    relationships[sourceId]["parents"].append(destinationId)
                else:
                    relationships[sourceId] = {
                        "parents": [destinationId],
                        "children": [],
                    }
                if destinationId in relationships:
                    relationships[destinationId]["children"].append(sourceId)
                else:
                    relationships[destinationId] = {
                        "parents": [],
                        "children": [sourceId],
                    }

    return relationships


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    item_id = "101"  # SNOMED CT Clinical

    expected_columns = [
        (0, "id", r"\d+"),
        (1, "effectivetime", r"\d{8}"),
        (2, "active", None),
        (4, "sourceid", None),
        (5, "destinationid", None),
        (7, "typeid", None),
    ]

    # SNOMED CT Clinical Relationships
    version, date_str, local_data_dir, relationship_files = get_trud_files(
        item_id=item_id,
        file_regex=r"/Full/.*sct2_Relationship_.*\.txt$",
        expected_file_count=4,
        expected_columns=expected_columns,
    )

    relationships = validate_and_build(relationship_files, expected_columns)
    print(f"Collected {len(relationships)} concept terms")

    result = {
        "trudItemId": item_id,
        "version": version,
        "releaseDate": date_str,
        "relationships": relationships,
    }

    local_out = local_data_dir / "snomed-ct-relationships.json"
    write_json(result, local_out)
    static_out = repo_root / "static" / "snomed-ct-relationships.json.br"
    write_json_compressed(result, static_out)
    return 0


if __name__ == "__main__":
    main()
