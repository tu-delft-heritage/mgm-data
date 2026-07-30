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
    "manifest_output_dir": "output/manifests/export1",
    "collection_output_dir": "output/collections"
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
            file = manifest_folder + ("/" + row["folder_from_output"] if not is_missing(row["folder_from_output"]) else "") + "/" + row["filename"]
            try:
                json_info = json.load(open(str(file)))
            except FileNotFoundError:
                print(f"File {file} not found")
                continue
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

def save_collection(collection, output_dir, id):
    with open(os.path.join(output_dir, f"{id}.json"), "w") as f:
        f.write(collection.json(indent=4))

def group_minerals(db_og: pd.DataFrame) -> dict:
    """
    Group minerals in dataframe by their Nickel Strunz classifications
    :param db:
    :return:
    """
    def find_main_group(s: str | list[str]) -> list[str]:
        if isinstance(s, str):
            g = re.sub("[^0-9]", "", s.split(".")[0])
            return [g] if g != "" else []
        else:
            l = [find_main_group(e) for e in s]
            if l == [[]]: return []
            l = [x[0] for x in l]
            return l

    def get_rename_short(s: str) -> str:
        y = s.split("_")
        return f"{y[0]}_{y[1]}.json" if y[1].isnumeric() else f"{y[0]}_0.json"

    db = db_og.copy()
    c = df.columns.tolist()
    db["main_group"] = db["mineral_classifications"].apply(lambda x: find_main_group(x.split(",")))
    db["names"] = db["rename"].apply(get_rename_short)
    db = db.drop(columns=c)

    groups = [str(i) for i in range(10)]
    groups.append("0")
    res = {}

    def check(g: str, l: list[str]):
        if g == "0":
            return len(l) == 0
        else:
            return g in l

    for g in groups:
        mask = db["main_group"].apply(lambda l: check(g, l))
        new_df = db[mask]
        new_df["type"] = "manifest"
        new_df["folder_from_output"] = ""
        new_df["id"] = np.arange(len(new_df))
        res[g] = new_df.drop(columns=["main_group"]).rename(columns={"names": "filename"}).reset_index(drop=True)
    return res

def summary_placeholder(output_folder, collection_name) -> dict:
    res = {}
    for l in ["nl", "en"]:
        n = output_folder / f"summary_{l}.txt"
        with open(n, "w") as f:
            f.write(f"PLACEHOLDER SUMMARY GROUP {collection_name}")
        res[l] = n.name
    return res


def collection_information_from_group(db_og: pd.DataFrame, output_dir: str | Path, main_collection: bool = True) -> dict:
    """
    Given the information CSV, create collection item lists for all Nickel Strunz classification groups (1-9 and none).
    Groups manifests to all classification groups the minerals belong to (0, 1, 2+).
    :param main_collection: create one collection to contain all others
    :param db_og:
    :param output_dir:
    :return:
    """
    output_dir = Path(output_dir)
    groups = group_minerals(db_og)

    to_add_to_yaml = {}

    for g, df in groups.items():
        this_group = {}
        id = f"group_{g}" if g != "0" else "zonder_classificatie"
        this_group["label"] = {
            "nl": f"Groep {g}",
            "en": f"Group {g}",
        } if g != "0" else {
            "nl": "Mineralen zonder classificatie",
            "en": "Minerals without a classification",
        }
        save_place = output_dir / ("group_" + g)
        save_place.mkdir(parents=True, exist_ok=True)
        this_group["information_location"] = "input/collections/mineralen/groepen/group_" + g

        item_csv_name = save_place / "collection_items.csv"
        df.to_csv(item_csv_name, index=False)
        this_group["items"] = item_csv_name.name
        # and placeholder summary files
        this_group["summary"] = summary_placeholder(save_place, g)
        to_add_to_yaml[id] = this_group

    if main_collection:
        mid = "collection_by_groups"
        summaries = summary_placeholder(output_dir, mid)
        items = pd.DataFrame(to_add_to_yaml.keys(), columns=["filename"])
        items["id"] = "http://example.org/iiif/1"
        items["type"] = "collection"
        items["filename"] = items["filename"] + ".json"
        items["folder_from_output"] = ""
        item_save_loc = output_dir / "collection_items.csv"
        items.to_csv(item_save_loc, index=False)
        mc = {
            "label": {
                "nl": "Mineralen door Nickel Strunz classificatie",
                "en": "Minerals by Nickel Strunz classification",
            },
            "information_location": "input/collections/mineralen/groepen",
            "summary": summaries,
            "items": "collection_items.csv",
        }
        to_add_to_yaml[mid] = mc

    return to_add_to_yaml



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

if __name__ == "__main__":
    info = '../../input/manifests/mineral_photos/26_07_07_export1.csv'
    collection_yaml= '../../groepen_collecties.yaml'

    df = pd.read_csv(info)
    yaml = basis_collection_yaml_info.copy()
    yaml["collections"] = collection_information_from_group(df, output_dir="../../input/collections/mineralen/groepen")
    res = print_as_yaml(yaml, string_only=True, save_file=collection_yaml)


    print(res)
