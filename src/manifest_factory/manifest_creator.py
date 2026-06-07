from __future__ import annotations
from abc import ABC, abstractmethod
import pandas as pd

from iiif_prezi3 import Manifest, Canvas, KeyValueString
from src.manifest_factory.utils import create_thumbnail


class ManifestCreator(ABC):
    """
    Abstract class for creating a manifest.
    """

    def create_manifest(self, info: pd.Series, endpoints: pd.DataFrame, urls: dict, local_id: str) -> Manifest:
        metadata = self.create_metadata(info)
        manifest = Manifest(
            id=local_id,
            label=info["name"],
            metadata=metadata,
        )

        item_series = self.get_item_info(info, endpoints)
        first_item = self.add_items(manifest, item_series, urls)
        thumbnail = create_thumbnail(manifest, first_item, urls)
        return manifest

    @abstractmethod
    def create_metadata(self, info: pd.Series) -> list[KeyValueString]:
        """
        Method to create KeyValuePairs for the metadata of this manifest.
        :param info: row with fields for that particular manifest
        :return:
        """
        pass

    @abstractmethod
    def add_items(self, manifest: Manifest, items: pd.DataFrame, urls: dict) -> str:
        """
        Method to add the items to canvases and to the manifest. Returns the uuid of the first image/uuid of a thumbnail image.
        TODO - how to get thumbnail image for pdf/video?
        :param manifest:
        :param items:
        :param urls:
        :return:
        """
        pass

    @abstractmethod
    def get_item_info(self, info: pd.Series, endpoints: pd.DataFrame) -> pd.DataFrame:
        """
        Transform endpoints and manifest info for adding items
        :param info:
        :param endpoints:
        :return:
        """
        pass