from pathlib import Path
import json
import re
from tqdm import tqdm

folder = '/Users/molan/Local Files/heritage.tudelft.nl/apps/iiif/manifests/projects/mgm-hier-collecties/objects/mineralen'

OLD = '<span>TU Delft Science Centre. <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/">CC BY-NC-ND 4.0</a> <a href="https://creativecommons.org/licenses/by-nc-nd/4.0/" title="CC BY-NC-ND 4.0"><img mgm_processing="https://licensebuttons.net/l/by-nc-nd/4.0/88x31.png"/></a></span>'
NEW = OLD.replace('mgm_processing=', 'src=')

fluo_kast_map = {
    "Fluorescentie KastB": "Fluorescentie Kast Boven",
    "Fluorescentie KastM": "Fluorescentie Kast Midden",
    "Fluorescentie KastO": "Fluorescentie Kast Onder",
}

years_old = r'''"label": {
                "nl": [
                    "Jaar"
                ],
                "en": [
                    "Year"
                ]
            },
            "value": {
                "nl": [
                    "[0-9].0"
                ],
                "en": [
                    "1912.0"
                ]
            }'''

rights_old = '"rights": "https://creativecommons.org/licenses/by-nc-nd/4.0/",'
rights_new = rights_old.replace('https', 'http')

def _escape(text: str) -> str:
    """Text as it appears inside a JSON string: " -> \\", \\ -> \\\\, newline -> \\n (no surrounding quotes)."""
    return json.dumps(text, ensure_ascii=False)[1:-1]


def replace_in_json_file(path, replacements, out_path=None, encoding="utf-8", escape=True, validate=True):
    """
    Read a JSON file as text, replace every key of `replacements` with its value, and save it.

    Replacement happens in a single pass, so a value is never replaced again by another key
    (with {"a": "b", "b": "c"}, "a" becomes "b", not "c"). Longer keys win over shorter ones.

    :param path: file to read
    :param replacements: dict {text to find: text to put in its place}
    :param out_path: where to save; None overwrites `path`
    :param escape: write keys and values as normal strings (HTML with plain " quotes is fine);
                   they are JSON-escaped before matching and inserting. Use False to give the
                   text exactly as it appears in the file (already containing \\" etc.)
    :param validate: check that the result is still valid JSON before writing anything
    :return: dict {key: number of occurrences replaced}
    """
    path = Path(path)
    text = path.read_text(encoding=encoding)

    originals = {(_escape(k) if escape else k): k for k in replacements}  # what is searched -> your key
    inserts = {(_escape(k) if escape else k): (_escape(v) if escape else v) for k, v in replacements.items()}
    counts = {k: 0 for k in replacements}

    if inserts:
        pattern = re.compile("|".join(re.escape(k) for k in sorted(inserts, key=len, reverse=True)))

        def substitute(match):
            found = match.group(0)
            counts[originals[found]] += 1
            return inserts[found]

        text = pattern.sub(substitute, text)

    if validate:
        json.loads(text)  # raises before the file is touched if a replacement broke the JSON

    Path(out_path or path).write_text(text, encoding=encoding)
    return counts

for f in tqdm(Path(folder).glob('*.json')):
    # counts = replace_in_json_file(
    #     f,
    #     fluo_kast_map,
    # )
    # c = replace_in_json_file(f, {OLD: NEW})
    c = replace_in_json_file(f, {rights_old: rights_new})