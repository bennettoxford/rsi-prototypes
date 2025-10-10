#!/usr/bin/env python3
"""Takes the original "full_map" file and process it for the app

- Filters to just ICD10 codes (excludes ICD9)
- Filters to just the needed columns
- Normalizes ICD10 codes to standard format (inserts '.' after 3 characters)

Assumes you have downloaded the full_map_34.csv file into the _data/gbd/ directory.

Usage:
  ./scripts/gbd_process_full_map_file.py

Outputs:
  - static/causes.json
  - static/reis.json
"""

import csv
from pathlib import Path
import sys
from typing import Dict
import json

EXPECTED_HEADERS = [
    "cause_code",
    "map_version",
    "code_system_id",
    "code_system_name",
    "icg_id",
    "bundle_id",
    "bundle_name",
    "cause_id",
    "cause_name",
    "cause_level",
    "rei_id",
    "rei_name",
]

OUTPUT_HEADERS = [
    "bundle_id",
    "bundle_name",
    "cause_code",
    "cause_id",
    "cause_name",
    "rei_id",
    "rei_name",
]


def normalize_cause_code(cc):
    """Ensure ICD codes are in standard format, e.g. 'A1234' -> 'A12.34'."""
    if cc is None:
        return ""
    s = str(cc).replace(".", "").strip()
    if len(s) <= 3:
        return s
    return s[:3] + "." + s[3:]


def to_int_like(v):
    """Sometimes the id fields appear as floats, e.g. '1234.0'. This converts them to '1234'."""
    v = (v or "").strip()
    if v == "":
        return ""
    try:
        return str(int(float(v)))
    except Exception:
        return v


def convert(inpath, outpath):
    written = 0
    skipped = 0

    # Build dictionaries
    causes: Dict[str, Dict] = {}
    reis: Dict[str, Dict] = {}

    with open(inpath, "r", encoding="utf-8", errors="replace") as infh:
        reader = csv.DictReader(infh)
        src_fields = reader.fieldnames or []

        if src_fields != EXPECTED_HEADERS:
            print("Warning: input headers do not match EXPECTED_HEADERS exactly")
            sys.exit(1)

        for row in reader:
            if row["code_system_name"] == "ICD 9 diagnosis codes":
                skipped += 1
                continue
            elif row["code_system_name"] != "ICD 10 diagnosis codes":
                print(
                    "Warning: was expecting only ICD 9 or ICD 10 rows, got:",
                    row["code_system_name"],
                )
                sys.exit(1)

            # normalize cause_code
            cause_code = normalize_cause_code(row.get("cause_code"))

            # coerce id fields
            bundle_id = to_int_like(row.get("bundle_id"))
            bundle_name = (row.get("bundle_name") or "").strip()
            cause_id = to_int_like(row.get("cause_id"))
            cause_name = (row.get("cause_name") or "").strip()
            rei_id = to_int_like(row.get("rei_id"))
            rei_name = (row.get("rei_name") or "").strip()

            # Validation: row must have either cause_id or rei_id, not both
            has_cause = bool(cause_id)
            has_rei = bool(rei_id)
            if has_cause and has_rei:
                print(f"Invalid row: both cause_id and rei_id present: {row}")
                sys.exit(1)
            if not has_cause and not has_rei:
                # Nothing to categorize; skip
                continue

            target = None
            if has_cause:
                # ensure key exists
                if cause_id not in causes:
                    causes[cause_id] = {"name": cause_name, "bundles": {}}
                target = causes[cause_id]
            else:
                if rei_id not in reis:
                    reis[rei_id] = {"name": rei_name, "bundles": {}}
                target = reis[rei_id]

            # Add bundle entry
            bundles = target["bundles"]
            if bundle_id not in bundles:
                bundles[bundle_id] = {"bundle_name": bundle_name, "cause_codes": set()}
            bundles[bundle_id]["cause_codes"].add(cause_code)
            written += 1

    # Convert sets to sorted lists and prepare JSON serializable objects
    def finalize(d: Dict[str, Dict]) -> Dict[str, Dict]:
        out: Dict[str, Dict] = {}
        for key, info in d.items():
            bundles_out: Dict[str, Dict] = {}
            all_codes = set()
            for b_id, b_info in info["bundles"].items():
                all_codes.update(b_info["cause_codes"])
                bundles_out[b_id] = {
                    "bundle_name": b_info["bundle_name"],
                    "cause_codes": sorted(list(b_info["cause_codes"])),
                    "code_count": len(b_info["cause_codes"]),
                }
            out[key] = {
                "name": info.get("name", ""),
                "bundles": bundles_out,
                "code_count": len(all_codes),
            }
        return out

    causes_out = finalize(causes)
    reis_out = finalize(reis)

    return written, skipped, causes_out, reis_out


def main():
    repo_root = Path(__file__).resolve().parents[2]
    input_dir = repo_root / "_data" / "gbd"
    input_dir.mkdir(parents=True, exist_ok=True)
    input_file = input_dir / "full_map_34.csv"
    if not input_file.exists():
        print(f"Input file not found: {input_file}")
        print("You need to find it and put it in the _data/gbd/ directory.")
        sys.exit(1)

    written, skipped, causes_out, reis_out = convert(input_file, None)

    static_dir = repo_root / "static"
    static_dir.mkdir(parents=True, exist_ok=True)

    causes_path = static_dir / "causes.json"
    with causes_path.open("w", encoding="utf-8") as fh:
        json.dump(causes_out, fh, ensure_ascii=False, indent=2)
    print(f"Wrote causes to {causes_path} ({len(causes_out)} keys)")

    reis_path = static_dir / "reis.json"
    with reis_path.open("w", encoding="utf-8") as fh:
        json.dump(reis_out, fh, ensure_ascii=False, indent=2)
    print(f"Wrote reis to {reis_path} ({len(reis_out)} keys)")

    print(f"Processed {written} rows; skipped {skipped} ICD9 rows")
    return 0


if __name__ == "__main__":
    main()
