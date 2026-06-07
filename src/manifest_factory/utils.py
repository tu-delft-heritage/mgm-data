import math

import requests
from iiif_prezi3 import Manifest, Canvas


def unlist(l: str) -> list[str]:
    """ Helper for annoying CSV read from Pandas """
    res = l.replace("'", "").replace("[", "").replace("]", "").split(", ")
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