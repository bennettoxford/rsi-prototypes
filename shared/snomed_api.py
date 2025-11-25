from flask import Blueprint, current_app, jsonify, request
from pathlib import Path
import json
import brotli

snomed_bp = Blueprint("shared_snomed", __name__)


# Lazy-loaded cache for SNOMED definitions
_SNOMED_DEFINITIONS = None


# We maintain a JSON file that maps SNOMED conceptIds to a single preferred term. This is
# produced by the snomed_definitions.py script in scripts/data-processing, which processes
# the official SNOMED CT distribution files to extract a single preferred term for each
# conceptId. This is a simplified approach to allow fast lookups without needing a full
# database or complex search. The JSON file is stored in the app's static directory
def _load_snomed_definitions():
    global _SNOMED_DEFINITIONS
    if _SNOMED_DEFINITIONS is not None:
        return _SNOMED_DEFINITIONS

    repo_root = Path(current_app.root_path)
    static_json = repo_root / "static" / "snomed-ct-single-definitions.json"
    static_br = repo_root / "static" / "snomed-ct-single-definitions.json.br"

    if static_json.exists():
        with open(static_json, "r", encoding="utf-8") as f:
            _SNOMED_DEFINITIONS = json.load(f)
            return _SNOMED_DEFINITIONS

    if static_br.exists():
        with open(static_br, "rb") as f:
            data = f.read()
        try:
            decompressed = brotli.decompress(data)
            _SNOMED_DEFINITIONS = json.loads(decompressed.decode("utf-8"))
            return _SNOMED_DEFINITIONS
        except Exception:
            _SNOMED_DEFINITIONS = {}
            return _SNOMED_DEFINITIONS

    _SNOMED_DEFINITIONS = {}
    return _SNOMED_DEFINITIONS


@snomed_bp.route("/", methods=["POST"])
def snomed_batch_lookup():
    """
    Batch lookup of SNOMED concept IDs to preferred terms.
    Expects a JSON array of concept IDs in the request body.
    """
    if not request.is_json:
        return jsonify({"ok": False, "error": "Expected application/json"}), 400

    data = request.get_json()
    if not isinstance(data, list) or not all(isinstance(c, str) for c in data):
        return jsonify({"ok": False, "error": "Expected a list of strings"}), 400

    s_defs = _load_snomed_definitions()
    # return the definition and active status for each code
    # return is a dict of code -> {"term": str, "active": bool} or None if not found
    results = {
        code: {
            "term": s_defs["conceptTerms"].get(code)
            or s_defs["inactiveConceptTerms"].get(code),
            "active": code in s_defs["conceptTerms"],
        }
        for code in data
    }
    #
    # results = {code: s_defs["conceptTerms"].get(code, False) for code in data}

    return jsonify(
        {
            "ok": True,
            "results": results,
            "snomedVersion": s_defs["version"],
            "releaseDate": s_defs["releaseDate"],
        }
    )


@snomed_bp.route("/<code>")
def snomed_lookup(code: str):
    """
    Lookup a single SNOMED concept ID to its preferred term.
    """
    s_defs = _load_snomed_definitions()
    term = s_defs["conceptTerms"].get(code)
    if term:
        return jsonify(
            {
                "ok": True,
                "conceptId": code,
                "term": term,
                "active": True,
                "snomedVersion": s_defs["version"],
                "releaseDate": s_defs["releaseDate"],
            }
        )
    else:
        term = s_defs["inactiveConceptTerms"].get(code)
        if term:
            return jsonify(
                {
                    "ok": True,
                    "conceptId": code,
                    "term": term,
                    "active": False,
                    "snomedVersion": s_defs["version"],
                    "releaseDate": s_defs["releaseDate"],
                }
            )
    return jsonify({"ok": False, "error": "not found"}), 404
