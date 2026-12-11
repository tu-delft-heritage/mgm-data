from pathlib import Path
import shutil
from tqdm import tqdm

root = Path(__file__).parent.parent.parent
FOLDER = root / "output/images/26_08_14_gowan"
NF = FOLDER.parent / (FOLDER.name + "_export")
NF.mkdir(parents=True, exist_ok=True)

assert NF.exists()
print(NF)

def rename(p):
    cmps = p.stem.split("_")
    new = [cmps[0], cmps[1]]
    if cmps[-1].isdigit():
        new.append(cmps[-1])
    return "_".join(new) + '.jpg'

for f in tqdm(FOLDER.glob("*.jpg")):
    if f.stem.startswith('.'): continue
    r = rename(f)
    shutil.copy(str(f), NF/r)
