#!/usr/bin/env python3
"""Generate a JSON mapping of SNOMED concept id -> usage count.

Reads the tab-separated file SNOMED code usage file: _data/snomed_usage/SNOMED_code_usage_20XX-XX.txt
and writes a brotli compressed JSON object to static/snomed_usage.json.br

You will need to download the SNOMED code usage file from NHS Digital:
https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care

Usage:
  ./scripts/generate_snomed_usage_json.py
"""

import brotli
import csv
import json
import os
import sys
from pathlib import Path


def parse_usage_file(inpath):
    usage = {}
    with open(inpath, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f, delimiter="\t")
        for row in reader:
            # support a few common header names
            cid = row.get("SNOMED_Concept_ID").strip()
            usage_val = row.get("Usage").strip()
            if not cid:
                print(f"Row with no SNOMED_Concept_ID: {row}")
                sys.exit(1)
            if usage_val == "*":
                usage[cid] = "<5"
            else:
                try:
                    val = int(usage_val)
                except Exception:
                    try:
                        val = int(str(usage_val).replace(",", ""))
                    except Exception:
                        print(f"Invalid usage value for {cid}: {usage_val}")
                        sys.exit(1)
                usage[cid] = val
    return usage


def write_json(usage, outpath):
    with open(outpath, "w", encoding="utf-8") as f:
        json.dump(usage, f, indent=0, separators=(",", ":"), ensure_ascii=False)


def main():
    # get input file from _data/snomed_usage
    # get the most recent of the form SNOMED_code_usage_20XX-XX.txt
    repo_root = Path(__file__).resolve().parents[2]
    usage_dir = repo_root / "_data" / "snomed_usage"
    usage_dir.mkdir(parents=True, exist_ok=True)
    usage_files = [f for f in os.listdir(usage_dir) if "SNOMED_code_usage_" in f]
    if not usage_files:
        print(
            "No usage files found. You need to download a SNOMED_code_usage_20XX-XX.txt file from "
            "https://digital.nhs.uk/data-and-information/publications/statistical/mi-snomed-code-usage-in-primary-care "
            "and place it in _data/snomed_usage"
        )
        raise SystemExit(1)
    file = os.path.join(usage_dir, usage_files[-1])

    usage = parse_usage_file(file)
    write_json(usage, usage_dir / "snomed_usage.json")
    print(f"Wrote {len(usage)} entries to {usage_dir / 'snomed_usage.json'}")

    print("Writing brotli-compressed version...")
    outpath = repo_root / "static" / "snomed_usage.json.br"
    data = json.dumps(usage, ensure_ascii=False).encode("utf-8")
    compressed = brotli.compress(data)
    with open(outpath, "wb") as f:
        f.write(compressed)
    print(f"Wrote brotli-compressed version to {outpath} ({len(compressed)} bytes)")


if __name__ == "__main__":
    main()
