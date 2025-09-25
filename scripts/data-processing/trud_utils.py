import json
import os
import re
import sys
import urllib.request
import zipfile
from datetime import datetime
from dotenv import load_dotenv
from pathlib import Path
from typing import List, Tuple


TRUD_RELEASES_URL = (
    "https://isd.digital.nhs.uk/trud/api/v1/keys/{key}/items/{item_id}/releases"
)


def get_releases(trud_key: str, item_id: str) -> List[dict]:
    url = TRUD_RELEASES_URL.format(key=trud_key, item_id=item_id)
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


def extract_files(zip_path: Path, out_dir: Path, file_regex: str) -> List[Path]:
    found = []
    with zipfile.ZipFile(zip_path, "r") as z:
        for zi in z.infolist():
            name = zi.filename
            if re.search(file_regex, name):
                target = out_dir / os.path.basename(name)
                with z.open(zi) as src, open(target, "wb") as dst:
                    dst.write(src.read())
                found.append(target)
    return found


def get_trud_files_no_validation(item_id: str, file_regex: str) -> List[Path]:
    repo_root = Path(__file__).resolve().parents[2]
    load_dotenv(repo_root / ".env")

    trud_key = os.environ.get("TRUD_API_KEY")
    if not trud_key:
        print(
            "TRUD_API_KEY must be set as an environment variable",
            file=sys.stderr,
        )
        return 2

    local_data_dir = repo_root / "_data" / f"trud_item_{item_id}"
    local_data_dir.mkdir(parents=True, exist_ok=True)

    # get releases
    releases = get_releases(trud_key, item_id)
    archive_url, filename = latest_release_archive(releases)
    zip_target = local_data_dir / filename

    # Parse the archive URL (uk_sct2cl_40.4.0_20250730000001Z.zip) to get:
    # - the version (40.4.0)
    # - the release date (2025-07-30)
    m = re.search(r"uk_sct2cl_(\d+\.\d+\.\d+)_([0-9]{8})[0-9]+Z\.zip$", filename)
    if m:
        version = m.group(1)
        date_str = m.group(2)
        print(f"Latest release: version {version}, date {date_str}")
    else:
        print(f"Could not parse version and date from filename: {filename}")
        sys.exit(1)

    print(f"Using archive: {archive_url}")
    if not zip_target.exists():
        print(f"Downloading to {zip_target}...")
        download_if_missing(archive_url, zip_target)
    else:
        print(f"Archive already exists at {zip_target}, skipping download")

    # extract description files
    files = extract_files(zip_target, local_data_dir, file_regex)
    print("Extracted the following files:")
    print("\n".join(f"- {p}" for p in files))

    return version, date_str, local_data_dir, files


def validate_header(files: List[Path], expected_header: dict) -> None:
    for f in files:
        with open(f, "r", encoding="utf-8") as fh:
            header = fh.readline()
            cols = header.strip().split("\t")
            ok = True
            for idx, name in expected_header.items():
                if cols[idx].strip().lower() != name:
                    ok = False
                    print(
                        f"File {f} has invalid header at column {idx}: expected '{name}', found '{cols[idx]}'"
                    )
                    break
            if not ok:
                sys.exit(1)


def get_trud_files(
    item_id: str, file_regex: str, expected_file_count: int, expected_header: dict
) -> Tuple[Path, List[Path]]:
    version, date_str, local_data_dir, files = get_trud_files_no_validation(
        item_id=item_id, file_regex=file_regex
    )
    if len(files) != expected_file_count:
        print(f"Expected {expected_file_count} description files, found {len(files)}.")
        sys.exit(1)

    validate_header(files, expected_header)

    return version, date_str, local_data_dir, files
