import yaml
import os
import pandas as pd
import argparse
from mgm_processing.manifest_factory.collection_creation import (
    create_collection,
    add_items_to_collection,
    add_manifests_from_folder,
    save_collection,
)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--config-file', type=str, help='Path to config file, may be in a different folder',
                        default="collections.yaml")
    args = parser.parse_args()

    cfg = yaml.load(open(args.config_file, "r"), Loader=yaml.FullLoader)

    local_prefix = cfg["local_collection_id_prefix"]
    output_dir = cfg["collection_output_dir"]

    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    collections = {}

    # first create all the collections
    for id, config in cfg['collections'].items():
        local_id = local_prefix + output_dir + '/' + id
        collection = create_collection(local_id, config['label'], config['summary'], config['information_location'])
        save_collection(collection, output_dir, id)  # temporary empty save
        collections[id] = collection

    # then add the items
    for id, config in cfg['collections'].items():
        collection = collections[id]
        if 'items' not in config and 'folder' in config:
            # no explicit item list: add every manifest inside the given folder
            add_manifests_from_folder(collection, config['folder'], cfg['manifest_output_dir'])
        else:
            items_filepath = str(os.path.join(config['information_location'], config['items']))
            items = pd.read_csv(items_filepath)
            # manifest_folder = os.path.join(local_prefix, cfg['manifest_output_dir'])
            add_items_to_collection(collection, items, collections, cfg['manifest_output_dir'],
                                    cfg['collection_output_dir'])
        save_collection(collection, output_dir, id)


if __name__ == "__main__":
    main()
