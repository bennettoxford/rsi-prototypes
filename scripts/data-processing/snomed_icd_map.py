#!/usr/bin/env python3
"""Produce SNOMED CT to ICD-10 mapping JSON files from SNOMED UK and International
Extended Map reference set release files.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Set, Tuple
from output_utils import write_json, write_json_compressed
from trud_utils import get_trud_files, get_processed_rows, get_last_row_per_id

allowed_refset_ids = {
    "999002271000000101",  # ICD-10 (International Classification of Diseases, Tenth Revision) 5th Edition, five character code UK complex map reference set
    "447562003",  # SNOMED CT to International Classification of Diseases tenth revision extended map reference set (foundation metadata concept)
    "1382401000000109",  # OPCS (Office of Population Censuses and Surveys) Classification of Interventions and Procedures Version 4.10 complex map reference set
    "1126441000000105",  # OPCS (Office of Population Censuses and Surveys) Classification of Interventions and Procedures Version 4.9 complex map reference set
}

# Keep only the refsetIds we want to process for mapping
keep_refsets = {"999002271000000101", "447562003"}


def validate_and_build(
    def_files: List[Path], expected_columns: List[Tuple[int, str, str]]
) -> Dict[str, Dict[str, List[str]]]:
    temp_mappings: Dict[str, Dict[str, Set[str]]] = {
        "int": defaultdict(set),
        "uk": defaultdict(set),
    }

    for f in def_files:
        processed_rows = get_processed_rows(f, expected_columns=expected_columns)
        if not processed_rows:
            print(f" ↳ Skipping. No data rows found in {f}")
            continue
        mapping_type = "int"
        if "_INT_" in f.name:
            if temp_mappings[mapping_type]:
                print("Warning: multiple international files found. Unexpected.")
                sys.exit(1)
        if "UK" in f.name:
            mapping_type = "uk"
            if temp_mappings[mapping_type]:
                print("Warning: multiple UK files found. Unexpected.")
                sys.exit(1)
        last_per_id = get_last_row_per_id(f, processed_rows, is_id_integer=False)

        for id_, row in last_per_id.items():
            _, _, active, refsetId, snomed_code, icd_code, _ = row
            if refsetId not in allowed_refset_ids:
                print(f"Unexpected refsetId {refsetId} in {f}")
                sys.exit(1)
            if active == "1" and refsetId in keep_refsets:
                if not snomed_code or not icd_code:
                    # skip incomplete rows
                    continue

                if len(icd_code) < 3:
                    print(
                        f"Skipping short ICD code: '{icd_code}' for SNOMED {snomed_code} - {row}"
                    )
                    sys.exit(1)
                if len(icd_code) == 3:
                    icd_code = icd_code + "X"
                icd_code = icd_code.replace(".", "")
                temp_mappings[mapping_type][snomed_code].add(icd_code)

    # Build final mapping per SNOMED code with keys 'both', 'uk', 'int'
    result: Dict[str, Dict[str, List[str]]] = {}
    all_snomed = set(temp_mappings["int"].keys()) | set(temp_mappings["uk"].keys())
    for sn in sorted(all_snomed):
        int_set = temp_mappings["int"].get(sn, set())
        uk_set = temp_mappings["uk"].get(sn, set())
        both = sorted(int_set & uk_set)
        uk_only = sorted(uk_set - int_set)
        int_only = sorted(int_set - uk_set)
        result[sn] = {"both": both, "uk": uk_only, "int": int_only}

    return result


def main():
    repo_root = Path(__file__).resolve().parents[2]
    item_id = "101"  # SNOMED CT Clinical

    expected_columns = [
        # ids are guids like: 00005b30-d2ad-5891-ae82-060d2e20a9fc
        (0, "id", None),
        (1, "effectivetime", r"\d{8}"),
        (2, "active", None),
        (4, "refsetid", None),
        (5, "referencedcomponentid", None),
        (10, "maptarget", None),
    ]

    # SNOMED CT ICD-10 mapping files
    version, date_str, local_data_dir, snomed_map_files = get_trud_files(
        item_id=item_id,
        file_regex=r"/Full/.*der2_iisss.*ExtendedMap.*\.txt$",
        expected_file_count=7,
        expected_columns=expected_columns,
    )

    mappings = validate_and_build(snomed_map_files, expected_columns)
    print(
        f"Collected {len(mappings)} SNOMED codes with mapping to ICD-10 codes (UK and International)"
    )

    result = {
        "trudItemId": item_id,
        "version": version,
        "releaseDate": date_str,
        "mappings": mappings,
    }

    local_out = local_data_dir / "snomed-map-to-icd10.json"
    write_json(result, local_out)
    static_out = repo_root / "static" / "snomed-map-to-icd10.json.br"
    write_json_compressed(result, static_out)

    # Build and write inverted mapping: ICD10 -> { both, uk, int } (lists of SNOMED codes)
    icd_map: Dict[str, Dict[str, Set[str]]] = {}
    for sn, groups in mappings.items():
        for grp in ("both", "uk", "int"):
            for icd in groups.get(grp, []):
                if icd not in icd_map:
                    icd_map[icd] = {"both": set(), "uk": set(), "int": set()}
                icd_map[icd][grp].add(sn)

    # Convert sets to sorted lists
    icd_out: Dict[str, Dict[str, List[str]]] = {}
    for icd in sorted(icd_map.keys()):
        icd_out[icd] = {
            "both": sorted(icd_map[icd]["both"]),
            "uk": sorted(icd_map[icd]["uk"]),
            "int": sorted(icd_map[icd]["int"]),
        }

    result["mappings"] = icd_out

    local_out = local_data_dir / "icd10-map-to-snomed.json"
    write_json(result, local_out)
    static_out = repo_root / "static" / "icd10-map-to-snomed.json.br"
    write_json_compressed(result, static_out)
    return 0


if __name__ == "__main__":
    main()
