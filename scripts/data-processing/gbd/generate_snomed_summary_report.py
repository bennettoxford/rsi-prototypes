#!/usr/bin/env python3
"""
Generate a CSV report of SNOMED codes with:
- Concept ID
- Definition (preferred term)
- Number of GBD bundles the code appears in
- Usage count
- Active/Inactive status

Was used in response to a query from Rob (IHME) on 2025-11-26.
"""

import json
import csv
from pathlib import Path
from collections import Counter

# File paths
REPO_ROOT = Path(__file__).parent.parent.parent.parent
DEFINITIONS_FILE = (
    REPO_ROOT / "_data" / "trud_item_101" / "snomed-ct-single-definitions.json"
)
USAGE_FILE = REPO_ROOT / "_data" / "snomed_usage" / "snomed_usage.json"
BUNDLE_MAPPING_FILE = (
    REPO_ROOT / "scripts" / "data-processing" / "gbd" / "bundle_snomed_mapping.csv"
)
RELATIONSHIPS_FILE = (
    REPO_ROOT / "_data" / "trud_item_101" / "snomed-ct-relationships.json"
)
OUTPUT_FILE = (
    REPO_ROOT / "scripts" / "data-processing" / "gbd" / "snomed_summary_report.csv"
)
OUTPUT_DISORDERS_FILE = (
    REPO_ROOT
    / "scripts"
    / "data-processing"
    / "gbd"
    / "snomed_summary_report_disorders.csv"
)


def load_definitions():
    """Load SNOMED definitions and return active/inactive status for each code."""
    print(f"Loading definitions from {DEFINITIONS_FILE}...")
    with open(DEFINITIONS_FILE, "r") as f:
        data = json.load(f)

    status = {}
    # Active concepts
    for concept_id in data.get("conceptTerms", {}).keys():
        status[concept_id] = "active"

    # Inactive concepts
    for concept_id in data.get("inactiveConceptTerms", {}).keys():
        status[concept_id] = "inactive"

    print(
        f"  Loaded {len(status)} concepts ({sum(1 for v in status.values() if v == 'active')} active, {sum(1 for v in status.values() if v == 'inactive')} inactive)"
    )
    return status


def load_usage():
    """Load SNOMED usage counts."""
    print(f"Loading usage data from {USAGE_FILE}...")
    with open(USAGE_FILE, "r") as f:
        usage_raw = json.load(f)
    # Convert values to integers, treating "<5" as 0 for comparison purposes
    usage = {}
    for k, v in usage_raw.items():
        if v == "<5":
            usage[k] = 0  # Or could use a small number like 2.5, but 0 is clearer
        else:
            usage[k] = int(v)
    print(f"  Loaded usage data for {len(usage)} codes")
    return usage


def load_bundle_counts():
    """Count how many unique GBD bundles each SNOMED code appears in."""
    print(f"Loading bundle mappings from {BUNDLE_MAPPING_FILE}...")
    bundle_counts = Counter()

    with open(BUNDLE_MAPPING_FILE, "r") as f:
        reader = csv.DictReader(f)
        for row in reader:
            snomed_code = row["snomed_code"]
            bundle_id = row["bundle_id"]
            # Use (code, bundle_id) to count unique bundles per code
            bundle_counts[(snomed_code, bundle_id)] += 1

    # Convert to simple count per code
    code_bundle_counts = Counter()
    for (code, bundle_id), count in bundle_counts.items():
        code_bundle_counts[code] += 1

    print(f"  Found {len(code_bundle_counts)} unique SNOMED codes across bundles")
    return code_bundle_counts


def find_disorder_descendants(relationships, root_id="64572001"):
    """Find all descendants of a concept using BFS."""
    descendants = set()
    to_process = [root_id]

    while to_process:
        current = to_process.pop(0)
        if current in descendants:
            continue
        descendants.add(current)

        # Get children of current concept
        concept_data = relationships.get(current, {})
        children = concept_data.get("children", [])
        to_process.extend(children)

    return descendants


def load_relationships():
    """Load SNOMED relationships to find disorder descendants."""
    print(f"Loading relationships from {RELATIONSHIPS_FILE}...")
    with open(RELATIONSHIPS_FILE, "r") as f:
        data = json.load(f)
    relationships = data.get("relationships", {})
    print(f"  Loaded relationships for {len(relationships)} concepts")
    return relationships


def generate_report():
    """Generate the summary report CSV."""
    print("\nGenerating SNOMED summary report...\n")

    # Load all data
    status_map = load_definitions()
    usage_map = load_usage()
    bundle_counts = load_bundle_counts()
    relationships = load_relationships()

    # Find all disorder descendants
    print("\nFinding descendants of 64572001 (Disease)...")
    disorder_descendants = find_disorder_descendants(relationships, "64572001")
    print(f"  Found {len(disorder_descendants)} disorder descendants")

    # Load definitions with terms
    print(f"\nLoading concept terms from {DEFINITIONS_FILE}...")
    with open(DEFINITIONS_FILE, "r") as f:
        data = json.load(f)

    terms_map = {}
    for concept_id, term in data.get("conceptTerms", {}).items():
        terms_map[concept_id] = term
    for concept_id, term in data.get("inactiveConceptTerms", {}).items():
        terms_map[concept_id] = term

    # Get all unique SNOMED codes from definitions
    all_codes = sorted(status_map.keys())

    # Identify disorder codes (descendants of 64572001 OR name contains "(disorder)")
    disorder_codes = set()
    for code in all_codes:
        if code in disorder_descendants:
            disorder_codes.add(code)
        elif "(disorder)" in terms_map.get(code, "").lower():
            disorder_codes.add(code)

    print(f"\nTotal disorder codes identified: {len(disorder_codes)}")

    # Generate full report
    print(f"\nWriting full report to {OUTPUT_FILE}...")
    with open(OUTPUT_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["concept_id", "definition", "gbd_bundle_count", "usage_count", "active"]
        )

        for code in all_codes:
            bundle_count = bundle_counts.get(code, 0)
            usage_count = usage_map.get(code, 0)
            active = 1 if status_map[code] == "active" else 0
            definition = terms_map.get(code, "")

            writer.writerow([code, definition, bundle_count, usage_count, active])

    print(f"✓ Full report generated with {len(all_codes)} rows")

    # Generate disorders-only report
    print(f"\nWriting disorders report to {OUTPUT_DISORDERS_FILE}...")
    disorder_codes_sorted = sorted(disorder_codes)

    with open(OUTPUT_DISORDERS_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            ["concept_id", "definition", "gbd_bundle_count", "usage_count", "active"]
        )

        for code in disorder_codes_sorted:
            bundle_count = bundle_counts.get(code, 0)
            usage_count = usage_map.get(code, 0)
            active = 1 if status_map[code] == "active" else 0
            definition = terms_map.get(code, "")

            writer.writerow([code, definition, bundle_count, usage_count, active])

    print(f"✓ Disorders report generated with {len(disorder_codes_sorted)} rows")

    print(f"\n✓ Report generated with {len(all_codes)} rows")
    print(f"  Output: {OUTPUT_FILE}")

    # Print some stats
    codes_in_bundles = sum(1 for code in all_codes if bundle_counts.get(code, 0) > 0)
    codes_with_usage = sum(1 for code in all_codes if usage_map.get(code, 0) > 0)

    print(f"\nSummary statistics:")
    print(f"  Total codes: {len(all_codes)}")
    print(
        f"  Codes in GBD bundles: {codes_in_bundles} ({codes_in_bundles / len(all_codes) * 100:.1f}%)"
    )
    print(
        f"  Codes with usage > 0: {codes_with_usage} ({codes_with_usage / len(all_codes) * 100:.1f}%)"
    )


if __name__ == "__main__":
    generate_report()
