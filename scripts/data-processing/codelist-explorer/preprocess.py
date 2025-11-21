#!/usr/bin/env python3
"""
Preprocessing script for codelist-explorer data.

This script processes the raw data files (ehrql_codelists.json, rsi-codelists-analysis.json,
and jobs CSV) into the exact format needed by the frontend, eliminating all client-side
processing.

The files originate from:
- ehrql_codelists.json: From a script in the https://github.com/bennettoxford/opensafely-variable-survey repository.
- rsi-codelists-analysis.json: Exported from opencodelists via a django management command: https://github.com/opensafely-core/opencodelists/commit/a8779591ff3f6aaace8c54a8cc42f2fcd076a607
- Jobs CSV: Exported from Grafana - https://dashboards.opensafely.org/d/joq8lpp/team-rsi-job-request-export?orgId=1&from=now-6h&to=now&timezone=browser

By default, outputs a readable json file for git diffing and a Brotli-compressed file for production.
"""

import brotli
import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def parse_csv_file(csv_path: Path) -> list[dict]:
    with open(csv_path, "r") as f:
        reader = csv.DictReader(f)
        rows = []
        for row in reader:
            # Strip whitespace and quotes from values
            cleaned_row = {k: v.strip().strip('"') for k, v in row.items()}
            rows.append(cleaned_row)
        return rows


def process_codelist_data(
    codelists_json: dict, rsi_data: list, jobs_data: list
) -> dict:
    """
    Process raw data into the exact format needed by the frontend.
    """

    print("Building RSI metadata maps...")
    rsi_metadata_map = {}
    rsi_codelist_metadata = {}

    # Build RSI metadata lookups
    for codelist in rsi_data:
        name = codelist.get("name", "")
        owner = codelist.get("owner", "")
        coding_system = codelist.get("coding_system", "")

        # Normalize slug
        normalized_slug = (codelist.get("slug", "") or "").strip("/")
        if normalized_slug:
            rsi_codelist_metadata[normalized_slug] = codelist

        for version in codelist.get("versions", []):
            version_data = {
                **version,
                "name": name,
                "owner": owner,
                "coding_system": coding_system,
            }

            # Key by full slug (most reliable)
            if version.get("slug"):
                rsi_metadata_map[version["slug"]] = version_data

            # Also key by hash for fallback
            if version.get("hash"):
                rsi_metadata_map[version["hash"]] = version_data

    # Hard-coded renames
    if "opensafely/chronic-kidney-disease/2020-04-14" not in rsi_metadata_map:
        if "opensafely/renal-replacement-therapy/2020-04-14" in rsi_metadata_map:
            rsi_metadata_map["opensafely/chronic-kidney-disease/2020-04-14"] = (
                rsi_metadata_map["opensafely/renal-replacement-therapy/2020-04-14"]
            )

    print("Processing codelist signatures...")
    codelists_map = {}

    # Process signatures to extract codelist info
    signatures = codelists_json.get("signatures", {})
    for hash_id, sig_data in signatures.items():
        for file_name, variables in sig_data.items():
            for var_name, codelists in variables.items():
                for cl in codelists:
                    if not isinstance(cl, list) or len(cl) == 0 or not cl[0]:
                        continue

                    full_slug = str(cl[0])
                    parts = [p for p in full_slug.split("/") if p]

                    if len(parts) < 3:
                        continue

                    base_slug = "/" + "/".join(parts[:-1])
                    tag = parts[-1]

                    # Initialize codelist if not exists
                    if base_slug not in codelists_map:
                        codelists_map[base_slug] = {
                            "baseSlug": base_slug,
                            "versions": {},
                        }

                    # Initialize version if not exists
                    if tag not in codelists_map[base_slug]["versions"]:
                        codelists_map[base_slug]["versions"][tag] = {
                            "tag": tag,
                            "fullSlug": full_slug,
                            "hashes": set(),
                            "repos": set(),
                            "commits": set(),
                            "variables": set(),
                            "repoVariables": defaultdict(set),
                        }

                    # Add hash and variable
                    codelists_map[base_slug]["versions"][tag]["hashes"].add(hash_id)
                    codelists_map[base_slug]["versions"][tag]["variables"].add(var_name)

    print("Mapping repos/commits to versions...")
    # Map repos/commits via hashes
    projects = codelists_json.get("projects", {})
    for project_name, commits in projects.items():
        for commit_sha, hash_id in commits.items():
            # Find codelists used by this hash
            if hash_id not in signatures:
                continue

            sig_data = signatures[hash_id]
            for file_name, variables in sig_data.items():
                for var_name, codelists in variables.items():
                    for cl in codelists:
                        if not isinstance(cl, list) or len(cl) == 0 or not cl[0]:
                            continue

                        full_slug = str(cl[0])
                        parts = [p for p in full_slug.split("/") if p]

                        if len(parts) < 3:
                            continue

                        base_slug = "/" + "/".join(parts[:-1])
                        tag = parts[-1]

                        if (
                            base_slug in codelists_map
                            and tag in codelists_map[base_slug]["versions"]
                        ):
                            version = codelists_map[base_slug]["versions"][tag]
                            version["repos"].add(project_name)
                            version["commits"].add(commit_sha)
                            version["repoVariables"][project_name].add(var_name)

    print("Processing job data and calculating dates...")
    # Build job lookup by repo/commit (for matching to versions)
    job_lookup = defaultdict(list)
    for job in jobs_data:
        # Extract repo from URL (from JavaScript lines 378-379)
        url = job.get("url", "")
        repo = (
            url.replace("https://github.com/", "")
            .replace("http://github.com/", "")
            .rstrip("/")
        )
        commit = job.get("sha", "").lower()
        created_at = job.get("created_at", "")

        if repo and commit and created_at:
            try:
                # Parse ISO date
                date = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                job_lookup[f"{repo}|{commit}"].append(date)
            except (ValueError, AttributeError):
                pass

    print("Building final codelist structure...")
    result_codelists = []

    for base_slug, codelist_data in codelists_map.items():
        # Parse org/user and codelist name (from JavaScript lines 413-453)
        slug_parts = [p for p in base_slug.split("/") if p]
        org_user = ""
        org_user_link = ""
        codelist_link = ""
        is_user = False
        codelist_name = base_slug.split("/").pop() if "/" in base_slug else base_slug

        if len(slug_parts) >= 2:
            if slug_parts[0] == "user" and len(slug_parts) >= 3:
                # /user/{user_name}/{codelist_name}
                org_user = slug_parts[1]
                codelist_name = slug_parts[2]
                org_user_link = f"https://www.opencodelists.org/users/{org_user}/"
                codelist_link = (
                    f"https://www.opencodelists.org/users/{org_user}/{codelist_name}/"
                )
                is_user = True
            else:
                # /{org_name}/{codelist_name}
                org_user = slug_parts[0]
                codelist_name = slug_parts[1]
                org_user_link = f"https://www.opencodelists.org/codelist/{org_user}/"
                codelist_link = f"https://www.opencodelists.org/codelist/{org_user}/{codelist_name}/"

        # Get codelist metadata from RSI
        normalized_base_slug = base_slug.strip("/")
        codelist_metadata = rsi_codelist_metadata.get(normalized_base_slug, {})
        metadata_owner = codelist_metadata.get("owner", "")
        codelist_display_name = codelist_metadata.get("name", codelist_name)
        org_display_name = (
            metadata_owner if metadata_owner else (org_user if org_user else "N/A")
        )

        # Get coding system
        coding_system = codelist_metadata.get("coding_system")

        versions_list = []
        all_repos = set()
        all_variables = set()

        # Iterate versions in sorted order by tag to ensure deterministic output
        for tag in sorted(codelist_data["versions"].keys()):
            v = codelist_data["versions"][tag]
            # Sort lists to ensure deterministic output
            version_repos = sorted(list(v["repos"]))
            version_commits = sorted(list(v["commits"]))
            version_variables = sorted(list(v["variables"]))

            all_repos.update(version_repos)
            all_variables.update(version_variables)

            # Calculate job dates for each repo (from JavaScript lines 361-395)
            repo_job_data = []
            for repo in version_repos:
                # Get variables for this repo
                repo_vars = sorted(v["repoVariables"].get(repo, set()))

                # Find jobs that match this repo and any of this version's commits
                repo_job_dates = []
                for commit in version_commits:
                    key = f"{repo}|{commit.lower()}"
                    if key in job_lookup:
                        repo_job_dates.extend(job_lookup[key])

                repo_job_data.append(
                    {
                        "repo": repo,
                        "variables": repo_vars,
                        "firstJobUse": min(repo_job_dates).isoformat()
                        if repo_job_dates
                        else None,
                        "lastJobUse": max(repo_job_dates).isoformat()
                        if repo_job_dates
                        else None,
                    }
                )

            # Ensure deterministic ordering of repoJobData: by repo, then variables, then first/last job use
            repo_job_data.sort(
                key=lambda rd: (
                    rd.get("repo", ""),
                    ",".join(rd.get("variables", [])),
                    rd.get("firstJobUse") or "",
                    rd.get("lastJobUse") or "",
                )
            )

            # Calculate overall job dates for this version (from JavaScript lines 397-405)
            matching_job_dates = []
            for repo in version_repos:
                for commit in version_commits:
                    key = f"{repo}|{commit.lower()}"
                    if key in job_lookup:
                        matching_job_dates.extend(job_lookup[key])

            # Get version metadata from RSI (from JavaScript lines 407-410)
            normalized_slug = v["fullSlug"].strip("/")
            version_meta = rsi_metadata_map.get(normalized_slug, {})
            if not version_meta:
                # Fallback 1: tag may actually be the version hash (e.g. creatinine-level case)
                version_meta = rsi_metadata_map.get(tag, {}) or version_meta
            if not version_meta:
                # Fallback 2: use first signature hash (legacy behavior)
                first_hash = next(iter(v["hashes"]), None) if v["hashes"] else None
                if first_hash:
                    version_meta = rsi_metadata_map.get(first_hash, {})

            # If we didn't find coding system at codelist level, get from version
            if not coding_system and version_meta.get("coding_system"):
                coding_system = version_meta.get("coding_system")

            versions_list.append(
                {
                    "tag": tag,
                    "fullSlug": v["fullSlug"],
                    "repos": version_repos,
                    "repoJobData": repo_job_data,
                    "commits": version_commits,
                    "variables": len(version_variables),
                    "firstJobUse": min(matching_job_dates).isoformat()
                    if matching_job_dates
                    else None,
                    "lastJobUse": max(matching_job_dates).isoformat()
                    if matching_job_dates
                    else None,
                    "created_at": version_meta.get("created_at"),
                    "updated_at": version_meta.get("updated_at"),
                    "status": version_meta.get("status"),
                    "coding_system": version_meta.get("coding_system"),
                    "coding_system_release": version_meta.get("coding_system_release"),
                }
            )

        # Ensure versionsList is sorted by tag (already built in tag order above)
        result_codelists.append(
            {
                "baseSlug": base_slug,
                "name": codelist_display_name,
                "orgUser": org_user,
                "orgUserLink": org_user_link,
                "orgDisplayName": org_display_name,
                "isUser": is_user,
                "codingSystem": coding_system or "Unknown",
                "codelistLink": codelist_link,
                "versions": len(versions_list),
                "variables": len(all_variables),
                "repos": len(all_repos),
                "versionsList": versions_list,
            }
        )

    print(f"Processed {len(result_codelists)} codelists")

    # Sort top-level codelists by baseSlug for deterministic ordering
    result_codelists = sorted(result_codelists, key=lambda cl: cl.get("baseSlug", ""))

    return {
        "codelists": result_codelists,
        "generated_at": codelists_json["generated_at"],
        "stats": {
            "total_codelists": len(result_codelists),
            "total_versions": sum(cl["versions"] for cl in result_codelists),
            "total_repos": len(
                set(
                    repo
                    for cl in result_codelists
                    for v in cl["versionsList"]
                    for repo in v["repos"]
                )
            ),
            "total_variables": len(
                set(
                    var
                    for cl in result_codelists
                    for v in cl["versionsList"]
                    for rd in v["repoJobData"]
                    for var in rd["variables"]
                )
            ),
        },
    }


def main():
    # Paths
    script_dir = Path(__file__).parent
    output_dir = script_dir.parent.parent.parent / "static"
    output_dir.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("Codelist Explorer - Data Preprocessing")
    print("=" * 70)
    print()

    # Load source files
    print("Loading source files...")
    codelists_path = script_dir / "ehrql_codelists.json"
    rsi_path = script_dir / "rsi-codelists-analysis.json"

    # Detect jobs file(s)
    # Look for files matching the export pattern
    candidates = sorted(script_dir.glob("All*jobs-data*.csv"))

    if not candidates:
        raise SystemExit(
            "No jobs CSV files found matching 'All.jobs-data*.csv' in data directory"
        )

    if len(candidates) == 1:
        jobs_path = candidates[0]
    else:
        # Multiple candidates found
        print("Multiple jobs CSV files found:")
        for i, p in enumerate(candidates, start=1):
            try:
                mtime = datetime.fromtimestamp(p.stat().st_mtime).isoformat()
            except Exception:
                mtime = "unknown"
            size_mb = p.stat().st_size / 1024 / 1024
            print(f"  {i}) {p.name} — {size_mb:.2f} MB — modified: {mtime}")

        # Prompt user to pick
        while True:
            choice = input(
                f"Select the file to use [1-{len(candidates)}] (default 1): "
            ).strip()
            if choice == "":
                jobs_path = candidates[0]
                break
            if not choice.isdigit():
                print("Please enter a number")
                continue
            idx = int(choice)
            if 1 <= idx <= len(candidates):
                jobs_path = candidates[idx - 1]
                break
            print("Choice out of range")

    with open(codelists_path, "r") as f:
        codelists_json = json.load(f)
    print(
        f"  ✓ {codelists_path.name} ({codelists_path.stat().st_size / 1024 / 1024:.1f} MB)"
    )

    with open(rsi_path, "r") as f:
        rsi_data = json.load(f)
    print(f"  ✓ {rsi_path.name} ({rsi_path.stat().st_size / 1024 / 1024:.1f} MB)")

    jobs_data = parse_csv_file(jobs_path)
    print(
        f"  ✓ {jobs_path.name} ({len(jobs_data)} rows, {jobs_path.stat().st_size / 1024 / 1024:.1f} MB)"
    )
    print()

    # Process data
    result = process_codelist_data(codelists_json, rsi_data, jobs_data)

    print()
    print("Statistics:")
    print(f"  Codelists: {result['stats']['total_codelists']:,}")
    print(f"  Versions: {result['stats']['total_versions']:,}")
    print(f"  Repositories: {result['stats']['total_repos']:,}")
    print(f"  Variables: {result['stats']['total_variables']:,}")
    print()

    # First write to uncompressed file to allow git diffs
    uncompressed_path = output_dir / "codelist-explorer-data.json"
    print(f"Writing output JSON to {uncompressed_path}...")
    with open(uncompressed_path, "w") as f:
        # Write readable JSON with stable key ordering for deterministic diffs
        json.dump(result, f, indent=2, sort_keys=True)

    output_size = uncompressed_path.stat().st_size
    print(f"  ✓ Written: {output_size:,} bytes ({output_size / 1024 / 1024:.2f} MB)")

    # Then write brotli compressed version for production use
    compressed_path = output_dir / "codelist-explorer-data.json.br"
    print(f"Writing Brotli-compressed file to {compressed_path}...")
    # Compress with quality 11 (maximum)
    # Compact JSON with stable key ordering for deterministic output
    json_str = json.dumps(result, separators=(",", ":"), sort_keys=True)
    json_bytes = json_str.encode("utf-8")
    compressed = brotli.compress(json_bytes, quality=11)
    with open(compressed_path, "wb") as f:
        f.write(compressed)
    output_size = len(compressed)
    original_size = len(json_bytes)
    ratio = (1 - output_size / original_size) * 100

    print(
        f"  ✓ Original: {original_size:,} bytes ({original_size / 1024 / 1024:.2f} MB)"
    )
    print(f"  ✓ Compressed: {output_size:,} bytes ({output_size / 1024 / 1024:.2f} MB)")
    print(f"  ✓ Savings: {ratio:.1f}%")
    print()

    # Calculate original total size for comparison
    original_total = sum(
        [
            codelists_path.stat().st_size,
            rsi_path.stat().st_size,
            jobs_path.stat().st_size,
        ]
    )

    print("Comparison:")
    print(
        f"  Original files total: {original_total:,} bytes ({original_total / 1024 / 1024:.2f} MB)"
    )
    print(
        f"  Preprocessed output: {output_size:,} bytes ({output_size / 1024 / 1024:.2f} MB)"
    )
    print(f"  Size reduction: {(1 - output_size / original_total) * 100:.1f}%")
    print()
    print("=" * 70)
    print("✓ Preprocessing complete!")
    print("=" * 70)


if __name__ == "__main__":
    main()
