#!/usr/bin/env python3
"""
Generate a CSV mapping ICD10 bundles to SNOMED codes with filtering logic.

This script:
1. Loads ICD10-SNOMED mappings, SNOMED relationships, and GBD cause bundles
2. For each bundle, identifies SNOMED codes that map from the bundle's ICD10 codes
3. Filters SNOMED codes based on proportion of their reverse ICD10 mappings in the
   bundle (P_o). I.e if SNOMED code 123 is in the mapped set, then we find all
   ICD10 codes mapped from 123. This might return 3 ICD10 codes, and if 1 of those
   is in the original bundle then P_o = 1/3 = 0.333. If this exceeds a threshold
   (default 0.2) we keep the SNOMED code.
4. Identifies root SNOMED codes (no ancestors in the remaining set)
5. Adds parent codes (of the root codes) whose proportion of children already in
   the set (P_c) exceeds a threshold (default 0.501). e.g. "Asthma (finding)" might not be in the
   set, but if 6 of its 10 children are in the set then P_c = 0.6 and we add it.
6. Outputs results to CSV ready for import to opencodelists
"""

import argparse
import brotli
import csv
import json
import sys
import urllib.request
from pathlib import Path


def load_brotli_json(filepath):
    """Load a brotli-compressed JSON file."""
    with open(filepath, "rb") as f:
        decompressed = brotli.decompress(f.read())
        return json.loads(decompressed)


def load_json(filepath):
    """Load a regular JSON file."""
    with open(filepath) as f:
        return json.load(f)


def normalize_icd10_code(code):
    """
    Normalize ICD10 code by removing dots and adding X suffix for 3-char codes.

    Examples:
        "A00.0" -> "A000"
        "A00" -> "A00X"
        "J30" -> "J30X"
        "A00X" -> "A00X" (already normalized)
    """
    # Remove dots
    normalized = code.replace(".", "")

    # Add X suffix for 3-character codes (if not already present)
    if len(normalized) == 3 and not normalized.endswith("X"):
        normalized += "X"

    return normalized


def get_snomed_codes_from_icd10(icd10_code, icd10_to_snomed, mapping_type):
    """
    Get SNOMED codes that map from an ICD10 code.

    Args:
        icd10_code: ICD10 code string
        icd10_to_snomed: ICD10 to SNOMED mapping dict
        mapping_type: 'international' (int+both) or 'uk' (uk+both)

    Returns:
        Set of SNOMED code strings
    """
    normalized_code = normalize_icd10_code(icd10_code)
    if normalized_code not in icd10_to_snomed.get("mappings", {}):
        return set()

    mapping = icd10_to_snomed["mappings"][normalized_code]

    snomed_codes = set(mapping.get("both", []))

    if mapping_type == "international" or mapping_type == "both":
        snomed_codes.update(mapping.get("int", []))
    elif mapping_type == "uk" or mapping_type == "both":
        snomed_codes.update(mapping.get("uk", []))

    return snomed_codes


def get_icd10_codes_from_snomed(snomed_code, snomed_to_icd10, mapping_type):
    """
    Get ICD10 codes that a SNOMED code maps to.

    Args:
        snomed_code: SNOMED code string
        snomed_to_icd10: SNOMED to ICD10 mapping dict
        mapping_type: 'international' (int+both) or 'uk' (uk+both)

    Returns:
        Set of ICD10 code strings (normalized - no dots)
    """
    if snomed_code not in snomed_to_icd10.get("mappings", {}):
        return set()

    mapping = snomed_to_icd10["mappings"][snomed_code]

    icd10_codes = set(mapping.get("both", []))

    if mapping_type == "international" or mapping_type == "both":
        icd10_codes.update(mapping.get("int", []))
    elif mapping_type == "uk" or mapping_type == "both":
        icd10_codes.update(mapping.get("uk", []))

    return icd10_codes


def get_parents(snomed_code, relationships):
    """Get immediate parent SNOMED codes."""
    if snomed_code not in relationships.get("relationships", {}):
        return set()

    return set(relationships["relationships"][snomed_code].get("parents", []))


def get_children(snomed_code, relationships):
    """Get immediate child SNOMED codes."""
    if snomed_code not in relationships.get("relationships", {}):
        return set()

    return set(relationships["relationships"][snomed_code].get("children", []))


def get_description(snomed_code, descriptions):
    """Get the description for a SNOMED code."""
    # Either in "conceptTerms" or "inactiveConceptTerms"
    return descriptions.get("conceptTerms", {}).get(
        snomed_code, ""
    ) or descriptions.get("inactiveConceptTerms", {}).get(snomed_code, "")


def get_all_ancestors(snomed_code, relationships, memo=None):
    """
    Get all ancestors of a SNOMED code (recursive).

    Args:
        snomed_code: SNOMED code string
        relationships: Relationships dict
        memo: Memoization dict for performance

    Returns:
        Set of ancestor SNOMED codes
    """
    if memo is None:
        memo = {}

    if snomed_code in memo:
        return memo[snomed_code]

    ancestors = set()
    parents = get_parents(snomed_code, relationships)

    for parent in parents:
        ancestors.add(parent)
        ancestors.update(get_all_ancestors(parent, relationships, memo))

    memo[snomed_code] = ancestors
    return ancestors


def find_roots(snomed_codes, relationships):
    """
    Find root codes - codes with no ancestors in the given set.

    Args:
        snomed_codes: Set of SNOMED codes
        relationships: Relationships dict

    Returns:
        Set of root SNOMED codes
    """
    roots = set()
    memo = {}

    for code in snomed_codes:
        ancestors = get_all_ancestors(code, relationships, memo)
        # A code is a root if none of its ancestors are in the snomed_codes set
        if not ancestors.intersection(snomed_codes):
            roots.add(code)

    return roots


def process_bundle(
    bundle_id,
    bundle_data,
    cause_id,
    cause_name,
    icd10_to_snomed,
    snomed_to_icd10,
    relationships,
    descriptions,
    mapping_type,
    po_threshold,
    pc_threshold,
):
    """
    Process a single bundle and return SNOMED codes with descriptions.

    Returns:
        List of tuples: (bundle_id, bundle_name, cause_id, cause_name, snomed_code, snomed_description, bundle_description, bundle_methodology)
    """
    bundle_name = bundle_data["bundle_name"]
    # Normalize ICD10 codes (remove dots)
    icd10_codes = set(normalize_icd10_code(code) for code in bundle_data["cause_codes"])

    # Step 1: Get all SNOMED codes that map from the ICD10 codes
    snomed_codes = set()
    for icd10_code in icd10_codes:
        snomed_codes.update(
            get_snomed_codes_from_icd10(icd10_code, icd10_to_snomed, mapping_type)
        )

    # Step 2: Filter by P_o (proportion of SNOMED's ICD10 mappings in original bundle)
    filtered_snomed = set()
    for snomed_code in snomed_codes:
        mapped_icd10s = get_icd10_codes_from_snomed(
            snomed_code, snomed_to_icd10, mapping_type
        )
        if not mapped_icd10s:
            continue

        # Calculate proportion of mapped ICD10 codes that appear in bundle
        overlap = mapped_icd10s.intersection(icd10_codes)
        p_o = len(overlap) / len(mapped_icd10s)

        if p_o >= po_threshold:
            filtered_snomed.add(snomed_code)

    # Step 3: Find roots (codes with no ancestors in the filtered set)
    roots = find_roots(filtered_snomed, relationships)

    # Step 4: For each root, check its immediate parents
    additional_codes = set()
    for root_code in roots:
        parents = get_parents(root_code, relationships)

        for parent_code in parents:
            children = get_children(parent_code, relationships)
            if not children or len(children) < 2:
                continue

            # Calculate proportion of parent's children in filtered set
            overlap = children.intersection(filtered_snomed)
            p_c = len(overlap) / len(children)

            if p_c >= pc_threshold:
                additional_codes.add(parent_code)

    # Combine filtered codes with additional parent codes
    final_snomed_codes = filtered_snomed.union(additional_codes)

    # Build result tuples
    results = []
    bundle_description = f'Taken from the "{bundle_name}" bundle (id: {bundle_id}) which is part of the "{cause_name}" cause (id: {cause_id}).'
    bundle_name_display = f"{bundle_name} (GBD id: {bundle_id}) - TEST"
    for snomed_code in sorted(final_snomed_codes):
        description = get_description(snomed_code, descriptions)
        results.append(
            (
                bundle_id,
                bundle_name,
                bundle_name_display,
                cause_id,
                cause_name,
                snomed_code,
                description,
                bundle_description,
            )
        )

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Generate CSV mapping ICD10 bundles to filtered SNOMED codes"
    )
    parser.add_argument(
        "--po-threshold",
        type=float,
        default=0.2,
        help="Minimum proportion of reverse SNOMED > ICD10 mappings in bundle (default: 0.2)",
    )
    parser.add_argument(
        "--pc-threshold",
        type=float,
        default=0.5001,
        help="Minimum proportion of parent children in filtered set (default: 0.5001)",
    )
    parser.add_argument(
        "--mapping-type",
        choices=["international", "uk", "both"],
        default="international",
        help="Mapping type: international, uk, or both (default: international)",
    )

    args = parser.parse_args()

    # Define paths relative to script location

    root_dir = Path(__file__).parent.parent.parent.parent
    static_dir = root_dir / "static"

    print("Loading data files...", file=sys.stderr)

    # Load all required data
    icd10_to_snomed = load_brotli_json(static_dir / "icd10-map-to-snomed.json.br")
    snomed_to_icd10 = load_brotli_json(static_dir / "snomed-map-to-icd10.json.br")
    relationships = load_brotli_json(static_dir / "snomed-ct-relationships.json.br")
    descriptions = load_brotli_json(static_dir / "snomed-ct-single-definitions.json.br")
    causes = load_json(static_dir / "causes.json")

    print(f"Loaded {len(causes)} causes", file=sys.stderr)
    print(f"Using mapping type: {args.mapping_type}", file=sys.stderr)
    print(f"P_o threshold: {args.po_threshold}", file=sys.stderr)
    print(f"P_c threshold: {args.pc_threshold}", file=sys.stderr)

    # Process all bundles
    all_results = []
    bundle_count = 0

    for cause_id, cause_data in causes.items():
        cause_name = cause_data["name"]
        bundles = cause_data.get("bundles", {})

        for bundle_id, bundle_data in bundles.items():
            bundle_count += 1
            print(
                f"Processing bundle {bundle_count}: {bundle_data['bundle_name']}...",
                file=sys.stderr,
            )

            results = process_bundle(
                bundle_id,
                bundle_data,
                cause_id,
                cause_name,
                icd10_to_snomed,
                snomed_to_icd10,
                relationships,
                descriptions,
                args.mapping_type,
                args.po_threshold,
                args.pc_threshold,
            )

            all_results.extend(results)

    # Write results to CSV
    print(
        f"\nWriting {len(all_results)} rows to bundle_snomed_mapping.csv...",
        file=sys.stderr,
    )

    with open(
        Path(__file__).parent / "bundle_snomed_mapping.csv",
        "w",
        newline="",
        encoding="utf-8",
    ) as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "bundle_id",
                "bundle_name",
                "bundle_name_display",
                "cause_id",
                "cause_name",
                "snomed_code",
                "snomed_description",
                "bundle_description",
            ]
        )
        writer.writerows(all_results)

    # Resolve latest SNOMED release alias from OpenCodelists
    def _fetch_snomed_release_alias() -> str:
        url = "https://www.opencodelists.org/coding-systems/latest-releases?type=json"
        fallback = "snomedct_4000_20250416"
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": "rsi-prototypes/1.0"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                if getattr(resp, "status", 200) != 200:
                    print(
                        f"Warning: OpenCodelists responded with status {resp.status}; using fallback release",
                        file=sys.stderr,
                    )
                    return fallback
                data = json.loads(resp.read().decode("utf-8"))

            alias = data["snomedct"]["database_alias"]
            if not alias:
                print(
                    "Warning: SNOMED entry missing database_alias; using fallback release",
                    file=sys.stderr,
                )
                return fallback

            return str(alias)
        except Exception as e:
            print(
                f"Warning: Error fetching OpenCodelists release: {e}; using fallback",
                file=sys.stderr,
            )
            return fallback

    snomed_release_alias = _fetch_snomed_release_alias()
    print(f"Using SNOMED release alias: {snomed_release_alias}", file=sys.stderr)

    # write json config file for opencodelists
    config = {
        "organisation": "ihme-snomed",
        "coding_systems": {
            "snomedct": {
                "id": "snomedct",
                "release": snomed_release_alias,
            }
        },
        "column_aliases": {
            "codelist_name": "bundle_name_display",
            "code": "snomed_code",
            "term": "snomed_description",
            "codelist_description": "bundle_description",
        },
    }

    with open(
        Path(__file__).parent / "bundle_snomed_mapping.json", "w", encoding="utf-8"
    ) as f:
        json.dump(config, f, indent=2)

    print(f"Done! Processed {bundle_count} bundles.", file=sys.stderr)

    print(
        "\nYou can now use the bulk import tool in opencodelists to import these "
        "files. Navigate to the codelists/scripts directory in your local "
        "opencodelists repo and then:\n\n"
        " - For a dev dry run (after running opencodelists locally):\n\n"
        "  API_TOKEN=xxx python bulk_import_codelists.py /\n"
        "    ../../../rsi-prototypes/scripts/data-processing/gbd/bundle_snomed_mapping.csv /\n"
        "    ../../../rsi-prototypes/scripts/data-processing/gbd/bundle_snomed_mapping.json /\n\n"
        " - For a live run on opencodelists:\n\n"
        "  API_TOKEN=xxx python bulk_import_codelists.py /\n"
        "    ../../../rsi-prototypes/scripts/data-processing/gbd/bundle_snomed_mapping.csv /\n"
        "    ../../../rsi-prototypes/scripts/data-processing/gbd/bundle_snomed_mapping.json /\n"
        "    --host https://www.opencodelists.org/ --live-run\n"
    )


if __name__ == "__main__":
    main()
