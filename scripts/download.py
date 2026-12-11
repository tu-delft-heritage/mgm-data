import json
import ssl
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import certifi
ctx = ssl.create_default_context(cafile=certifi.where())

to_download = {
    "collegewerkverslagen": ["A79","A80","A81","ONO1","ONO2","ONO3","ONO4","ONO5","ONO6"],
    "excursiegidsen": ["A1", "A47", "A11", "A48", "A13", "A49", "A14", "A5", "A15", "A50", "A16", "A51", "A17", "A52", "A18", "A53",
     "A19", "A54", "A2", "A55", "A20", "A56", "A21", "A57", "A22", "A58", "A23", "A59", "A24", "A6", "A25", "A60",
     "A26", "A61", "A27", "A62", "A28", "A63", "A29", "A64", "A3", "A65", "A30", "A66", "A31", "A67", "A32", "A68",
     "A33", "A69", "A34", "A7", "A35", "A70", "A36", "A71", "A37", "A72", "A39", "A73", "A4", "A74", "A40", "A75",
     "A41", "A76", "A42", "A77", "A43", "A78", "A44", "A8", "A45", "A9", "A46"],
    "fotoboeken": ["F10","F27F28","F11F19","F30","F18","F37","F1F2","F39","F20","F4","F22","F5","F23","F6","F24","F7","F25","F8F9"]
}

s = "https://dlc.services/iiif-resource/v3/7/string1string2string3/mgm"
output_folder = Path(__file__).parent.parent / 'output/manifests/pdfs'
for k, vl in to_download.items():
    failed = []
    nf = output_folder / k
    nf.mkdir(parents=True, exist_ok=True)
    for n in vl:
        if (nf / f"{n}.json").exists(): continue
        url = f"{s}/{k}/{n}"
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"})

            with urllib.request.urlopen(req, timeout=30, context=ctx) as resp:
                data = json.load(resp)

            with open(nf / f"{n}.json", "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except urllib.error.HTTPError as e:
            failed.append(n)
    print(k, failed)
        # print(f"{s}/{k}/{n}")
        # urllib.request.urlretrieve(f"{s}/{k}/{n}", nf / f"{n}.json")