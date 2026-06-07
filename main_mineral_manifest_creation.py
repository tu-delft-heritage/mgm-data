import yaml
import argparse
import os
import pandas as pd
from tqdm import tqdm

from src.manifest_factory.mineral_photo_manifest import MineralPhotoManifest
from src.manifest_factory.utils import is_missing

def main(cfg: dict):
    if not os.path.exists(cfg['output_dir']):
        os.makedirs(cfg['output_dir'])

    print("loading endpoints...")
    endpoints = pd.read_csv(cfg['endpoint_csv'])[["ID", "Origin", "Type"]].rename(
        columns={
            "ID": "uuid",
            "Origin": "SC_url",  # science centre drive location - filename links to DB id
            "Type": "type",
        }
    )
    endpoints["file"] = endpoints["SC_url"].apply(lambda x: os.path.split(x)[1].lower())

    print("loading mineral info...")
    minerals_df = pd.read_csv(cfg['manifest_info_csv'])
    minerals_df = minerals_df.groupby(
        by=['mgm_nr', 'nat_nr', 'name', 'location', 'country_of_origin', 'vitrine', 'materials', 'mineral_groups',
            'mineral_classifications'], dropna=False).agg(list).reset_index()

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

        if os.path.exists(os.path.join(cfg['output_dir'], name)): continue

        manifest = MineralPhotoManifest().create_manifest(row, endpoints, cfg['urls'], f"{cfg['local_manifest_id_prefix']}/{name}")
        with open(os.path.join(cfg['output_dir'], name), "w") as f:
            f.write(manifest.json(indent=4))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument('--config-file', type=str, help='Path to config file, may be in a different folder', default="mineral_photo_manifests.yaml")
    args = parser.parse_args()

    config = yaml.load(open(args.config_file, "r"), Loader=yaml.FullLoader)
    main(config)