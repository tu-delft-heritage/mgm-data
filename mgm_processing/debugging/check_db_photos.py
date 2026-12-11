import argparse
from pathlib import Path
import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).parent.parent.parent
MAIN_DB = "input/images/mineral_photos/26_07_07_export1.csv"
PHOTO_FOLDER = "/Volumes/LaCie/2 - mineraal_archief_data/2026_03_26_SAMENVOEGEN_selectie_c_26_6_7"
LOG = "output/logs/db_check.csv"

def get_ids(name: str) -> str:
    l = name.split("_")
    if l[1].isnumeric(): return "_".join(l[:2])
    else:
        return l[0]

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, help="Path to the database",
                        default=PROJECT_ROOT / MAIN_DB)
    parser.add_argument("--photo_folder", type=Path, help="Path to folder to compare against",
                        default=PHOTO_FOLDER)
    parser.add_argument("--output_file", type=Path, help="Path to file for results",
                        default=PROJECT_ROOT / MAIN_DB)

    args = parser.parse_args()

    if not args.db.exists(): raise FileNotFoundError(f"DB file not found: {args.db}")
    if not args.photo_folder.exists(): raise FileNotFoundError(f"Photo folder not found: {args.photo_folder}")

    # args.output_file.parent.mkdir(parents=True, exist_ok=True)

    # get all id's in folder
    files = list(args.photo_folder.rglob("*.jpg"))
    files = [f.name for f in files if not f.name.startswith('.')]

    ids = set([get_ids(f) for f in files])
    # print(ids)

    # get the ids in the csv
    df = pd.read_csv(args.db)
    df["mgm_nr"] = df["mgm_nr"].astype(str)
    df["nat_nr"] = df["nat_nr"].replace(np.nan, "").astype(str)

    df["ids"] = df["mgm_nr"] + ("_" + df["nat_nr"].str.replace("RGM.", "")) if df["nat_nr"].str != "" else ""
    df["ids"] = df["ids"].apply(get_ids)

    db_set = set(df["ids"].dropna())
    # print(df["ids"])

    # get difference
    dif_ids = ids.difference(db_set)
    dif_db = db_set.difference(ids)
    print(f"Difference ids to db: {len(dif_ids)}")
    print(sorted(dif_ids))
    print(f"Difference db to ids: {len(dif_db)}")
    print(sorted(dif_db))

    print(any([i.startswith('11629') for i in db_set]))