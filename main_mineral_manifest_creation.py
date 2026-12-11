import yaml
import argparse
import os
import pandas as pd
from tqdm import tqdm
import re
import numpy as np
import logging

from mgm_processing.manifest_factory.mineral_photo_manifest import MineralPhotoManifest, get_rename
from mgm_processing.manifest_factory.utils import is_missing

# TODO - logger everywhere

logger = logging.getLogger(__name__)

def get_int_nat_nr(nat_nr) -> str:
    if not nat_nr is str:
        if np.isnan(nat_nr):
            return ""
        return str(int(nat_nr))
    else:
        return nat_nr


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config-file', type=str, help='Path to config file, may be in a different folder',
                        default="mineral_photo_manifests.yaml")
    args = parser.parse_args()

    cfg = yaml.load(open(args.config_file, "r"), Loader=yaml.FullLoader)

    logging.basicConfig(filename="mineral_manifest_creation.log", level=logging.INFO)
    logger.info(f"Starting mineral manifest creation with config: {cfg}")

    if not os.path.exists(cfg['output_dir']):
        os.makedirs(cfg['output_dir'])

    logger.info("Loading endpoints...")
    endpoints = pd.read_csv(cfg['endpoint_csv'])[["ID", "Origin", "Type"]].rename(
        columns={
            "ID": "uuid",
            "Origin": "SC_url",  # science centre drive location - filename links to DB id
            "Type": "type",
        }
    )
    endpoints["file"] = endpoints["SC_url"].apply(lambda x: os.path.split(x)[1].lower())
    endpoints["rename"] = endpoints["file"].apply(get_rename)

    logger.info("Loading mineral info.")
    minerals_df = pd.read_csv(cfg['manifest_info_csv'])
    minerals_df["nat_nr"] = minerals_df["nat_nr"].apply(get_int_nat_nr)
    minerals_df = minerals_df.groupby(
        by=['mgm_nr', 'nat_nr', 'name', 'location', 'country', 'vitrine', 'materials', 'mineral_groups',
            'mineral_classifications', 'rename'], dropna=False).agg(list).reset_index()

    print("creating manifests...")
    for index, row in tqdm(minerals_df.iterrows()):
        print(f"{row['mgm_nr']}\t{str(row['nat_nr']).replace('RGM.', '')}\t\t {row['name']}")

        if not (is_missing(row['nat_nr']) or is_missing(row['mgm_nr'])):
            name = f"{'_'.join([str(row['mgm_nr']), str(row['nat_nr']).replace('RGM.', '')])}.json"
        elif is_missing(row['nat_nr']) and is_missing(row['mgm_nr']):
            name = f"{row['name']}.json"
        elif is_missing(row['nat_nr']):
            name = f"{'_'.join([str(row['mgm_nr']), '0'])}.json"
            print(name)
        else:
            name = f"{'_'.join(['0', str(row['nat_nr']).replace('RGM.', '')])}.json"

        if os.path.exists(os.path.join(cfg['output_dir'], name)): continue # skip existing
        manifest = MineralPhotoManifest().create_manifest(row, endpoints, cfg['urls'], f"{cfg['local_manifest_id_prefix']}{name}")
        if not manifest:
            logger.warning(f"Manifest creation failed for {row['rename']} unsuccessful.")
            print(f"manifest creation failed for {row['rename']}.")
            break
            continue
        # # item length check
        # no_pictures = len(row["filename"])
        # no_items = len(manifest.items)
        # if no_pictures != no_items:
        #     logger.warning(f"Manifest creation failed for {row['rename']} - no. pictures and items do not match ({no_pictures} != {no_items}).")
        #     continue
        with open(os.path.join(cfg['output_dir'], name), "w") as f:
            f.write(manifest.json(indent=4))

    logger.info(f"Finished.")

if __name__ == "__main__":
    main()