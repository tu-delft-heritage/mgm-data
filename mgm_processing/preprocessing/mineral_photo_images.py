import argparse
from pathlib import Path
import shutil
from typing import Optional

import pandas as pd
import re
from tqdm import tqdm
import numpy as np
import logging

log = logging.getLogger(__name__)
"""
Mineral photo copying script
"""
# TODO - logging

REQUIRED_COLUMNS = ['filename', 'mgm_nr', 'nat_nr', 'name', 'location', 'country', 'vitrine', 'mineral_classifications']
CITATION_STRING = "TU Delft Science Centre. (2026). {name} [Photograph]. TU Delft Library. https://heritage.tudelft.nl/nl/collections. CC BY-NC-ND."

_LIST_PATTERN = re.compile(
    r"^\[\s*(?:'(?:\\'|[^'])*'(?:\s*,\s*'(?:\\'|[^'])*')*)?\s*\]$"
)

def parse_args():
    def existing_path(s):
        p = Path(s)
        if not p.exists():
            raise FileNotFoundError(f"File {s} does not exist.")
        return p

    def is_directory(s):
        p = Path(s)
        if not p.is_dir():
            raise NotADirectoryError(f"{s} is not a directory.")
        return p

    parser = argparse.ArgumentParser()
    parser.add_argument("input_csv", type=existing_path,
                        help="Path to the input CSV file.")
    parser.add_argument("output_csv", type=Path,
                        help="Path to the output CSV file containing the new fields (rename, materials, citation).")
    parser.add_argument("input_dir", type=is_directory,
                        help="Path to the image input directory. Images mentioned in the CSV should be stored here.")
    parser.add_argument("output_dir", type=is_directory,
                        help="Path to the directory to output the images with new names.")
    parser.add_argument("log_filepath", type=Path,
                        help="path for log file CSV (links old filename to new filename")
    parser.add_argument("-ni", "--new_info_only", action="store_true", required=False,
                        help="If true, only the new columns with information will be created.")
    args = parser.parse_args()
    return args

def format_nat_nr(df) -> pd.DataFrame:
    """
    Turns all values in column to only contain digits.
    :param df:
    :return:
    """
    df["nat_nr"] = df["nat_nr"].astype(str)
    df["nat_nr"] = df["nat_nr"].str.replace('RGM.', '')
    df["nat_nr"] = df["nat_nr"].str.replace('.0', '')
    return df

def format_rename_string(name: str, mgm_nr: int, nat_nr: str, rename: Optional[str] = None) -> str:
    if rename is not None and isinstance(rename, str) and rename != "nan":
        return rename
    components = []
    if (isinstance(mgm_nr, str) and not mgm_nr == "") or (not np.isnan(mgm_nr)): components.append(str(mgm_nr))
    if type(nat_nr) is str and nat_nr != "":
        nnat_nr = nat_nr.replace('RGM.', '')
        components.append(nnat_nr)
    else:
        if not np.isnan(nat_nr): components.append(str(nat_nr))
    safe_name = re.sub(r"\([^)]*\)", "", name).strip()
    safe_name = re.sub('[^0-9a-zA-Z]+', '_', safe_name).lower().rstrip('_')
    components.append(safe_name)
    return "_".join(components)

def bibliographic_citation(name: str) -> str:
    return CITATION_STRING.format(name=name)

def count_occurrences(output_dir: Path, rename: str) -> int:
    other_files = output_dir.glob(f'{rename}*')
    return len(list(other_files))

def copy_image(src: str, input_folder: Path,  rename: str, output_dir: Path) -> tuple[Path, Path]:
    old_path = input_folder / src
    no_occurrences = count_occurrences(output_dir, rename)
    new_path = output_dir / (rename + "_" + str(no_occurrences) + "." + src.split('.')[-1])
    try:
        shutil.copy(old_path, new_path)
    except FileNotFoundError:
        log.error(f"File {src} does not exist.")
    print(f"Copied {old_path} to {new_path}")
    return old_path, new_path

def normalize_list_string(s: str) -> str:
    """
    Convert a string to the format: ['item1','item2',...]
    If the string is already in that format, it is returned unchanged.

    Examples:
        item                -> ['item']
        item1,item2         -> ['item1','item2']
        item1, item2        -> ['item1','item2']
        []                  -> []
        ""                  -> []
    """
    if type(s) is float:
        return '[]'
    s = s.strip()
    if _LIST_PATTERN.fullmatch(s): # Already correctly formatted
        return s

    if not s: # Empty input -> empty list
        return "[]"

    # Split on commas, trim whitespace, ignore empty items
    items = [item.strip() for item in s.split(",") if item.strip()]
    return "[" + ",".join(f"'{item}'" for item in items) + "]"

def main():
    args = parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    if args.output_dir.exists() and any(args.output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory {args.output_dir} already exists and is non-empty. Please specify a new/empty output directory.")

    args.output_csv.parent.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.input_csv)
    if len(set.intersection(set(REQUIRED_COLUMNS), set(df.columns))) != len(REQUIRED_COLUMNS): # check min required columns
        if args.new_info_only: pass
        else:
            raise ValueError(f"Column names of minimum required set do not match: {set.difference(set(REQUIRED_COLUMNS), set(df.columns))}")

    df = format_nat_nr(df)

    print("Adding the following columns: 'rename' and 'bibliographic_citation'")
    if 'rename_correct' in df.columns:
        df['rename'] = df.apply(lambda row: format_rename_string(row['name'], row['mgm_nr'], row['nat_nr'], row["rename_correct"]), axis=1)
    else:
        df['rename'] = df.apply(lambda row: format_rename_string(row['name'], row['mgm_nr'], row['nat_nr']), axis=1)
    df['bibliographicCitation'] = df['name'].apply(bibliographic_citation)

    print('Checking list formats')
    df['mineral_classifications'] = df['mineral_classifications'].apply(normalize_list_string)
    if 'mineral_groups' in df.columns:
        df['mineral_groups'] = df['mineral_groups'].apply(normalize_list_string)

    # Saving
    df.to_csv(args.output_csv, index=False)
    print(f"Done. Saved the csv to {args.output_csv}.")

    if not args.new_info_only:
        answer = "n"
        while answer.lower() != "y":
            print("Please check the output CSV file. If not correct, please edit the csv before continuing to image copying.")
            answer = input("Do the 'rename' values make sense? (y/n): ")

        log = []
        print(f"Okay! now proceeding with copying the images to {args.output_dir}.")
        for _, row in tqdm(df.iterrows()):
            log.append(copy_image(row['filename'], args.input_dir, row['rename'], args.output_dir))

        df = pd.DataFrame.from_records(log, columns=['old_file', 'new_file'])
        args.log_filepath.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(args.log_filepath, index=False)

        print("Done.")
        exit(1)

if __name__ == "__main__":
    main()

