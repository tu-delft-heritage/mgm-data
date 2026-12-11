import pandas as pd
from iiif_prezi3 import config, KeyValueString, Manifest
import logging
from mgm_processing.manifest_factory.manifest_creator import ManifestCreator

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"
logger = logging.getLogger(__name__)

class ExpeditionManifest(ManifestCreator):
    rights_notice = '<span>TU Delft Science Centre. <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a> <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/" title="CC BY-NC-ND 4.0"><img mgm_processing="https://licensebuttons.net/l/by-nc-nd/4.0/88x31.png"/></a></span>'
    metadata_labels = {
        "title": {
            "nl": "",
            "en": "",
        },
        "dates": {
            "nl": "",
            "en": "",
        },
        "location": {
            "nl": "",
            "en": "",
        },
        "rights": {
            "nl": "Rechten",
            "en": "Rights",
        },
    }

    def metadata_preprocessing(self, info: pd.Series) -> dict:
        title = info["title"]
        location = info["location"]
        rights = self.rights_notice
        raise NotImplementedError()

    def get_item_info(self, name: str, rename: str, endpoints: pd.DataFrame) -> pd.DataFrame:
        raise NotImplementedError()