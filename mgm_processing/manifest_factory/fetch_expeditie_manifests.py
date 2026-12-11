"""
Fetch existing IIIF manifests for expedition reports ("expeditieverslagen")
from the dlc.services image service, add metadata to them, and save them
locally.

Given a list of IDs, this module

* downloads the manifest already hosted at dlc.services for each id,
* adds metadata to it (see :func:`add_metadata`), and
* writes the result to ``output/manifests/expeditions/<id>.json``.

Manifests are fetched as IIIF Presentation 3 from the dlc.services named query
``string1string2string3`` for the given ``--resource-type`` (default
``expeditieverslagen``); by default all ids in the metadata CSV are processed.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import List

import pandas as pd
import requests
from iiif_prezi3 import Manifest, KeyValueString

from mgm_processing.manifest_factory.utils import is_missing

logger = logging.getLogger(__name__)

# repo_root/output  --  fetch_expeditie_manifests.py -> manifest_factory -> mgm_processing -> repo root
DEFAULT_OUTPUT_DIR = Path(__file__).resolve().parent.parent.parent / "output" / "manifests" / "excursiegidsen"
BASE_URL_TEMPLATE = "https://dlc.services/iiif-resource/v3/7/string1string2string3/mgm/{resource_type}/{id}"
METADATA_LABELS = Path(__file__).resolve().parent / "metadata_labels_pdfs.json"
RESOURCE_TO_META_LABEL = json.load(open(METADATA_LABELS, encoding="utf-8"))
DEFAULT_RESOURCE_TYPE = "excursiegidsen"
DEFAULT_METADATA_CSV = Path(__file__).resolve().parent.parent.parent / "input" / "manifests" / "pdf" / "excursies.csv"
RIGHTS_NOTICE = '<span>TU Delft Science Centre. <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a> <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/" title="CC BY-NC-ND 4.0"><img src="https://licensebuttons.net/l/by-nc-nd/4.0/88x31.png"/></a></span>'
SEP = ";"

def read_metadata_csv(path: str | Path) -> pd.DataFrame:
    """Read a metadata CSV (semicolon-separated, possibly with a UTF-8 BOM)."""
    return pd.read_csv(path, sep=SEP, encoding="utf-8-sig")


def fetch_manifest(id: str, resource_type: str, base_url_template: str = BASE_URL_TEMPLATE) -> dict:
    """
    Download the manifest for [id] from dlc.services for (originally) pdf files such as expedition reports and such.

    :param id: id of the manifest, used as the last path segment of the URL. EG, 'ONO13'
    :param resource_type: type of resource - ['expeditieverlagen', ...]
    :param base_url_template: URL template with ``{resource_type}`` and ``{id}`` placeholders
    :return: the manifest object
    """
    url = base_url_template.format(resource_type=resource_type, id=id)
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    return response.json()


def parse_nav_date(value) -> str | None:
    """
    Convert a CSV date to an IIIF ``navDate`` (``YYYY-MM-DDT00:00:00Z``).

    Accepts ``YYYY``, ``MM/YYYY``, ``DD/MM/YYYY`` and ``Mon/YY`` (e.g. ``Feb/62``); a
    missing month or day defaults to 1. Returns None for missing or unrecognised values.
    """
    if is_missing(value):
        return None
    text = str(value).strip()
    try:
        if m := re.fullmatch(r"(\d{4})", text):
            dt = datetime(int(m[1]), 1, 1)
        elif m := re.fullmatch(r"(\d{1,2})/(\d{4})", text):
            dt = datetime(int(m[2]), int(m[1]), 1)
        elif m := re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", text):
            dt = datetime(int(m[3]), int(m[2]), int(m[1]))
        elif re.fullmatch(r"[A-Za-z]{3}/\d{2}", text):
            dt = datetime.strptime(text, "%b/%y")
        else:
            return None
    except ValueError:
        return None
    return dt.strftime("%Y-%m-%dT00:00:00Z")


def preprocess_info(info: pd.Series) -> pd.Series:
    """
    Derive the fields used in the metadata from a CSV row: ``title`` (from ``name``),
    ``dates`` (expedition start/end combined) and ``rights``.
    """
    info = info.copy()
    info["title"] = info.get("name")
    info["year"] = int(info["year"])
    start, end = info.get("expedition_start"), info.get("expedition_end")
    start = None if is_missing(start) else str(start).strip()
    end = None if is_missing(end) else str(end).strip()
    if start is not None: start = start.replace(".0", "")
    if end is not None: end = end.replace(".0", "")
    if start and end and start != end:
        info["dates"] = f"{start} - {end}"
    else:
        info["dates"] = start or end

    info["rights"] = RIGHTS_NOTICE
    return info


def create_metadata(info: pd.Series, resource_type: str) -> List[KeyValueString]:
    """
    Create IIIF metadata entries for one row of [info], for every key in the labels file
    (``metadata_labels_pdfs.json``) for [resource_type] that has a value in the row.

    :param info: row of metadata for this manifest, eg. a row from a CSV read with pandas
    :param resource_type: key in the labels file, eg. 'expeditieverslagen'
    :return: metadata as list of [KeyValueString]s
    """
    metadata_labels = RESOURCE_TO_META_LABEL[resource_type]
    metadata: List[KeyValueString] = []
    info = preprocess_info(info)

    for key, label_map in metadata_labels.items():
        if key not in info.keys(): continue
        value = info[key]
        if is_missing(value): continue

        label_lang_map = {lang: [lbl] for lang, lbl in label_map.items()}
        if isinstance(value, (list, tuple)):
            # parts = ", ".join([str(item).strip() for item in value if not is_missing(item)])
            parts = [str(item).strip() for item in value if not is_missing(item)]

            if not parts: continue
            kv = KeyValueString(label=label_lang_map, value=parts)
            metadata.append(kv)
        else:
            # Scalar value -> single KeyValueString
            value_text = str(value).strip()
            value_lang_map = {lang: [value_text] for lang in label_map.keys()}
            kv = KeyValueString(label=label_lang_map, value=value_lang_map)
            metadata.append(kv)

    return metadata


def fetch_and_save_manifests(
    ids: list[str],
    resource_type: str = DEFAULT_RESOURCE_TYPE,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
    metadata_csv: str | Path | None = None,
    id_column: str = "ID",
    base_url_template: str = BASE_URL_TEMPLATE,
) -> list[str]:
    """
    Fetch the manifest for each id in [ids], add metadata to it, and save it to [output_dir].

    :param ids: ids of the manifests to fetch
    :param resource_type: dlc.services resource type, eg. 'expeditieverslagen'
    :param output_dir: folder to save the manifests to, as ``<output_dir>/<id>.json``
    :param metadata_csv: optional path to a CSV with metadata to add to the manifests, one row per id
    :param id_column: column in [metadata_csv] used to match rows to ids
    :param base_url_template: URL template with ``{resource_type}`` and ``{id}`` placeholders
    :return: ids of the manifests that were fetched and saved successfully
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    metadata_df = read_metadata_csv(metadata_csv) if metadata_csv is not None else None

    saved: list[str] = []
    for id in ids:
        try:
            manifest = fetch_manifest(id, resource_type, base_url_template)
        except requests.RequestException as ex:
            logger.warning("Could not fetch manifest for id %s: %s", id, ex)
            continue

        for canvas in manifest.get("items", []):
            canvas.pop("metadata", None)

        if metadata_df is not None:
            rows = metadata_df[metadata_df[id_column].astype(str) == str(id)]
            if rows.empty:
                logger.warning("No metadata found for id %s in %s", id, metadata_csv)
            else:
                info = preprocess_info(rows.iloc[0])
                if not is_missing(info["title"]):
                    manifest["label"] = {"nl": [str(info["title"]).strip()]}
                row = rows.iloc[0]
                nav_date = parse_nav_date(row.get("expedition_start")) or parse_nav_date(row.get("report_date")) or parse_nav_date(row.get("year"))
                if nav_date:
                    manifest["navDate"] = nav_date
                else:
                    logger.warning("No usable start or report date for id %s, navDate not set", id)
                metadata = create_metadata(rows.iloc[0], resource_type)
                manifest["metadata"] = [
                    {k: v for k, v in json.loads(kv.json(exclude_none=True)).items() if k != "@context"}
                    for kv in metadata
                ]
                for x in manifest.get("items", []):
                    x["rights"] = "http://creativecommons.org/licenses/by-nc-nd/4.0/"

        try:
            Manifest(**manifest)  # validate before writing
        except Exception as ex:  # noqa: BLE001 - report and keep going
            logger.warning("Manifest for id %s failed validation, saving anyway: %s", id, ex)

        with open(output_dir / f"{id}.json", "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=4, ensure_ascii=False)
        saved.append(id)

    logger.info("Fetched and saved %d/%d manifests to %s", len(saved), len(ids), output_dir)
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ids", nargs="*", help="ids of the manifests to fetch (default: all ids in --metadata-csv)")
    parser.add_argument("--resource-type", default=DEFAULT_RESOURCE_TYPE, help="dlc.services resource type")
    parser.add_argument("--metadata-csv", default=str(DEFAULT_METADATA_CSV), help="CSV with metadata to add to the manifests")
    parser.add_argument("--id-column", default="ID", help="column in --metadata-csv used to match rows to ids")
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR), help="folder to save the manifests to")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    ids = args.ids or read_metadata_csv(args.metadata_csv)[args.id_column].astype(str).tolist()
    saved = fetch_and_save_manifests(
        ids,
        args.resource_type,
        args.output_dir,
        args.metadata_csv,
        args.id_column,
    )
    print(f"Saved {len(saved)}/{len(ids)} manifests to {args.output_dir}")


if __name__ == "__main__":
    main()
