import pandas as pd
from iiif_prezi3 import config, KeyValueString, Manifest, Canvas

from src.manifest_factory.manifest_creator import ManifestCreator
from src.manifest_factory.utils import unlist, is_missing, create_thumbnail

config.configs['helpers.auto_fields.AutoLang'].auto_lang = "nl"

def create_canvas(manifest: Manifest, uuid: str, i: int, urls: dict) -> Canvas:
    def get_ids(uuid: str) -> dict:
        uuid_url = f"{urls['home']}/{uuid}"
        canvas_id = f"{uuid_url}/canvas/c/1"
        return {
            "canvas": canvas_id,
            "anno_page": f"{canvas_id}/page",
            "anno": f"{canvas_id}/page/image",
            "image": uuid_url,
        }

    ids = get_ids(uuid)
    # service in image needs service3 w/ context, w/h, profile
    canvas = manifest.make_canvas_from_iiif(
        id=ids["canvas"],
        label=f"Canvas {i}",
        anno_page_id=ids["anno_page"],
        anno_id=ids["anno"],
        url=ids["image"],
        rights="https://creativecommons.org/licenses/by-nc-nd/4.0/",
        requiredStatement=KeyValueString(
            label="Attribution",
            value="<span>TU Delft Science Centre. <a href=\"https://creativecommons.org/licenses/by-nc-nd/4.0/\">CC BY-NC-ND 4.0</a> <a href=\"https://creativecommons.org/licenses/by-nc-nd/4.0/\" title=\"CC BY-NC-ND 4.0\"><img src=\"https://licensebuttons.net/l/by-nc-nd/4.0/88x31.png\"/></a></span>"
        )
    )
    sizes = canvas.set_hwd_from_iiif(
        url=f"{urls['thumbnail']}/{uuid}",
    )
    width = canvas.items[0].items[0].body.width
    canvas.items[0].items[0].body.width = sizes["width"]
    height = canvas.items[0].items[0].body.height
    canvas.items[0].items[0].body.height = sizes["height"]

    service = canvas.items[0].items[0].body.make_service(
        id=f"{urls['home_v3']}/{uuid}",
        type="ImageService3",
        profile="level2",
        width=width,
        height=height,
    )
    service_dict = service.model_dump()
    service_dict["@context"] = "http://iiif.io/api/image/3/context.json"
    canvas.items[0].items[0].body.service = [service_dict]

    thumbnail = create_thumbnail(canvas, uuid, urls)
    return canvas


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

    def create_metadata(self, info: pd.Series) -> list[KeyValueString]: # TODO: MAY EXTRACT MORE LOGIC TO OTHER CLASS
        title = info["name"]
        inventory = [info.mgm_nr, info.nat_nr]
        location = info.location
        country_of_origin = info.country_of_origin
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
            "museum_place": museum_place,
            "classification": classification,
            "materials": materials,
            "rights": self.rights_notice,
        }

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

    def add_items(self, manifest: Manifest, items: pd.DataFrame, urls: dict) -> str:
        canvases = []
        uuids = []
        i = 1
        for _, row in items.iterrows():
            c = create_canvas(manifest, row.uuid, i, urls) # TODO - check uuid in other types
            i += 1
            uuids.append(row.uuid)
            canvases.append(c)
        return uuids[0]



    def get_item_info(self, info: pd.Series, endpoints: pd.DataFrame) -> pd.DataFrame:
        images = info["filename"]
        image_series = pd.Series(images, name="image").str.lower()
        mask = pd.merge(image_series, endpoints, left_on="image", right_on="file", how="left")
        return mask

