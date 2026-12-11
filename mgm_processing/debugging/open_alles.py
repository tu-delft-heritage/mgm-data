import webbrowser
from pathlib import Path

universal_viewer = "https://uv-v4.netlify.app/#?manifest="

root = Path(__file__).resolve().parent.parent.parent
rel_path = "output/manifests/export1"

directory = root / rel_path

print(directory)
input("right?")

localhost = "http://localhost:8000"

for url in directory.glob("*.json"):
    name = Path(url).name
    the_url = f"{universal_viewer}{localhost}/{rel_path}/{name}"
    print(f"Opening {the_url}")
    webbrowser.open(the_url)

    input("Close the browser tab/window, then press Enter to open the next URL...")