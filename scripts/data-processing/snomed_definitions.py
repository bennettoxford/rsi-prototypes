#!/usr/bin/env python3
"""Download and extract SNOMED CT Clinical description files (UK and international)
and produce a JSON file mapping conceptId to a single preferred term.

Usage:
  TRUD_API_KEY must be set in the environment

This script will:
 - Call the TRUD releases API to find the latest release
 - Download the release archive (unless already present in _data/snomed_clinical/)
 - Extract files in the "Full" folders containing "sct2_Description" into _data/snomed_clinical/
 - Validate file structure, sorting, and contents
 - Produce JSON mapping conceptId -> term and a brotli-compressed .br in the app static folder
"""

from __future__ import annotations

import brotli
import csv
import json
import os
import re
import sys
import urllib.request
from datetime import datetime
from dotenv import load_dotenv
from pathlib import Path
from typing import Dict, List, Tuple
import zipfile


TRUD_RELEASES_URL = (
    "https://isd.digital.nhs.uk/trud/api/v1/keys/{key}/items/101/releases"
)


def get_releases(trud_key: str) -> List[dict]:
    url = TRUD_RELEASES_URL.format(key=trud_key)
    with urllib.request.urlopen(url) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Failed to fetch releases: {resp.status}")
        data = resp.read()
    return json.loads(data)


def latest_release_archive(releases: List[dict]) -> Tuple[str, str]:
    # releases is expected to have 'releases' array
    arr = releases.get("releases") if isinstance(releases, dict) else None
    if not arr:
        raise RuntimeError("No releases array found in TRUD response")

    # Find max by releaseDate YYYY-MM-DD
    def date_for(r: dict) -> datetime:
        d = r.get("releaseDate")
        return datetime.strptime(d, "%Y-%m-%d")

    arr_sorted = sorted(arr, key=date_for)
    latest = arr_sorted[-1]
    archive_url = latest.get("archiveFileUrl")
    if not archive_url:
        raise RuntimeError("Latest release has no archiveFileUrl")
    # derive filename
    filename = os.path.basename(archive_url.split("?", 1)[0])
    return archive_url, filename


def download_if_missing(url: str, target: Path) -> Path:
    if target.exists():
        return target
    # download to temp then move
    with urllib.request.urlopen(url) as resp:
        if resp.status != 200:
            raise RuntimeError(f"Download failed: {resp.status}")
        data = resp.read()
    target.write_bytes(data)
    return target


def extract_description_files(zip_path: Path, out_dir: Path) -> List[Path]:
    found = []
    with zipfile.ZipFile(zip_path, "r") as z:
        for zi in z.infolist():
            # normalized path contains '/Full/' and filename contains 'sct2_Description'
            name = zi.filename
            if "/Full/" in name and "sct2_Description" in os.path.basename(name):
                target = out_dir / os.path.basename(name)
                with z.open(zi) as src, open(target, "wb") as dst:
                    dst.write(src.read())
                found.append(target)
    return found


def validate_and_build(def_files: List[Path]) -> Dict[str, str]:
    if len(def_files) != 4:
        raise RuntimeError(
            f"Expected 4 description files, found {len(def_files)}: {def_files}"
        )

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

        header = rows[0]
        expected = {
            0: "id",
            1: "effectivetime",
            2: "active",
            4: "conceptid",
            6: "typeid",
            7: "term",
        }
        if len(header) >= 8:
            ok = True
            for idx, name in expected.items():
                if header[idx].strip().lower() != name:
                    ok = False
                    break
            if not ok:
                raise RuntimeError(f"File {f} has invalid header: {header}")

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


def write_outputs(result: Dict[str, str], local_out: Path, static_out: Path) -> None:
    local_out.parent.mkdir(parents=True, exist_ok=True)
    static_out.parent.mkdir(parents=True, exist_ok=True)

    print(f"Writing {len(result)} concept terms to {local_out}...")
    with open(local_out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    # write brotli compressed
    print(f"Writing brotli-compressed output to {static_out}...")
    data = json.dumps(result, ensure_ascii=False).encode("utf-8")
    compressed = brotli.compress(data)
    with open(static_out, "wb") as f:
        f.write(compressed)


def main() -> int:
    repo_root = Path(__file__).resolve().parents[2]
    load_dotenv(repo_root / ".env")

    trud_key = os.environ.get("TRUD_API_KEY")
    if not trud_key:
        print(
            "TRUD_API_KEY must be set as an environment variable",
            file=sys.stderr,
        )
        return 2

    local_data_dir = repo_root / "_data" / "snomed_clinical"
    local_data_dir.mkdir(parents=True, exist_ok=True)

    # get releases
    releases = get_releases(trud_key)
    archive_url, filename = latest_release_archive(releases)
    zip_target = local_data_dir / filename

    print(f"Using archive: {archive_url}")
    if not zip_target.exists():
        print(f"Downloading to {zip_target}...")
        download_if_missing(archive_url, zip_target)
    else:
        print(f"Archive already exists at {zip_target}, skipping download")

    # extract description files
    desc_files = extract_description_files(zip_target, local_data_dir)
    print("Extracted description files:")
    print("\n".join(f"- {p}" for p in desc_files))

    result = validate_and_build(desc_files)
    print(f"Collected {len(result)} concept terms")

    local_out = local_data_dir / "snomed-ct-single-definitions.json"
    static_out = repo_root / "static" / "snomed-ct-single-definitions.json.br"
    write_outputs(result, local_out, static_out)
    print(f"Wrote {local_out} and {static_out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
