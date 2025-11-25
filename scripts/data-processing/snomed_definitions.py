#!/usr/bin/env python3
"""Download and extract SNOMED CT Clinical description and concept files (UK and international)
and produce a JSON file mapping conceptId to a single preferred term.

Usage:
  TRUD_API_KEY must be set in the environment

This script will:
 - Use the trud_utils.py helper to:
    - Download the most recent SNOMED CT release archive (unless already present)
    - Extract the relevant definition and concept files
 - Validate file structure, sorting, and contents
 - Produce JSON mapping conceptId -> term (separated into active and inactive concepts)
   and a brotli-compressed .br in the app static folder
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple
from output_utils import write_json, write_json_compressed
from trud_utils import get_last_row_per_id, get_processed_rows, get_trud_files


def get_active_concepts(
    concept_files: List[Path], expected_columns: List[Tuple[int, str, str]]
) -> Dict[str, bool]:
    """Get the active status for each concept ID.

    Returns a dict mapping conceptId -> True (active) or False (inactive).
    """
    concept_active: Dict[str, bool] = {}

    for f in concept_files:
        processed_rows = get_processed_rows(f, expected_columns=expected_columns)
        last_per_id = get_last_row_per_id(f, processed_rows)

        for concept_id, row in last_per_id.items():
            _, _, active, *_ = row
            concept_active[concept_id] = active == "1"

    return concept_active


def validate_and_build(
    def_files: List[Path], expected_columns: List[Tuple[int, str, str]]
) -> Dict[str, str]:
    """Extract conceptId -> term mapping from Description files.

    Gets terms for all concepts (both active and inactive) based on
    the fully specified name (typeId 900000000000003001).
    """
    concept_terms: Dict[str, str] = {}

    for f in def_files:
        processed_rows = get_processed_rows(f, expected_columns=expected_columns)
        last_per_id = get_last_row_per_id(f, processed_rows)

        for id_, row in last_per_id.items():
            _, _, active, conceptId, typeId, term, _ = row
            # Only care about active descriptions with the fully specified name type
            if active == "1" and typeId == "900000000000003001":
                # map conceptId -> term
                if conceptId in concept_terms:
                    if concept_terms[conceptId] != term:
                        ...
                        # Currently we silently ignore these where there is a different
                        # fully specified name for the UK and international files. We may
                        # want to log these, or pick one consistently.
                        # For now we just keep the first we saw.
                        # print(
                        #     f"Conflict for conceptId {conceptId}: '{concept_terms[conceptId]}' vs '{term}'"
                        # )
                else:
                    concept_terms[conceptId] = term

    return concept_terms


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    item_id = "101"  # SNOMED CT Clinical

    desc_expected_columns = [
        (0, "id", r"\d+"),
        (1, "effectivetime", r"\d{8}"),
        (2, "active", None),
        (4, "conceptid", None),
        (6, "typeid", None),
        (7, "term", None),
    ]

    concept_expected_columns = [
        (0, "id", r"\d+"),
        (1, "effectivetime", r"\d{8}"),
        (2, "active", None),
    ]

    # SNOMED CT Clinical Descriptions
    version, date_str, local_data_dir, desc_files = get_trud_files(
        item_id=item_id,
        file_regex=r"/Full/.*sct2_Description_.*\.txt$",
        expected_file_count=4,
        expected_columns=desc_expected_columns,
    )

    # SNOMED CT Clinical Concepts
    _, _, _, concept_files = get_trud_files(
        item_id=item_id,
        file_regex=r"/Full/.*sct2_Concept_.*\.txt$",
        expected_file_count=4,
        expected_columns=concept_expected_columns,
    )

    # Get all concept terms from descriptions
    all_concept_terms = validate_and_build(desc_files, desc_expected_columns)
    print(f"Collected {len(all_concept_terms)} concept terms from descriptions")

    # Get active status for each concept
    concept_active_status = get_active_concepts(concept_files, concept_expected_columns)
    print(f"Got active status for {len(concept_active_status)} concepts")

    # Separate into active and inactive
    active_concept_terms = {}
    inactive_concept_terms = {}

    for concept_id, term in all_concept_terms.items():
        is_active = concept_active_status.get(concept_id, False)
        if is_active:
            active_concept_terms[concept_id] = term
        else:
            inactive_concept_terms[concept_id] = term

    print(f"Active concepts: {len(active_concept_terms)}")
    print(f"Inactive concepts: {len(inactive_concept_terms)}")

    result = {
        "trudItemId": item_id,
        "version": version,
        "releaseDate": date_str,
        "conceptTerms": active_concept_terms,
        "inactiveConceptTerms": inactive_concept_terms,
    }

    local_out = local_data_dir / "snomed-ct-single-definitions.json"
    write_json(result, local_out)
    static_out = repo_root / "static" / "snomed-ct-single-definitions.json.br"
    write_json_compressed(result, static_out)
    return 0


if __name__ == "__main__":
    main()
