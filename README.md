# MGM / Science Centre Collection codebase

## About

Scripts for the processing of the digital collection data of the TU Delft Science Centre's Mineralogisch-Geologisch Museum (MGM).

## Getting started

If unfamiliar with the IIIF Presentation API, please read up on this.

### 0. Setting up the project

_Developed using Python 3.11 on a Unix-based system (I have yet to debug all the path manipulation, sorry \[TODO])_

1. Install Python 3.11
2. Install the virtual environment

```commandline
python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .venv\Scripts\activate         # Windows
pip install -e .
```

> **TODO** - update how to test locally in heritage site fork

### 1. Manifest creation

#### Mineral photos

##### Prerequisites / preprocessing

_The data preprocessing may be added later._ 

Once you have the images you want uploaded, get these uploaded at the image service. 
This should give you a CSV file in the end with the endpoints for the images/files. 

At the end, you should have the following:

- `manifest_info_csv` - a CSV file with at least the following columns:
  - 'filename' - file in question - EG, '10073_1058416_malachiet.jpg'
  - 'mgm_nr' - MGM inventory number - EG, '10073'
  - 'nat_nr' - Naturalis inventory number - EG, 'RGM.1058416'
  - 'name' - name of the mineral - EG, 'Malachiet'
  - 'location' - location of origin - EG, 'Katanga, Kabolela'
  - 'country_of_origin' - country of origin - EG, 'Zaïre'
  - 'vitrine' - cupboard location in original museum - EG, '24D'
  - 'materials' - materials in the mineral - EG, `['malachiet']`
  - 'mineral_classifications' - Nickel-Strunz classification - EG, `['5.BA.10']`
- `endpoint_csv` - the CSV returned from uploading the images to the image service
  - minimum necessary columns: `[Type, ID, Origin]`

###### Preprocessing script - copying and citation addition

The script `mgm_processing.preprocessing.mineral_photo_images.py` takes the `manifest_info.csv` file among other parameters to copy images to a new location named by inventory keys.
It also adds a bibliographic citation column and saves the rename variable.

To run it, for example for a folder of images in `input/images/mineral_photos/image_set`, run the following script:

```text
python3 -m mgm_processing.preprocessing.mineral_photo_images "input_csv.csv" "output_csv.csv" "input_dir" "output_dir" "log_csv" --new_info_only
```

The following is an example:
```bash
python3 -m mgm_processing.preprocessing.mineral_photo_images "input/images/mineral_photos/image_set_info.csv" "input/manifests/mineral_photos/image_set_info.csv" "input/images/mineral_photos/image_set" "output/images/image_set" "output/images/image_set_export_log.csv" 
```

For 'toegepaste mineralen':
```bash
python3 -m mgm_processing.preprocessing.mineral_photo_images "input/images/mineral_photos/toegepaste_mineralen.csv" "input/manifests/mineral_photos/toegepaste_mineralen.csv" "/Volumes/LaCie/mineralen database/Jan Sluiter/2016 09 22 TU Delft Science Center Kast Toegepaste Mineralen" "output/images/toegepaste_mineralen" "output/logs/toegepaste_mineralen.csv"
```

For Export 1 (07/07/26):
```bash
python3 -m mgm_processing.preprocessing.mineral_photo_images "input/images/mineral_photos/26_07_07_export1.csv" "input/manifests/mineral_photos/26_07_07_export1.csv" "/Volumes/LaCie/2 - mineraal_archief_data/2026_03_26_SAMENVOEGEN_selectie_c_26_6_7" "output/images/26_07_07_export1" "output/logs/26_07_07_export1.csv" -ni
```

##### Manifest creation

Once you have both CSV files, do the following to generate the manifest object files.

1. Copy and edit the configuration file, `mineral_photo_manifests.yaml`, to contain references to the input csv's and set the base URL's of the image service.
   - `urls` contains the different URL prefixes from the image service.
   - `output_dir` - directory to which the manifest objects will be saved.
   - `local_manifest_id_prefix` contains the address prefix for local viewing.
2. Run the following command from the project root.

```bash
python3 main_mineral_manifest_creation.py --config-file YOUR_CONFIG_FILE_NAME.yaml
```

EG, with `mineral_photo_manifests.yaml`
```bash
python3 main_mineral_manifest_creation.py --config-file mineral_photo_manifests.yaml
```

### 2. Collection creation

To generate collection objects, do the following:

1. Create the necessary information files for each collection. 
   An empty template can be found under \[TODO], copy this directory to the `~./input/collections` directory.
   - Text files for summaries in all wanted languages (usually, Dutch and optionally English)
   - A CSV for the items of the collection. This CSV should have the following columns:
     - 'id' - local name for collections previously created
     - `type` - what type of item it is (`manifest` or `collection`)
     - `filename` - manifest or collection's filename, EG `6_1038721.json`
     - `folder_from_data` - filepath relative to data folder where items (manifests or collections) may reside (for if there is a subfolder structure).
     - Note: for referencing collections, these should exist or be described in the configuration file.
2. Copy and edit the configuration file, `collections.yaml` to match to the files you just created and the collections you want to create.
   - `manifest_output_dir`, `collection_output_dir` - directories in which manifest and collection objects are saved.
   - for each collection:
     - `label` - title of the collection in each respective language
     - `information_location` - folder that the summary and items file should reside in. This should be relative to the project root.
       - `summary` - filepaths to summary text files in respective languages
       - `items` - filepath to the CSV mentioned in step 1
3. Run the following command from a terminal at project root

```bash
python main_collection_creation.py --config-file YOUR_CONFIG_FILE_NAME.yaml
```

For groups

```bash
python main_collection_creation.py --config-file groepen_collecties.yaml
```

### 3. Local debugging - viewing your collections/manifests

After generating all the manifests. To view the collection locally (keep the local id prefix in the configuration file), run the following command.

```bash
python mgm_processing/debugging/local_server.py
```

Then, in a browser, go to the [Digirati Manifest Editor](https://manifest-editor.digirati.services/?tab=recent) and click on 'open manifest URL'. 
In the manifest URL textbox, paste the following: `http://localhost:8000/[extension]`, where the extension depends on what you want to view.

For example, to view...
- second example collection, `example_collection_id2` described in `collections.yaml`, paste `http://localhost:8000/output/collections/example_collection_id.json`.
- a manifest, paste `http://localhost:8000/output/manifests/6_1038721.json`

To see a preview, I recommend using Universal Viewer. If there is an error, the server messages are more readable and the UI of this viewer easier to understand.

Don't forget to close the terminal with the local server script running in it (ctrl+c in the window).

## TO DO

- [ ] for other types - [canvas_from_iiif](https://iiif-prezi.github.io/iiif-prezi3/code/#iiif_prezi3.CreateCanvasFromIIIF) might be nice to use
  - [pdf from Delta archive](https://github.com/tu-delft-heritage/delta-archive)
