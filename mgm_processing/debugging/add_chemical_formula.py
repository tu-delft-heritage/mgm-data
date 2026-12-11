"""Add an empty "Chemical formula" metadata field to every IIIF manifest in a folder.

The field is inserted directly above the "Rights" entry, i.e. below the
Nickel-Strunz classification when a manifest has one:

    label: nl "Chemische formule" / en "Chemical formula"
    value: language "none", empty string

The script is idempotent: manifests that already have the field are skipped.

Usage:
    python -m mgm_processing.debugging.add_chemical_formula output/manifests/gowan
    python -m mgm_processing.debugging.add_chemical_formula output/manifests --recursive
    python -m mgm_processing.debugging.add_chemical_formula output/manifests -r --dry-run
"""
import argparse
import json
from pathlib import Path

LABEL_NL = "Chemische formule"
LABEL_EN = "Chemical formula"
RIGHTS_LABELS = {"Rechten", "Rights"}


def make_field() -> dict:
    return {
        "label": {"nl": [LABEL_NL], "en": [LABEL_EN]},
        "value": {"none": [""]},
    }


def _labels(entry: dict) -> set:
    return {text for texts in entry.get("label", {}).values() for text in texts}


def add_chemical_formula(manifest: dict) -> str:
    """Insert the field in place. Returns 'added', 'exists', 'no_rights' or 'not_manifest'."""
    metadata = manifest.get("metadata")
    if manifest.get("type") != "Manifest" or not isinstance(metadata, list):
        return "not_manifest"

    if any(LABEL_EN in _labels(m) or LABEL_NL in _labels(m) for m in metadata):
        return "exists"

    for i, entry in enumerate(metadata):
        if _labels(entry) & RIGHTS_LABELS:
            metadata.insert(i, make_field())
            return "added"
    return "no_rights"


def detect_indent(text: str) -> int:
    """Indent width of the first indented line, so files are rewritten in their own style."""
    for line in text.splitlines()[1:]:
        stripped = line.lstrip(" ")
        if stripped:
            return len(line) - len(stripped) or 2
    return 2


def process_folder(folder: Path, recursive: bool = False, dry_run: bool = False) -> dict:
    files = sorted(folder.rglob("*.json") if recursive else folder.glob("*.json"))
    counts = {"added": 0, "exists": 0, "no_rights": 0, "not_manifest": 0, "error": 0}

    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
            manifest = json.loads(text)
        except (OSError, json.JSONDecodeError) as e:
            print(f"ERROR     {path}: {e}")
            counts["error"] += 1
            continue

        if not isinstance(manifest, dict):
            counts["not_manifest"] += 1
            continue

        result = add_chemical_formula(manifest)
        counts[result] += 1

        if result == "no_rights":
            print(f"NO RIGHTS {path}: no Rights field found, skipped")
        elif result == "added" and not dry_run:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(manifest, f, indent=detect_indent(text), ensure_ascii=False)

    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="folder containing manifest .json files")
    parser.add_argument("-r", "--recursive", action="store_true", help="also process subfolders")
    parser.add_argument("--dry-run", action="store_true", help="report what would change without writing")
    args = parser.parse_args()

    if not args.folder.is_dir():
        parser.error(f"{args.folder} is not a folder")

    counts = process_folder(args.folder, args.recursive, args.dry_run)
    prefix = "[dry run] " if args.dry_run else ""
    print(f"{prefix}added: {counts['added']}, already present: {counts['exists']}, "
          f"no Rights field: {counts['no_rights']}, not a manifest: {counts['not_manifest']}, "
          f"errors: {counts['error']}")


if __name__ == "__main__":
    main()
