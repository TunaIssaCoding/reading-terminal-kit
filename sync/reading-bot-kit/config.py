"""Kit settings. Copy config.example.json to config.json (next to this file) and edit it,
or point READING_KIT_CONFIG at another file."""
import json, os
from pathlib import Path

HERE = Path(__file__).resolve().parent
_path = Path(os.environ.get("READING_KIT_CONFIG", HERE / "config.json"))
if not _path.exists():
    raise SystemExit(f"Missing {_path}. Copy config.example.json to config.json and set the paths.")
CFG = json.load(open(_path))
for key in ("workshop", "data_repo"):
    if not CFG.get(key) or CFG[key].startswith("/path/to"):
        raise SystemExit(f"Set {key!r} in {_path}.")
CFG.setdefault("branch", "main")
CFG.setdefault("timezone", "UTC")
CFG.setdefault("pdf", True)
CFG.setdefault("chrome_channel", "chrome")
CFG.setdefault("source_labels", {})
CFG.setdefault("paid_publications", {})
CFG.setdefault("paid_hosts", {})
