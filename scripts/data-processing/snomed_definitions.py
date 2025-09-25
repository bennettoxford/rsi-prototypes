#!/usr/bin/env python3
"""Download and extract SNOMED CT Clinical description files (UK and international)
and produce a JSON file mapping conceptId to a single preferred term.

Usage:
  TRUD_API_KEY must be set in the environment

This script will:
 - Use the trud_utils.py helper to:
    - Download the most recent SNOMED CT release archive (unless already present)
    - Extract the relevant definition files
 - Validate file structure, sorting, and contents
 - Produce JSON mapping conceptId -> term and a brotli-compressed .br in the app
   static folder
"""

from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Dict, List, Tuple
from output_utils import write_json, write_json_compressed
from trud_utils import get_trud_files


def validate_and_build(def_files: List[Path]) -> Dict[str, str]:
    # We'll collect conceptId -> term from all files
    concept_terms: Dict[str, str] = {}

    for f in def_files:
        # read TSV
        print(f"Processing {f}...")
        with open(f, "r", encoding="utf-8") as fh:
            # Use csv reader for tab separated values
            reader = csv.reader(fh, delimiter="\t")
            rows = [r for r in reader if r]

        if not rows:
            raise RuntimeError(f"File {f} is empty")

        # Skip header
        data_rows = rows[1:]

        # Validate columns for each data row and collect id, effectiveTime, active, conceptId, typeId, term
        # We'll keep the original file row number with each processed row for better error messages
        processed_rows: List[Tuple[str, str, str, str, str, str, int]] = []

        for idx, r in enumerate(data_rows):
            # report original-file row number (1-based, account for header)
            file_row_no = idx + 2
            # require at least 8 columns
            if len(r) < 8:
                raise RuntimeError(f"Row {file_row_no} in {f} has fewer than 8 columns")
            id_, effectiveTime, active = r[0], r[1], r[2]
            # validate id is integer
            if not re.fullmatch(r"\d+", id_):
                raise RuntimeError(f"Row {file_row_no} in {f} has invalid id: {id_}")
            conceptId = r[4]
            typeId = r[6]
            term = r[7]

            # validate effectiveTime format YYYYMMDD
            if not re.fullmatch(r"\d{8}", effectiveTime):
                raise RuntimeError(
                    f"Row {file_row_no} in {f} has invalid effectiveTime: {effectiveTime}"
                )

            processed_rows.append(
                (id_, effectiveTime, active, conceptId, typeId, term, file_row_no)
            )

        # validate sorting by id then effectiveTime; id is numeric, effectiveTime is string YYYYMMDD
        def key_fn(row):
            return (int(row[0]), row[1])

        # check if any adjacent pair is out of order, if so print the original file line numbers
        for i in range(len(processed_rows) - 1):
            if key_fn(processed_rows[i]) > key_fn(processed_rows[i + 1]):
                prev_line = processed_rows[i][6]
                next_line = processed_rows[i + 1][6]
                print(
                    f"Row {prev_line} in {f} is out of order relative to row {next_line}"
                )
                raise RuntimeError(f"File {f} is not sorted by id and effectiveTime")

        # take last row for each id (since sorted, last occurrence is final)
        last_per_id: Dict[str, Tuple[str, str, str, str, str, str, int]] = {}
        for row in processed_rows:
            last_per_id[row[0]] = row

        for id_, row in last_per_id.items():
            _, _, active, conceptId, typeId, term, _ = row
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

    # SNOMED CT Clinical Descriptions
    version, date_str, local_data_dir, desc_files = get_trud_files(
        item_id=item_id,
        file_regex=r"/Full/.*sct2_Description_.*\.txt$",
        expected_file_count=4,
        expected_header={
            0: "id",
            1: "effectivetime",
            2: "active",
            4: "conceptid",
            6: "typeid",
            7: "term",
        },
    )

    concept_terms = validate_and_build(desc_files)
    print(f"Collected {len(concept_terms)} concept terms")

    result = {
        "trudItemId": item_id,
        "version": version,
        "releaseDate": date_str,
        "conceptTerms": concept_terms,
    }

    local_out = local_data_dir / "snomed-ct-single-definitions.json"
    write_json(result, local_out)
    static_out = repo_root / "static" / "snomed-ct-single-definitions.json.br"
    write_json_compressed(result, static_out)
    print(f"Wrote {local_out} and {static_out}")
    return 0


if __name__ == "__main__":
    main()
