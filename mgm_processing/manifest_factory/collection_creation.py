from typing import Optional

from iiif_prezi3 import Collection, config, Manifest
import os
import json
import pandas as pd
from pathlib import Path
import re
import numpy as np

from mgm_processing.manifest_factory.utils import multilang_labelmap, is_missing

"""
Creation of Collections
"""

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"

basis_collection_yaml_info = {
    "local_collection_id_prefix": "http://localhost:8000/",
    "manifest_output_dir": "output/manifests",
    "collection_output_dir": "output/collections/26_09_10"
}

def create_collection(id: str, label: dict, summaries: dict, summary_location: str | Path) -> Collection:
    """

    :param output_location:
    :param id:
    :param label:
    :param summaries:
    :param summary_location:
    :return:
    """
    idf = id + ".json"
    summary = {}
    for lang, file in summaries.items():
        with open(os.path.join(summary_location, file), "r") as f:
            summary[lang] = f.read()
    collection = Collection(
        id=idf,
        type="Collection",
        label=multilang_labelmap(label.keys(), label.values()),
        summary=multilang_labelmap(summary.keys(), summary.values())
    )
    return collection

def find_manifest(manifest_folder: str | Path, filename: str) -> Path:
    """
    Search `manifest_folder` recursively for a manifest JSON file named `filename`.

    When more than one match is found, matches located inside a ``merged_...`` folder
    take precedence over any other:
      - exactly one match                       -> return it
      - exactly one ``merged_...`` match        -> return it
      - several ``merged_...`` matches, or several matches none of which sits inside a
        ``merged_...`` folder                   -> raise ValueError (ambiguous)

    :param manifest_folder: root folder to search
    :param filename: the manifest file name to look for
    :raises FileNotFoundError: if no match is found
    :raises ValueError: if the match is ambiguous
    :return: path to the matching manifest file
    """
    root = Path(manifest_folder)
    matches = sorted(root.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"Manifest {filename} not found in {manifest_folder}")
    if len(matches) == 1:
        return matches[0]

    def in_merged_folder(match: Path) -> bool:
        parents = match.resolve().relative_to(root.resolve()).parts[:-1]
        return any(part.startswith("merged_") for part in parents)

    merged = [m for m in matches if in_merged_folder(m)]
    if len(merged) == 1:
        return merged[0]
    if len(merged) > 1:
        raise ValueError(
            f"Multiple 'merged_' manifests named {filename} found in {manifest_folder}: {merged}"
        )
    raise ValueError(
        f"Multiple manifests named {filename} found in {manifest_folder}, "
        f"none inside a 'merged_' folder: {matches}"
    )


def add_items_to_collection(collection: Collection, items: pd.DataFrame, collections: dict[str, Collection], manifest_folder: str, collections_folder: str):
    """
    Add a list of items to the collection - assumes subcollections have been created already.
    :param data_folder: should be the output folder
    :param collection:
    :param items: dataframe w/ columns: [id, type, filename, folder_path_from_data]
    :param collections:
    :return:
    """
    output_folder = Path(__file__).parent.parent.parent / "output"
    for _, row in items.iterrows():
        if row["type"] == "manifest": # if manifest, load and add to collection
            try:
                file = find_manifest(manifest_folder, row["filename"])
                json_info = json.load(open(str(file)))
            except FileNotFoundError:
                print(f"File {row['filename']} not found in {manifest_folder}")
                continue
            except json.decoder.JSONDecodeError:
                print(f"Error parsing {manifest_folder}/{row['filename']}")
                raise RuntimeError(f"Error parsing {manifest_folder}/{row['filename']}")
            manifest = Manifest(**json_info)
            collection.add_item_by_reference(manifest)
        if row["type"] == "folder": # if a folder is specified, add all manifests inside (assumes no collections inside)
            folder_t = output_folder / row["folder_from_output"]
            for f in folder_t.glob("*.json"):
                json_info = json.load(open(str(f)))
                manifest = Manifest(**json_info)
                collection.add_item_by_reference(manifest)
        if row["type"] == "collection": # if collection, ass collection as reference
            if row["id"] in collections.keys():
                c = collections[str(row["id"])]
            else:
                file = collections_folder + ("/" + row["folder_from_output"] if not is_missing(row["folder_from_output"]) else "") + "/" + row["filename"]
                json_info = json.load(open(str(file)))
                c = Collection(**json_info)
            collection.add_item_by_reference(c)
        print(f"Added {row['type']} to {collection.label}: {row['id']}")

def add_manifests_from_folder(collection: Collection, folder: str | Path, manifest_folder: str | Path):
    """
    Add every manifest (*.json) found directly inside `folder` to the collection.

    Used when a collection in the yaml has no 'items' field but does specify a 'folder':
    all manifests in that folder are added by reference (assumes no sub-collections inside).

    For each manifest name found in `folder`, the whole `manifest_folder` tree is also
    searched for another file with the same name (see :func:`find_manifest`): the same
    precedence rules apply, so a copy inside a ``merged_...`` folder wins over the copy
    that sits in `folder`. If the lookup is ambiguous (several equally-ranked matches)
    the copy inside `folder` is used as a fallback and a warning is printed.

    :param collection: the collection to add the manifests to
    :param folder: folder containing the manifest JSON files, interpreted relative to
        `manifest_folder` first and, failing that, relative to the working directory
    :param manifest_folder: the manifest output directory
    """
    folder_path = Path(manifest_folder) / folder
    if not folder_path.is_dir():
        folder_path = Path(folder)
    if not folder_path.is_dir():
        raise FileNotFoundError(f"Manifest folder {folder_path} not found")

    manifest_files = sorted(folder_path.glob("*.json"))
    if not manifest_files:
        print(f"No manifests found in {folder_path}")
    for f in manifest_files:
        resolved = f
        try:
            resolved = find_manifest(manifest_folder, f.name)
        except FileNotFoundError:
            pass  # nothing elsewhere in the tree, keep the copy from `folder`
        except ValueError as e:
            print(f"Ambiguous match for {f.name}, using {f}: {e}")
            resolved = f
        if resolved.resolve() != f.resolve():
            print(f"Using higher-precedence copy of {f.name}: {resolved}")

        json_info = json.load(open(str(resolved)))
        manifest = Manifest(**json_info)
        collection.add_item_by_reference(manifest)
        print(f"Added manifest to {collection.label}: {resolved.name}")


def save_collection(collection, output_dir, id):
    with open(os.path.join(output_dir, f"{id}.json"), "w") as f:
        f.write(collection.json(indent=4))


def iter_unique_manifests(manifest_folder: str | Path):
    """
    Yield ``(filename, path)`` for every distinct manifest file name in the
    `manifest_folder` tree, resolving duplicates with :func:`find_manifest`'s
    precedence rules (a copy inside a ``merged_...`` folder wins).

    Helper files whose name starts with ``_`` (e.g. ``_merged_files.json``) are
    skipped, as are names whose duplicates cannot be disambiguated.
    """
    root = Path(manifest_folder)
    names = sorted({p.name for p in root.rglob("*.json") if not p.name.startswith("_")})
    for name in names:
        try:
            yield name, find_manifest(root, name)
        except ValueError as e:
            print(f"Skipping ambiguous manifest {name}: {e}")


def top_strunz_groups(values) -> set[str]:
    """
    Extract the Nickel-Strunz top groups (the number before the first ``.``) from
    one or more classification strings. Strings may themselves be comma separated
    (e.g. ``"4.DA.05,7.AD.35"``). Returns a set, since a mineral can sit in
    several groups; leading zeros are normalised (``"05"`` -> ``"5"``).
    """
    if values is None:
        return set()
    if isinstance(values, str):
        values = [values]
    groups: set[str] = set()
    for raw in values:
        for token in str(raw).split(","):
            head = token.strip().split(".")[0]
            digits = re.sub(r"\D", "", head)
            if digits:
                groups.add(str(int(digits)))
    return groups


def _metadata_values_by_label(metadata: list[dict], *keywords: str) -> list[str]:
    """
    Collect the raw value strings of every metadata entry whose (multi-language)
    label contains any of `keywords` (case-insensitive substring match).
    """
    wanted = [k.lower() for k in keywords]
    out: list[str] = []
    for entry in metadata or []:
        labels = entry.get("label", {})
        label_texts = " ".join(
            str(v).lower()
            for vals in (labels.values() if isinstance(labels, dict) else [labels])
            for v in (vals if isinstance(vals, (list, tuple)) else [vals])
        )
        if not any(k in label_texts for k in wanted):
            continue
        value = entry.get("value", {})
        if isinstance(value, dict):
            for vals in value.values():
                out.extend(str(v) for v in (vals if isinstance(vals, (list, tuple)) else [vals]))
        elif isinstance(value, (list, tuple)):
            out.extend(str(v) for v in value)
        else:
            out.append(str(value))
    return out


def _strunz_values_from_metadata(metadata: list[dict]) -> list[str]:
    """Collect the raw Nickel-Strunz classification value strings from a manifest's metadata."""
    return _metadata_values_by_label(metadata, "strunz")


def strunz_group_collection_items(
    manifest_folder: str | Path,
    output_dir: str | Path,
    no_group_id: str = "group_0",
) -> dict[str, pd.DataFrame]:
    """
    Go through every existing manifest (duplicates dropped by precedence), group
    them by Nickel-Strunz top classification group, and write a
    ``collection_items.csv`` for each group.

    A manifest with several classifications is added to every matching group; a
    manifest with no Nickel-Strunz classification goes to `no_group_id`.

    Each CSV has the columns expected by :func:`add_items_to_collection`
    (``filename``, ``type``, ``folder_from_output``, ``id``) and is written to
    ``<output_dir>/group_<g>/collection_items.csv`` (``<output_dir>/<no_group_id>/…``
    for the unclassified bucket).

    :param manifest_folder: root of the manifest tree, e.g. ``output/manifests``
    :param output_dir: folder under which the per-group folders are created
    :param no_group_id: folder/id used for manifests without a classification
    :return: mapping of group id -> the DataFrame written for that group
    """
    output_dir = Path(output_dir)
    group_to_files: dict[str, set[str]] = {}

    n_manifests = 0
    for name, path in iter_unique_manifests(manifest_folder):
        n_manifests += 1
        data = json.load(open(str(path)))
        groups = top_strunz_groups(_strunz_values_from_metadata(data.get("metadata", [])))
        if not groups:
            groups = {"0"}
        for g in groups:
            gid = no_group_id if g == "0" else f"group_{g}"
            group_to_files.setdefault(gid, set()).add(name)

    result: dict[str, pd.DataFrame] = {}
    for gid, filenames in sorted(group_to_files.items()):
        df = pd.DataFrame({"filename": sorted(filenames)})
        df["type"] = "manifest"
        df["folder_from_output"] = ""
        df["id"] = np.arange(len(df))

        save_place = output_dir / gid
        save_place.mkdir(parents=True, exist_ok=True)
        csv_path = save_place / "collection_items.csv"
        df.to_csv(csv_path, index=False)
        result[gid] = df
        print(f"{gid}: {len(df)} manifests -> {csv_path}")

    print(f"Grouped {n_manifests} unique manifests into {len(result)} Nickel-Strunz groups")
    return result


def _museum_place_values_from_metadata(metadata: list[dict]) -> list[str]:
    """Collect the raw 'Vitrine in MGM' / 'Cupboard in MGM' value strings from a manifest's metadata."""
    return _metadata_values_by_label(metadata, "vitrine", "cupboard")


def museum_places(values) -> set[str]:
    """
    Extract the museum display-case ids from one or more 'Vitrine in MGM' strings.

    A value is the case number optionally followed by a shelf/panel letter
    (``"19A"``, ``"11BP"``, ``"26"``); the fluorescence cabinet is recorded as
    ``"Fluorescentie Kast..."``. Strings may be comma separated when an object is
    shown in more than one place (``"13D, 19B"``). Returns a set of ids of the
    form ``"vitrine_<n>"`` (shelf letter dropped, leading zeros normalised) plus
    ``"fluorescentie_kast"`` where applicable; unrecognised / empty tokens are
    ignored.
    """
    if values is None:
        return set()
    if isinstance(values, str):
        values = [values]
    places: set[str] = set()
    for raw in values:
        for token in str(raw).split(","):
            token = token.strip()
            if not token:
                continue
            if "fluorescentie" in token.lower() or "fluorescence" in token.lower():
                places.add("fluorescentie_kast")
                continue
            m = re.match(r"\s*(\d+)", token)
            if m:
                places.add(f"vitrine_{int(m.group(1))}")
    return places


def _place_sort_key(pid: str) -> tuple[int, int]:
    """Order: numbered display cases ascending, then the fluorescence cabinet, then the 'no location' bucket."""
    if pid == "fluorescentie_kast":
        return (1, 0)
    if pid.startswith("vitrine_"):
        tail = pid.split("_", 1)[1]
        if tail.isdigit() and tail != "0":
            return (0, int(tail))
    return (2, 0)


def _place_label(pid: str) -> dict[str, str]:
    if pid == "fluorescentie_kast":
        return {"nl": "Fluorescentiekast", "en": "Fluorescence cabinet"}
    if pid.startswith("vitrine_"):
        n = pid.split("_", 1)[1]
        if n != "0":
            return {"nl": f"Vitrine {n}", "en": f"Display case {n}"}
    return {
        "nl": "Mineralen zonder vitrine-locatie",
        "en": "Minerals without a display location",
    }


def museum_place_collection_items(
    manifest_folder: str | Path,
    output_dir: str | Path,
    no_place_id: str = "vitrine_0",
) -> dict[str, pd.DataFrame]:
    """
    Go through every existing manifest (duplicates dropped by precedence), group
    them by the museum display case recorded in the 'Vitrine in MGM' metadata
    field, and write a ``collection_items.csv`` for each display location.

    A manifest shown in several cases is added to every matching group; a manifest
    with no display location goes to `no_place_id`.

    Each CSV has the columns expected by :func:`add_items_to_collection`
    (``filename``, ``type``, ``folder_from_output``, ``id``) and is written to
    ``<output_dir>/<place id>/collection_items.csv``.

    :param manifest_folder: root of the manifest tree, e.g. ``output/manifests``
    :param output_dir: folder under which the per-place folders are created
    :param no_place_id: folder/id used for manifests without a display location
    :return: mapping of place id -> the DataFrame written for that place
    """
    output_dir = Path(output_dir)
    place_to_files: dict[str, set[str]] = {}

    n_manifests = 0
    for name, path in iter_unique_manifests(manifest_folder):
        n_manifests += 1
        data = json.load(open(str(path)))
        places = museum_places(_museum_place_values_from_metadata(data.get("metadata", [])))
        if not places:
            places = {no_place_id}
        for p in places:
            place_to_files.setdefault(p, set()).add(name)

    result: dict[str, pd.DataFrame] = {}
    for pid, filenames in sorted(place_to_files.items(), key=lambda kv: _place_sort_key(kv[0])):
        df = pd.DataFrame({"filename": sorted(filenames)})
        df["type"] = "manifest"
        df["folder_from_output"] = ""
        df["id"] = np.arange(len(df))

        save_place = output_dir / pid
        save_place.mkdir(parents=True, exist_ok=True)
        csv_path = save_place / "collection_items.csv"
        df.to_csv(csv_path, index=False)
        result[pid] = df
        print(f"{pid}: {len(df)} manifests -> {csv_path}")

    print(f"Grouped {n_manifests} unique manifests into {len(result)} museum display locations")
    return result


def museum_place_collections_yaml(
    items_by_place: dict[str, pd.DataFrame],
    info_root: str | Path,
    parent_id: str = "by_vitrine",
    make_placeholder_summaries: bool = True,
) -> dict:
    """
    Build the ``collections`` mapping for a collections config yaml from the
    output of :func:`museum_place_collection_items`: one entry per display case
    plus a `parent_id` collection that references all of them.

    Placeholder ``summary_nl.txt`` / ``summary_en.txt`` files are written next to
    each ``collection_items.csv`` (and for the parent) unless
    `make_placeholder_summaries` is False. The parent's ``collection_items.csv``
    (one ``collection`` row per display case) is written into `info_root`.

    :return: ``{collection_id: {label, information_location, items, summary}}``
    """
    info_root = Path(info_root)
    collections: dict = {}

    for pid in sorted(items_by_place, key=_place_sort_key):
        place_dir = info_root / pid
        place_dir.mkdir(parents=True, exist_ok=True)
        summary = (
            summary_placeholder(place_dir, pid, kind="VITRINE")
            if make_placeholder_summaries
            else {"nl": "summary_nl.txt", "en": "summary_en.txt"}
        )
        collections[pid] = {
            "label": _place_label(pid),
            "information_location": place_dir.as_posix(),
            "items": "collection_items.csv",
            "summary": summary,
        }

    parent_items = pd.DataFrame({"filename": [f"{pid}.json" for pid in collections]})
    parent_items["id"] = "http://example.org/iiif/1"
    parent_items["type"] = "collection"
    parent_items["folder_from_output"] = ""
    parent_items.to_csv(info_root / "collection_items.csv", index=False)

    parent_summary = (
        summary_placeholder(info_root, parent_id, kind="VITRINE")
        if make_placeholder_summaries
        else {"nl": "summary_nl.txt", "en": "summary_en.txt"}
    )
    collections[parent_id] = {
        "label": {
            "nl": "Mineralen per vitrine in het museum",
            "en": "Minerals by display case in the museum",
        },
        "information_location": info_root.as_posix(),
        "items": "collection_items.csv",
        "summary": parent_summary,
    }
    return collections


VITRINE_SHELF_GROUPS: dict[str, tuple[str, ...]] = {
    "vitrine_13ab": ("13A", "13B"),
    "vitrine_13cd": ("13C", "13D"),
    "vitrine_2ab": ("2A", "2B"),
    "vitrine_2cd": ("2C", "2D"),
    "vitrine_1cd": ("1C", "1D"),
}


def museum_shelves(values) -> set[str]:
    """
    Extract shelf-level display locations (case number + shelf letter, e.g. ``"13A"``)
    from one or more 'Vitrine in MGM' strings. Comma separated values yield several
    shelves; tokens without a shelf letter (``"26"``) are ignored.
    """
    if values is None:
        return set()
    if isinstance(values, str):
        values = [values]
    shelves: set[str] = set()
    for raw in values:
        for token in str(raw).split(","):
            m = re.match(r"\s*(\d+)\s*([A-Za-z])", token)
            if m:
                shelves.add(f"{int(m.group(1))}{m.group(2).upper()}")
    return shelves


def museum_shelf_group_collection_items(
    manifest_folder: str | Path,
    output_dir: str | Path,
    groups: dict[str, tuple[str, ...]] = VITRINE_SHELF_GROUPS,
) -> dict[str, pd.DataFrame]:
    """
    For each entry of `groups` (group id -> shelves such as ``("13A", "13B")``) write
    a ``collection_items.csv`` with every manifest shown on at least one of those
    shelves, in ``<output_dir>/<group id>/collection_items.csv``.

    :param manifest_folder: root of the manifest tree, e.g. ``output/manifests``
    :param output_dir: folder under which the per-group folders are created
    :return: mapping of group id -> the DataFrame written for that group
    """
    output_dir = Path(output_dir)
    shelves_by_manifest = {
        name: museum_shelves(_museum_place_values_from_metadata(json.load(open(str(path))).get("metadata", [])))
        for name, path in iter_unique_manifests(manifest_folder)
    }

    result: dict[str, pd.DataFrame] = {}
    for gid, shelves in groups.items():
        wanted = set(shelves)
        filenames = sorted(n for n, s in shelves_by_manifest.items() if s & wanted)
        df = pd.DataFrame({"filename": filenames})
        df["type"] = "manifest"
        df["folder_from_output"] = ""
        df["id"] = np.arange(len(df))

        save_place = output_dir / gid
        save_place.mkdir(parents=True, exist_ok=True)
        csv_path = save_place / "collection_items.csv"
        df.to_csv(csv_path, index=False)
        result[gid] = df
        print(f"{gid} ({' + '.join(shelves)}): {len(df)} manifests -> {csv_path}")
    return result


def museum_shelf_group_collections_yaml(
    items_by_group: dict[str, pd.DataFrame],
    info_root: str | Path,
    groups: dict[str, tuple[str, ...]] = VITRINE_SHELF_GROUPS,
    make_placeholder_summaries: bool = True,
) -> dict:
    """
    Build the ``collections`` mapping (one standalone collection per shelf group,
    no parent) from the output of :func:`museum_shelf_group_collection_items`.
    """
    info_root = Path(info_root)
    collections: dict = {}
    for gid in items_by_group:
        group_dir = info_root / gid
        group_dir.mkdir(parents=True, exist_ok=True)
        summary = (
            summary_placeholder(group_dir, gid, kind="VITRINE")
            if make_placeholder_summaries
            else {"nl": "summary_nl.txt", "en": "summary_en.txt"}
        )
        shelves = " + ".join(groups[gid])
        collections[gid] = {
            "label": {"nl": f"Vitrine {shelves}", "en": f"Display case {shelves}"},
            "information_location": group_dir.as_posix(),
            "items": "collection_items.csv",
            "summary": summary,
        }
    return collections


# def group_minerals(db_og: pd.DataFrame) -> dict:
#     """
#     Group minerals in dataframe by their Nickel Strunz classifications
#     :param db:
#     :return:
#     """
#     def find_main_group(s: str | list[str]) -> list[str]:
#         if isinstance(s, str):
#             g = re.sub("[^0-9]", "", s.split(".")[0])
#             return [g] if g != "" else []
#         else:
#             l = [find_main_group(e) for e in s]
#             if l == [[]]: return []
#             l = [x[0] for x in l]
#             return l
#
#     def get_rename_short(s: str) -> str:
#         y = s.split("_")
#         return f"{y[0]}_{y[1]}.json" if y[1].isnumeric() else f"{y[0]}_0.json"
#
#     db = db_og.copy()
#     c = df.columns.tolist()
#     db["main_group"] = db["mineral_classifications"].apply(lambda x: find_main_group(x.split(",")))
#     db["names"] = db["rename"].apply(get_rename_short)
#     db = db.drop(columns=c)
#
#     groups = [str(i) for i in range(10)]
#     groups.append("0")
#     res = {}
#
#     def check(g: str, l: list[str]):
#         if g == "0":
#             return len(l) == 0
#         else:
#             return g in l
#
#     for g in groups:
#         mask = db["main_group"].apply(lambda l: check(g, l))
#         new_df = db[mask]
#         new_df["type"] = "manifest"
#         new_df["folder_from_output"] = ""
#         new_df["id"] = np.arange(len(new_df))
#         res[g] = new_df.drop(columns=["main_group"]).rename(columns={"names": "filename"}).reset_index(drop=True)
#     return res

def summary_placeholder(output_folder, collection_name, kind: str = "GROUP") -> dict:
    output_folder = Path(output_folder)
    res = {}
    for l in ["nl", "en"]:
        n = output_folder / f"summary_{l}.txt"
        with open(n, "w") as f:
            f.write(f"PLACEHOLDER SUMMARY {kind} {collection_name}")
        res[l] = n.name
    return res


# def collection_information_from_group(db_og: pd.DataFrame, output_dir: str | Path, main_collection: bool = True) -> dict:
#     """
#     Given the information CSV, create collection item lists for all Nickel Strunz classification groups (1-9 and none).
#     Groups manifests to all classification groups the minerals belong to (0, 1, 2+).
#     :param main_collection: create one collection to contain all others
#     :param db_og:
#     :param output_dir:
#     :return:
#     """
#     output_dir = Path(output_dir)
#     groups = group_minerals(db_og)
#
#     to_add_to_yaml = {}
#
#     for g, df in groups.items():
#         this_group = {}
#         id = f"group_{g}" if g != "0" else "zonder_classificatie"
#         this_group["label"] = {
#             "nl": f"Groep {g}",
#             "en": f"Group {g}",
#         } if g != "0" else {
#             "nl": "Mineralen zonder classificatie",
#             "en": "Minerals without a classification",
#         }
#         save_place = output_dir / ("group_" + g)
#         save_place.mkdir(parents=True, exist_ok=True)
#         this_group["information_location"] = "input/collections/mineralen/groepen/group_" + g
#
#         item_csv_name = save_place / "collection_items.csv"
#         df.to_csv(item_csv_name, index=False)
#         this_group["items"] = item_csv_name.name
#         # and placeholder summary files
#         this_group["summary"] = summary_placeholder(save_place, g)
#         to_add_to_yaml[id] = this_group
#
#     if main_collection:
#         mid = "collection_by_groups"
#         summaries = summary_placeholder(output_dir, mid)
#         items = pd.DataFrame(to_add_to_yaml.keys(), columns=["filename"])
#         items["id"] = "http://example.org/iiif/1"
#         items["type"] = "collection"
#         items["filename"] = items["filename"] + ".json"
#         items["folder_from_output"] = ""
#         item_save_loc = output_dir / "collection_items.csv"
#         items.to_csv(item_save_loc, index=False)
#         mc = {
#             "label": {
#                 "nl": "Mineralen door Nickel Strunz classificatie",
#                 "en": "Minerals by Nickel Strunz classification",
#             },
#             "information_location": "input/collections/mineralen/groepen",
#             "summary": summaries,
#             "items": "collection_items.csv",
#         }
#         to_add_to_yaml[mid] = mc
#
#     return to_add_to_yaml

def print_as_yaml(to_add_to_yaml: dict, string_only: bool, save_file: Optional[Path] | Optional[str]) -> str:
    """
    Reformat dictionary to YAML format (hush, I know).
    :param to_add_to_yaml:
    :param string_only:
    :param save_file:
    :return:
    """
    def print_stage(k, v, level, string_only: bool) -> str:
        res = ""
        spacing = " " * 2 * level
        if isinstance(v, dict):
            if not string_only: print(f"{spacing}{k}:")
            res += f"{spacing}{k}:\n"
            for kn, vn in v.items():
                res += print_stage(kn, vn, level + 1, string_only)
        else:
            if not string_only: print(f"{spacing}{k}: {v}")
            res += f"{spacing}{k}: {v}\n"
        return res

    res = ""
    for k, v in to_add_to_yaml.items():
        res += print_stage(k, v, 1, string_only)
    if save_file is not None:
        with open(save_file, "w") as f:
            f.write(res)
    return res

def _write_collections_yaml(collections: dict, save_file: str | Path) -> None:
    """Write a full collections config yaml (base settings + `collections`) to `save_file`."""
    import yaml as _yaml

    cfg = {**basis_collection_yaml_info, "collections": collections}
    with open(save_file, "w") as f:
        _yaml.safe_dump(cfg, f, sort_keys=False, allow_unicode=True)
    print(f"Wrote {save_file}")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Generate per-facet collection_items.csv files (and optionally a collections yaml)"
    )
    parser.add_argument("--facet", choices=["strunz", "vitrine", "vitrine_shelves"], default="strunz",
                        help="strunz: Nickel-Strunz classification groups; "
                             "vitrine: museum display case ('Vitrine in MGM'); "
                             "vitrine_shelves: standalone collections for the shelf pairs in VITRINE_SHELF_GROUPS")
    parser.add_argument("--manifest-folder", default="output/manifests")
    parser.add_argument("--info-folder", default=None,
                        help="folder the per-collection folders are written under "
                             "(default: input/collections/mineralen/{groepen,vitrines})")
    parser.add_argument("--write-yaml", default=None,
                        help="also write a collections config yaml to this path (vitrine only)")
    args = parser.parse_args()

    manifest_folder = Path(args.manifest_folder)

    if args.facet == "strunz":
        group_collections_folder = Path(args.info_folder or "input/collections/mineralen/groepen")
        d = strunz_group_collection_items(manifest_folder, group_collections_folder, "group_0")
        print(d)
    elif args.facet == "vitrine_shelves":
        shelf_folder = Path(args.info_folder or "input/collections/mineralen/vitrine_shelf_groups")
        items = museum_shelf_group_collection_items(manifest_folder, shelf_folder)
        collections = museum_shelf_group_collections_yaml(items, shelf_folder)
        if args.write_yaml:
            _write_collections_yaml(collections, args.write_yaml)
    else:
        vitrine_folder = Path(args.info_folder or "input/collections/mineralen/vitrines")
        items = museum_place_collection_items(manifest_folder, vitrine_folder, "vitrine_0")
        collections = museum_place_collections_yaml(items, vitrine_folder)
        if args.write_yaml:
            _write_collections_yaml(collections, args.write_yaml)