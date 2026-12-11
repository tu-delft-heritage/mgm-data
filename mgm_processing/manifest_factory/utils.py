import math

import requests
from iiif_prezi3 import Manifest, Canvas, KeyValueString


def unlist(l: str) -> list[str]:
    """ Helper for annoying CSV read from Pandas """
    res = l.replace("'", "").replace("[", "").replace("]", "").split(",")
    res = [r.strip() for r in res]
    return res

def is_missing(v) -> bool:
    # None is missing
    if v is None:
        return True
    # float NaN
    if isinstance(v, float):
        return math.isnan(v)
    # strings: empty or 'nan' or only whitespace
    if isinstance(v, str):
        s = v.strip()
        return s == "" or s.lower() == "nan"
    # lists/tuples: missing if empty or all elements missing
    if isinstance(v, (list, tuple)):
        # consider it missing if after filtering out missing items nothing remains
        remaining = [item for item in v if not is_missing(item)]
        return len(remaining) == 0
    # other types: consider present
    return False


def create_thumbnail(resource: Manifest | Canvas, uuid: str, urls: dict) -> Canvas:
    info = requests.get(f"{urls['thumbnail']}/{uuid}/info.json").json()
    sizes = info.get("sizes")

    thumbnail = resource.create_thumbnail_from_iiif(
        url=f"{urls['thumbnail']}/{uuid}",
        preferred_width=200,
    )
    service = thumbnail[0].make_service(
        id=f"{urls['thumbnail_v3']}/{uuid}",
        type="ImageService3",
        profile="level0",
        sizes=sizes,
    )
    service_dict = service.model_dump()
    service_dict["@context"] = "http://iiif.io/api/image/3/context.json"
    thumbnail[0].service = [service_dict]
    return thumbnail

def multilang_labelmap(languages: list[str], labels: list[str]) -> dict[str, list[str]]:
    """
    creates { "en": ["label"], "nl": ["label"] } for all languages and corresponding labels
    :param languages:
    :param labels:
    :return:
    """
    label_language_map = {lang: [lbl] for lang, lbl in zip(languages, labels)}
    return label_language_map

def create_image_canvas(manifest: Manifest, uuid: str, i: int, urls: dict, logger) -> Canvas | None:
    """
    Create canvas for given manifest containing images with the given UUID and
    :param manifest: manifest to which to add the canvas to
    :param uuid: UUID of the image to add to the canvas
    :param i: number of the image to add to the canvas w.r.t. the manifest's images
    :param urls: base urls for the image service (given in config)
    :return:
    """
    def get_ids(uuid: str) -> dict:
        """
        Helper function, creates the full URLs to the endpoints of the image service
        :param uuid: UUID of the image
        :return:
        """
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
    try:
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
            url=f"{urls['home_v3']}/{uuid}",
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
    except Exception as ex:
        logger.warning(f"Creation of canvas failed for following UUID: {uuid}\nError: {ex}")
        return None