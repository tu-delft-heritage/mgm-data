"""
Set the ``rights`` of every canvas in all IIIF manifests (``*.json``) in a folder.

Usage:
    python scripts/rights_for_canvas.py <folder> [--rights URL]
"""

import argparse
import json
from pathlib import Path

RIGHTS = "http://creativecommons.org/licenses/by-nc-nd/4.0/"


def set_canvas_rights(folder: str | Path, rights: str = RIGHTS) -> int:
    """
    Load each json file in [folder], set ``rights`` on every item (canvas), and write it back.

    :return: number of files updated
    """
    updated = 0
    for path in sorted(Path(folder).glob("*.json")):
        with open(path, encoding="utf-8") as f:
            manifest = json.load(f)

        for item in manifest.get("items", []):
            item["rights"] = rights

        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=4, ensure_ascii=False)
        updated += 1
    return updated


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--folder", default='/Users/molan/Local Files/heritage.tudelft.nl/apps/iiif/manifests/projects/mgm-hier-collecties/objects/excursiegidsen', help="folder containing the manifest json files")
    parser.add_argument("--rights", default=RIGHTS, help="rights URI to set on each canvas")
    args = parser.parse_args()

    n = set_canvas_rights(args.folder, args.rights)
    print(f"Updated {n} files in {args.folder}")


if __name__ == "__main__":
    main()
