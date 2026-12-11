from pathlib import Path
import json

FOLDER = Path('')

l = []

for f in FOLDER.glob('*.json'):
    with open(f) as json_file:
        data = json_file.read()

        data_n = data.replace('RGM.', 'RGM. ')
        if "FK" in data_n:
            l.append(f)
    json.dump(json.loads(data_n), open(f, 'w')) #.with_suffix('.json')



