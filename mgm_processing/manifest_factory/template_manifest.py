import pandas as pd
from iiif_prezi3 import config
import logging
from mgm_processing.manifest_factory.manifest_creator import ManifestCreator

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"
logger = logging.getLogger(__name__)

class TemplateManifest(ManifestCreator):
    rights_notice = ''
    metadata_labels = {
        "": {
            "nl": "",
            "en": "",
        }
    }

    def metadata_preprocessing(self, info: pd.Series) -> dict:
        raise NotImplementedError()

    def get_item_info(self, name: str, rename: str, endpoints: pd.DataFrame) -> pd.DataFrame:
        raise NotImplementedError()