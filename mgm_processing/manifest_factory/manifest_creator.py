from __future__ import annotations
from abc import ABC, abstractmethod
import pandas as pd

from iiif_prezi3 import Manifest, Canvas, KeyValueString
from mgm_processing.manifest_factory.utils import create_thumbnail, create_image_canvas, is_missing
import logging

logger = logging.getLogger(__name__)

class ManifestCreator(ABC):
    """
    Abstract class for creating a manifest.
    """
    SUPPORTED_TYPES = ['image']
    metadata_labels: dict

    def __init__(self, type: str = 'image'):
        if type not in self.SUPPORTED_TYPES:
            raise ValueError(f'Unsupported manifest content type {type}')
        self.type = type

    @abstractmethod
    def metadata_preprocessing(self, info: pd.Series) -> dict:
        """
        Method transforming metadata to dict for export, performing any transformations if necessary.
        :param info:
        :return:
        """
        raise NotImplementedError()

    @abstractmethod
    def get_item_info(self, name: str, rename: str, endpoints: pd.DataFrame) -> pd.DataFrame:
        """
        Use rename to fetch corresponding images from endpoints dataframe, ready to add as items
        :param name: name of the manifest
        :param rename: rename prefix for copying data, should be in form '(inv_number)_(name)'
        :param endpoints: dataframe with all files uploaded in batch and their uuids, must contain columns ['ID','Origin']
        :return: mask of endpoint dataframe that have images relating to this manifest
        """
        raise NotImplementedError()

    def create_manifest(self, info: pd.Series, endpoints: pd.DataFrame, urls: dict, local_id: str) -> Manifest | None:
        """
        Method to create a manifest from a row with information about the mineral.

        The endpoints dataframe must have the following column: Origin, ID
        - Origin - reference to file uploaded to image server (TUD server address in our case) - EG, .../12749_1061462_greenockiet4.jpg
        - ID - uuid of the image when uploaded to the image service

        The info series columns of interest for matching
        - rename - EG, 000_000000_name

        :param info: row for item of interest containing metadata and identifier in filename when uploaded to local server
        :param endpoints: dataframe with all images uploaded in batch and their uuids
        :param urls: url extensions for this batch
        :param local_id: local url for local preview
        :return:
        """
        metadata = self.create_metadata(info) # extract metadata and format
        manifest = Manifest( # create the manifest without items
            id=local_id,
            label=info["name"],
            metadata=metadata,
        )

        item_series = self.get_item_info(info["name"], info["rename"], endpoints) # get the endpoint info for this item (all images corresponding to file)

        # check if any items found
        item_series_nan = item_series.dropna(subset=["rename"])
        if item_series_nan.empty:
            logger.warning(f"NO ITEMS FOUND in endpoints - {info['rename']}\nItem series = \n{item_series.head()}")
            return None

        # try to add items
        items = self.add_items(manifest, item_series_nan, urls)
        if "" in items: # check if something went wrong when connecting to image service of in creation process
            logger.warning(f">> Not creating manifest {info['rename']}")
            return None
        first_item = items[0] # set first item in list to have as thumbnail for the manifest
        thumbnail = create_thumbnail(manifest, first_item, urls) # create the thumbnail # TODO - change this if other filetypes if not possible
        return manifest

    def create_metadata(self, info: pd.Series) -> list[KeyValueString]:
        """
        Method to create KeyValuePairs for the metadata of this manifest. Transformation into dict of values
        :param info: row with fields for that particular manifest
        :return:
        """
        field_values = self.metadata_preprocessing(info)

        if field_values.keys() != self.metadata_labels.keys(): # check implementation.
            e = "Keys of metadata labels and processed metadata dict do not match. Check implementation of self.metadata_labels and self.metadata_preprocessing."
            logger.error(e)
            raise ValueError(e)

        res: list[KeyValueString] = []

        for key, label_map in self.metadata_labels.items():
            # skip keys we don't have a corresponding argument for
            if key not in field_values:
                continue

            value = field_values[key]
            if is_missing(value):
                continue

            # Create language maps:
            # label_map currently is like {"nl": "Naam", "en": "Name"}
            # convert to IIIF language map format: {"nl": ["Naam"], "en": ["Name"]}
            label_lang_map = {lang: [lbl] for lang, lbl in label_map.items()}

            # If value is a list/tuple: iterate items and create one KeyValueString per item
            if isinstance(value, (list, tuple)):
                # parts = ", ".join([str(item).strip() for item in value if not is_missing(item)])
                parts = [str(item).strip() for item in value if not is_missing(item)]

                if not parts:
                    continue
                kv = KeyValueString(label=label_lang_map, value=parts)
                res.append(kv)
            else:
                # Scalar value -> single KeyValueString
                value_text = str(value).strip()
                value_lang_map = {lang: [value_text] for lang in label_map.keys()}
                kv = KeyValueString(label=label_lang_map, value=value_lang_map)
                res.append(kv)
        return res

    def add_items(self, manifest: Manifest, items: pd.DataFrame, urls: dict) -> list[str]:
        """
        Method that creates and adds images given in [items] in canvases to the given manifest.
        :param manifest: the manifest to add canvases to
        :param items: the content to add to the manifest
        :param urls: url extensions for this manifest
        :return:
        """
        canvases = []
        uuids = []
        i = 1
        for _, row in items.iterrows():
            c = create_image_canvas(manifest, row.uuid, i, urls, logger) # TODO - check for self.type
            if c is None:
                logger.warning(f"Could not create canvas for {row['uuid']} image no. {i}")
                return [""]
            i += 1
            uuids.append(row.uuid)
            canvases.append(c)
        return uuids