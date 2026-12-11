"""
Merge pairs of IIIF manifests that live in two different folders.

Given two folders that each contain manifest objects as ``.json`` files, this
module finds the intersection of those folders by filename. For every filename
present in *both* folders it builds a single new manifest that

* contains all of the pictures (canvases) of both input manifests, and
* merges the metadata: identical metadata entries are kept once, entries that
  differ are concatenated into a list of values.

The merged manifests are written to ``output/manifests/merged_<folder1>_<folder2>``.
Two extra files are written into that folder:

* ``_merged_files.json`` - the list of manifests that were created (also the
  return value of :func:`merge_folders`);
* ``_metadata_to_check.json`` - for every merged manifest whose metadata was
  *not* identical across the two folders, the labels and both values, as a
  to-do list for manual checking. The same information is printed while running.
"""

from __future__ import annotations

import argparse
import json
import logging
from copy import deepcopy
from pathlib import Path

from iiif_prezi3 import Manifest, config

config.configs["helpers.auto_fields.AutoLang"].auto_lang = "nl"
logger = logging.getLogger(__name__)

# repo_root/output  --  merge_manifests.py -> manifest_factory -> mgm_processing -> repo root
DEFAULT_OUTPUT_BASE = Path(__file__).resolve().parent.parent.parent / "output" / "manifests"
DEFAULT_ID_PREFIX = "http://localhost:8000/"


# --------------------------------------------------------------------------- #
# metadata / value helpers
# --------------------------------------------------------------------------- #
def _as_langmap(value) -> dict[str, list[str]]:
    """Normalise an IIIF ``value``/``label`` into a ``{lang: [str, ...]}`` map."""
    if isinstance(value, dict):
        return {lang: [str(v) for v in (vals if isinstance(vals, (list, tuple)) else [vals])]
                for lang, vals in value.items()}
    if isinstance(value, (list, tuple)):
        return {"none": [str(v) for v in value]}
    return {"none": [str(value)]}


def _dedup(seq: list[str]) -> list[str]:
    seen: list[str] = []
    for item in seq:
        if item not in seen:
            seen.append(item)
    return seen


def _langmaps_equal(a, b) -> bool:
    return _as_langmap(a) == _as_langmap(b)


def merge_langmap(a, b):
    """Union two IIIF language maps, concatenating the per-language value lists.

    If both sides are equal the original ``a`` is returned unchanged.
    """
    if _langmaps_equal(a, b):
        return a
    lm_a, lm_b = _as_langmap(a), _as_langmap(b)
    langs = list(lm_a) + [lang for lang in lm_b if lang not in lm_a]
    return {lang: _dedup(lm_a.get(lang, []) + lm_b.get(lang, [])) for lang in langs}


def _label_key(entry: dict) -> str:
    """Stable key identifying a metadata entry by its label."""
    return json.dumps(_as_langmap(entry.get("label", {})), sort_keys=True, ensure_ascii=False)


def _label_text(entry: dict) -> str:
    return next(iter(_as_langmap(entry.get("label", {})).values()), ["?"])[0]


def merge_metadata(md1: list[dict], md2: list[dict]) -> tuple[list[dict], list[dict]]:
    """Merge two IIIF ``metadata`` arrays.

    Entries are matched by label. When an entry exists in both manifests and the
    values are identical it is kept once; when the values differ the two value
    lists are concatenated (per language, de-duplicated). Entries that only exist
    on one side are kept as-is.

    Returns the merged metadata and a list of "differences" - one dict per label
    whose values were not identical, with keys ``label``, ``value_1``,
    ``value_2`` and ``merged`` (for a to-do / checking list).
    """
    md1 = md1 or []
    md2 = md2 or []
    by_key: dict[str, dict] = {}
    order: list[str] = []
    differences: list[dict] = []

    for entry in md1:
        key = _label_key(entry)
        by_key[key] = deepcopy(entry)
        order.append(key)

    for entry in md2:
        key = _label_key(entry)
        if key not in by_key:
            by_key[key] = deepcopy(entry)
            order.append(key)
            continue
        existing = by_key[key]
        if _langmaps_equal(existing.get("value"), entry.get("value")):
            continue
        value_1 = deepcopy(existing.get("value"))
        merged_value = merge_langmap(existing.get("value"), entry.get("value"))
        existing["value"] = merged_value
        differences.append({
            "label": _label_text(entry),
            "value_1": value_1,
            "value_2": deepcopy(entry.get("value")),
            "merged": deepcopy(merged_value),
        })

    return [by_key[key] for key in order], differences


# --------------------------------------------------------------------------- #
# manifest merging
# --------------------------------------------------------------------------- #
def _canvas_id(canvas: dict) -> str:
    return canvas.get("id", "")


def merge_manifest_dicts(m1: dict, m2: dict, new_id: str) -> tuple[dict, list[dict]]:
    """Merge two manifest dicts into one.

    * ``items`` (canvases) of both manifests are concatenated; canvases that
      share an ``id`` are only kept once.
    * ``label`` and ``metadata`` are merged with :func:`merge_langmap` /
      :func:`merge_metadata`.
    * ``thumbnail`` falls back to whichever manifest provides one.

    Returns the merged dict and the list of metadata differences (see
    :func:`merge_metadata`); the ``label`` difference, if any, is included with
    label ``"(manifest label)"``.
    """
    merged = deepcopy(m1)
    merged["id"] = new_id

    # all the pictures, de-duplicated by canvas id
    seen_ids = {_canvas_id(c) for c in merged.get("items", [])}
    for canvas in m2.get("items", []):
        if _canvas_id(canvas) not in seen_ids:
            merged.setdefault("items", []).append(deepcopy(canvas))
            seen_ids.add(_canvas_id(canvas))

    differences: list[dict] = []
    if not _langmaps_equal(m1.get("label"), m2.get("label")):
        differences.append({
            "label": "(manifest label)",
            "value_1": deepcopy(m1.get("label")),
            "value_2": deepcopy(m2.get("label")),
            "merged": None,
        })
    merged["label"] = merge_langmap(m1.get("label"), m2.get("label"))
    if differences:
        differences[0]["merged"] = deepcopy(merged["label"])

    merged_md, md_differences = merge_metadata(m1.get("metadata"), m2.get("metadata"))
    if merged_md:
        merged["metadata"] = merged_md
    differences.extend(md_differences)

    if not merged.get("thumbnail") and m2.get("thumbnail"):
        merged["thumbnail"] = deepcopy(m2["thumbnail"])

    return merged, differences


# --------------------------------------------------------------------------- #
# folder level driver
# --------------------------------------------------------------------------- #
def find_intersection(folder1: Path, folder2: Path) -> list[str]:
    """Filenames of ``.json`` manifests present in both folders."""
    names1 = {p.name for p in Path(folder1).glob("*.json")}
    names2 = {p.name for p in Path(folder2).glob("*.json")}
    return sorted(names1 & names2)


def _load(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _render_value(value) -> str:
    """Compact one-line rendering of an IIIF value/label language map."""
    lm = _as_langmap(value)
    return "; ".join(f"{lang}={vals}" for lang, vals in lm.items())


def _print_differences(name: str, differences: list[dict]) -> None:
    print(f"\n[metadata differs] {name}")
    for d in differences:
        print(f"  - {d['label']}")
        print(f"      folder 1 : {_render_value(d['value_1'])}")
        print(f"      folder 2 : {_render_value(d['value_2'])}")
        if d.get("merged") is not None:
            print(f"      merged   : {_render_value(d['merged'])}")


def _print_to_check_summary(to_check: dict[str, list[dict]], check_path: Path) -> None:
    print("\n" + "=" * 70)
    if not to_check:
        print("TO CHECK: none - metadata was identical for every merged manifest.")
        print("=" * 70)
        return
    print(f"TO CHECK - {len(to_check)} merged manifest(s) had non-identical metadata:")
    print("=" * 70)
    for fname, differences in to_check.items():
        labels = ", ".join(d["label"] for d in differences)
        print(f"  [ ] {fname}  ->  {labels}")
    print("=" * 70)
    print(f"Full details written to {check_path}")


def merge_folders(
    folder1: str | Path,
    folder2: str | Path,
    output_base: str | Path = DEFAULT_OUTPUT_BASE,
    id_prefix: str = DEFAULT_ID_PREFIX,
) -> list[str]:
    """Merge every manifest that appears in both ``folder1`` and ``folder2``.

    :param folder1: first folder of manifest ``.json`` files
    :param folder2: second folder of manifest ``.json`` files
    :param output_base: folder in which the ``merged_<f1>_<f2>`` folder is created
    :param id_prefix: prefix used to build the ``id`` of each merged manifest
    :return: list of file names that were created
    """
    folder1, folder2 = Path(folder1), Path(folder2)
    output_base = Path(output_base)

    out_dir_name = f"merged_{folder1.name}_{folder2.name}"
    out_dir = output_base / out_dir_name
    out_dir.mkdir(parents=True, exist_ok=True)

    shared = find_intersection(folder1, folder2)
    logger.info("Found %d manifests in both %s and %s", len(shared), folder1.name, folder2.name)

    created: list[str] = []
    to_check: dict[str, list[dict]] = {}
    for name in shared:
        m1, m2 = _load(folder1 / name), _load(folder2 / name)
        new_id = f"{id_prefix}output/manifests/{out_dir_name}/{name}"

        merged_dict, differences = merge_manifest_dicts(m1, m2, new_id)

        # validate / normalise through iiif-prezi3 before writing; skip pairs
        # whose source data is not a valid manifest
        try:
            manifest = Manifest(**merged_dict)
            payload = manifest.json(indent=4)
        except Exception as ex:  # noqa: BLE001 - report and keep going
            logger.warning("Skipping %s - could not build a valid merged manifest: %s", name, ex)
            continue

        with open(out_dir / name, "w", encoding="utf-8") as f:
            f.write(payload)

        created.append(name)
        if differences:
            to_check[name] = differences
            _print_differences(name, differences)

    list_path = out_dir / "_merged_files.json"
    with open(list_path, "w", encoding="utf-8") as f:
        json.dump(created, f, indent=2, ensure_ascii=False)

    check_path = out_dir / "_metadata_to_check.json"
    with open(check_path, "w", encoding="utf-8") as f:
        json.dump(to_check, f, indent=2, ensure_ascii=False)

    _print_to_check_summary(to_check, check_path)

    logger.info("Wrote %d merged manifests to %s (file list: %s)", len(created), out_dir, list_path)
    return created


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder1", help="first folder with manifest .json files")
    parser.add_argument("folder2", help="second folder with manifest .json files")
    parser.add_argument(
        "--output-base",
        default=str(DEFAULT_OUTPUT_BASE),
        help="folder in which merged_<f1>_<f2> is created (default: output/manifests)",
    )
    parser.add_argument("--id-prefix", default=DEFAULT_ID_PREFIX, help="prefix for merged manifest ids")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    created = merge_folders(args.folder1, args.folder2, args.output_base, args.id_prefix)
    print(f"Created {len(created)} merged manifests.")


if __name__ == "__main__":
    main()
