import pandas as pd
from iiif_prezi3 import config, KeyValueString
import logging
import re
from mgm_processing.manifest_factory.manifest_creator import ManifestCreator
from mgm_processing.manifest_factory.utils import unlist, is_missing

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"
logger = logging.getLogger(__name__)


def get_rename(filename: str, require_extension: bool = True) -> str | None:
    """
    Extract the base stem from filenames of the form:
        <num1>_<num2>_<name>.jpg
        <num1>_<num2>_<name>_<int>.jpg

    Examples:
        123_456_my_name.jpg           -> 123_456_my_name
        123_456_my_name_2.jpg         -> 123_456_my_name
        123_456_name_123_test.jpg     -> 123_456_name_123_test
        123_456_name_123_test_42.jpg  -> 123_456_name_123_test
    """

    _PATTERN = re.compile(r'^(\d+_\d+|\d+)_.+?(?:_\d+)?\.jpg$')
    _PATTERN_NO_EXT = re.compile(r'^(\d+_\d+|\d+)_.+?(?:_\d+)?$')

    pattern = _PATTERN if require_extension else _PATTERN_NO_EXT
    match = pattern.match(filename.lower())

    if not match:
        logger.warning(f">> Could not extract filename stem from filename {filename}")
        return None
    else:
        return match.group(1)

def replace_fk(s: str | list[str]) -> str | list[str]:
    replacements = {
        "FKB": "Fluorescentie Kast Boven",
        "FKM": "Fluorescentie Kast Midden",
        "FKO": "Fluorescentie Kast Onder",
        "FK": "Fluorescentie Kast",
    }
    if isinstance(s, str):
        for k, v in replacements.items():
            s = s.replace(k, v)
        return s
    elif isinstance(s, list):
        v = [replace_fk(l) for l in s]
        return v
    else:
        raise ValueError(f"Unsupported type {type(s)}")


class MineralPhotoManifest(ManifestCreator):
    rights_notice = '<span>TU Delft Science Centre. <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a> <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/" title="CC BY-NC-ND 4.0"><img src="https://licensebuttons.net/l/by-nc-nd/4.0/88x31.png"/></a></span>'
    metadata_labels = {
        "title": {
            "nl": "Naam",
            "en": "Name",
        },
        "inventory": {
            "nl": "Inventarisnummer(s)",
            "en": "Inventory number(s)",
        },
        "location": {
            "nl": "Locatie van oorsprong",
            "en": "Location of origin",
        },
        "museum_place": {
            "nl": "Vitrine in MGM",
            "en": "Cupboard in MGM",
        },
        "classification": {
            "nl": "Nickel-Strunz classificaties",
            "en": "Nickel-Strunz classifications",
        },
        "materials": {
            "nl": "Materialen",
            "en": "Materials",
        },
        "rights": {
            "nl": "Rechten",
            "en": "Rights",
        },
    }

    def metadata_preprocessing(self, info: pd.Series) -> dict:
        title = info["name"]
        inventory = [info.mgm_nr, ("RGM. " + str(info.nat_nr))] if not is_missing(info.nat_nr) else [info.mgm_nr]
        location = info.location
        country_of_origin = info.country
        museum_place = info.vitrine
        classification = info.mineral_classifications
        materials = info.materials

        classification = unlist(classification) if not is_missing(classification) else None
        materials = unlist(materials) if not is_missing(materials) else None

        # combine location and country_of_origin only if at least one is present
        if not (is_missing(location) and is_missing(country_of_origin)):
            if is_missing(location):
                location_together = str(country_of_origin).strip()
            elif is_missing(country_of_origin):
                location_together = str(location).strip()
            else:
                location_together = f"{location.strip()}, {country_of_origin.strip()}"
        else:
            location_together = None

        # map metadata keys to provided values
        field_values = {
            "title": title,
            "inventory": inventory,
            "location": location_together,
            "museum_place": replace_fk(museum_place) if not is_missing(museum_place) else museum_place,
            "classification": classification,
            "materials": materials,
            "rights": self.rights_notice,
        }
        return field_values

    def get_item_info(self, name: str, rename: str, endpoints: pd.DataFrame) -> pd.DataFrame:
        """
        Get the corresponding endpoint uuids for the manifest identified by [rename].

        :param info: series with
        """
        rename_t = get_rename(rename, False)
        image_series = pd.Series([rename_t], name="image").str.lower()
        mask = pd.merge(image_series, endpoints, left_on="image", right_on="rename", how="left")
        if mask.dropna().empty:
            logger.warning(f"No images found for {name}, rename = {rename_t}\n{endpoints['rename'].head()}")
        return mask
