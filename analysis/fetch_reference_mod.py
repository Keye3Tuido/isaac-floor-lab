"""Retrieve only text/source metadata from the user's public reference repository."""
from pathlib import Path
from urllib.request import Request, urlopen
import base64
import json

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://api.github.com/repos/Keye3Tuido/Boss-Direction-Statistics"
request = Request(f"{BASE}/git/trees/main?recursive=1", headers={"Accept": "application/vnd.github+json"})
tree = json.load(urlopen(request, timeout=45))
output = ROOT / "reference" / "bds_source"
output.mkdir(exist_ok=True)
records = []
for entry in tree.get("tree", []):
    if entry["type"] != "blob" or not entry["path"].lower().endswith((".lua", ".md", ".txt", ".json", ".xml")):
        continue
    try:
        blob = json.load(urlopen(Request(entry["url"], headers={"Accept": "application/vnd.github+json"}), timeout=45))
        data = base64.b64decode(blob["content"])
        if b"\x00" in data:
            continue
        path = output / entry["path"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        records.append({"path": entry["path"], "url": entry["url"], "size": len(data)})
        print(entry["path"], len(data), flush=True)
    except Exception as error:
        print("ERROR", entry["path"], repr(error), flush=True)
(output / "source_manifest.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
print(f"Retrieved {len(records)} text files")
