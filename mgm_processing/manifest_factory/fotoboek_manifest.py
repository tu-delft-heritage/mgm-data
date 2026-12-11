import pandas as pd
from iiif_prezi3 import config, KeyValueString, Manifest
import logging
import re
from mgm_processing.manifest_factory.manifest_creator import ManifestCreator
from mgm_processing.manifest_factory.utils import unlist, is_missing

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"
logger = logging.getLogger(__name__)


class Photobook(ManifestCreator):
    rights_notice = '<span>TU Delft Science Centre. <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a> <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/" title="CC BY-NC-ND 4.0"><img mgm_processing="https://licensebuttons.net/l/by-nc-nd/4.0/88x31.png"/></a></span>'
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