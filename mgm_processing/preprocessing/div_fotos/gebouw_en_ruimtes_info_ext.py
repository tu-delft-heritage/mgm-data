from pathlib import Path
import pandas as pd

"""
Info uit fotonamen halen
Folders in kwestie: 9- > MGM geschiedenis en archief > "gebouw en ruimtes", f"otogalerij MGM"
Naming format: [id].[naam].jpg
Metadata: Naam
"""

root = Path(__file__).parent.parent.parent.parent

COLUMNS = ["id", "name", "order"]
MAIN_FOLDER = Path('/Volumes/LaCie/9 - fotos Michael archief/MGM geschiedenis en archief/')
folder = MAIN_FOLDER / "fotogalerij MGM" # "gebouw en ruimtes"

OUTPUT = root / "input" / "images" / "div_fotos"
OUTPUT_CSV = OUTPUT / "fotogalerij_MGM.csv"
OUTPUT.mkdir(parents=True, exist_ok=True)

SEPARATOR = ". "


res = []
rc = 1
prev_name = ""

for file in folder.glob("*.jpg"):
    if file.stem.startswith("_"): continue
    fname = file.stem
    print(fname)
    components = fname.split(SEPARATOR)
    id = components[0]
    name = SEPARATOR.join(components[1:])
    if name == prev_name:
        rc += 1
        res.append([id, prev_name, rc])
    else:
        rc = 1
        prev_name = name
        res.append([id, prev_name, rc])

df = pd.DataFrame(res, columns=COLUMNS)
print(df)

df.to_csv(OUTPUT_CSV, index=False)


