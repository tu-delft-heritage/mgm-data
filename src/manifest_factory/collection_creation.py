from iiif_prezi3 import Collection, config, Manifest
import os
import json
import pandas as pd

from src.manifest_factory.utils import multilang_labelmap, is_missing

"""
Creation of Collections
"""

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"

def create_collection(id: str, label: dict, summaries: dict, summary_location: str) -> Collection:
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
        print(os.getcwd())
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
    :param data_folder:
    :param collection:
    :param items: dataframe w/ columns: [id, type, filename, folder_path_from_data]
    :param collections:
    :return:
    """
    for _, row in items.iterrows():
        if row["type"] == "manifest":
            file = manifest_folder + ("/" + row["folder_from_data"] if not is_missing(row["folder_from_data"]) else "") + "/" + row["filename"]
            print(file)
            json_info = json.load(open(str(file)))
            manifest = Manifest(**json_info)
            collection.add_item_by_reference(manifest)
        if row["type"] == "collection":
            if row["id"] in collections.keys():
                c = collections[str(row["id"])]
            else:
                file = collections_folder + ("/" + row["folder_from_data"] if not is_missing(row["folder_from_data"]) else "") + "/" + row["filename"]
                json_info = json.load(open(str(file)))
                c = Collection(**json_info)
            collection.add_item_by_reference(c)
        print(f"Added {row['type']} to {collection.label}: {row['id']}")

