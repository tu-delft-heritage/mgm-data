from pathlib import Path
import shutil
from typing import Optional

from tqdm import tqdm


"""
According to file name pattern, extract id and order and copy.

Combinations done
- id_at_start_only
    - 'gebouw en ruimtes' | '.'
    - 'fotogalerij MGM' | '.'
    - 'foto's expedities en excursies'
        - 'F20_Absheron Schiereiland 1903 CJ van Loon' | '.' (-> F20)
        - 'Excursie Balearen juni 1926 en promotieonderzoek Sierra Nevada Zermatten 1926' | '.' (-> 1926_granada_zermatten)
        - 'F39_Stage Clausthal Van Lessen 1891 1892' | '.' (-> F39)
        - 'Suriname mogelijk Lawa-expeditie 1902 CJ Van Loon' | '_' | (-> 1902_suriname)
- id_and_order
    - 'expeditieverslagen' | '_' | False
    - 'college en veldwerkverslagen' | '_' | False
    - 'excursiesgidsen en verslagen' | '_' | True
    - 'foto's expedities en excursies/Excursiefotoboeken' | '_' - all inside renamed to F number

"""
ROOT = Path(__file__).parent.parent.parent.parent

MAIN_FOLDER = Path('/Volumes/LaCie/9 - fotos Michael archief/MGM geschiedenis en archief/')
MAIN_OUTPUT_FOLDER = ROOT / "output" / "images" / "div_fotos"

FOLDER = MAIN_FOLDER / "foto's expedities en excursies" / "Excursiefotoboeken"
OUTPUT_FOLDER = MAIN_OUTPUT_FOLDER / "fotos_exp_exc" / "excursiefotoboeken"
OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)
SEPARATOR = "_"

def id_at_start_only():
    input("continue...")
    for file in tqdm(FOLDER.glob("*.jpg")):
        if file.stem.startswith("."): continue
        new_name = file.stem.split(SEPARATOR)[0] + ".jpg"
        shutil.copy(file, OUTPUT_FOLDER / new_name)


def id_and_order(f = FOLDER, o = OUTPUT_FOLDER):
    # input("continue...")
    def iter_images(folder, middle: Optional[str]):
        for file in tqdm(folder.glob("*.jpg")): # recursive
            if file.stem.startswith("."): continue
            components = file.stem.split(SEPARATOR)
            id = components[0]
            order = components[-1]
            new_name = id + "_" + order + ".jpg" if middle is None else id + f"_{middle}_" + order + ".jpg"
            parent_folder = o / id
            parent_folder.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, o / id /new_name)

    iter_images(f, None)
    for f in tqdm(f.rglob('*')):
        if f.is_dir():
            iter_images(f, f.stem)


for folder in tqdm(FOLDER.iterdir()):
    name = folder.stem.split("_")[0]
    new_folder = OUTPUT_FOLDER / name
    new_folder.mkdir(parents=True, exist_ok=True)
    id_and_order(folder, new_folder)
    # input("continue...")


