"""Copy the current state of an asset folder into History/<label> before a rebuild.

python snapshot.py <asset_dir> <label>

asset.json key used: snapshot (list of files and folders to keep); missing entries are skipped.
An existing label gets a numeric suffix instead of being overwritten.
"""
import json
import shutil
import sys
from pathlib import Path

DEFAULT = ["Blender", "Exports", "Textures", "Previews", "Source", "README.md", "Verification.json", "asset.json"]


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: snapshot.py <asset_dir> <label>")
    asset, label = Path(sys.argv[1]).resolve(), sys.argv[2]
    cfg = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
    target = asset / "History" / label
    n = 2
    while target.exists():
        target = asset / "History" / f"{label}_{n}"
        n += 1
    target.mkdir(parents=True)
    kept = []
    for entry in cfg.get("snapshot", DEFAULT):
        src = asset / entry
        if src.is_dir():
            shutil.copytree(src, target / entry)
            kept.append(entry)
        elif src.is_file():
            shutil.copy2(src, target / entry)
            kept.append(entry)
    print(f"snapshot {target.relative_to(asset)}: {', '.join(kept) or 'nothing to keep'}")


if __name__ == "__main__":
    main()
