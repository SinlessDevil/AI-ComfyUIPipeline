"""Reference/render comparison sheets, animation contact sheets and a GIF for one render folder.

python review.py <asset_dir> <render_dir> [--publish]

asset.json keys used: compare [{reference, render, name}], anim {cameras}, gif {name, frame_ms},
publish {render_or_sheet_stem: Previews_stem}. --publish copies the results into <asset>/Previews.
"""
import json
import shutil
import sys
from pathlib import Path

from PIL import Image


def side_by_side(ref_path, render_path, out_path, height=640):
    a = Image.open(ref_path).convert("RGB")
    b = Image.open(render_path).convert("RGB")
    a = a.resize((int(a.width * height / a.height), height), Image.LANCZOS)
    b = b.resize((int(b.width * height / b.height), height), Image.LANCZOS)
    sheet = Image.new("RGB", (a.width + b.width, height), "white")
    sheet.paste(a, (0, 0))
    sheet.paste(b, (a.width, 0))
    sheet.save(out_path)


def contact_sheet(frames, out_path, cols=3):
    w, h = Image.open(frames[0]).size
    rows = (len(frames) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows), "white")
    for i, f in enumerate(frames):
        sheet.paste(Image.open(f).convert("RGB"), ((i % cols) * w, (i // cols) * h))
    sheet.save(out_path)


def make_gif(frames, out_path, frame_ms):
    ims = [Image.open(f).convert("RGB").quantize(colors=200, method=Image.Quantize.MEDIANCUT) for f in frames]
    ims[0].save(out_path, save_all=True, append_images=ims[1:], duration=frame_ms, loop=0, optimize=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) < 2:
        raise SystemExit("usage: review.py <asset_dir> <render_dir> [--publish]")
    asset, renders = Path(args[0]).resolve(), Path(args[1]).resolve()
    cfg = json.loads((asset / "asset.json").read_text(encoding="utf-8"))
    made = {}
    for c in cfg.get("compare", []):
        src = renders / f"{c['render']}.png"
        if src.exists():
            out = renders / f"{c['name']}.png"
            side_by_side(asset / c["reference"], src, out)
            made[c["name"]] = out
    for cam in cfg.get("anim", {}).get("cameras", []):
        frames = sorted(renders.glob(f"{cam}_[0-9][0-9][0-9].png"))
        if frames:
            out = renders / f"sheet_{cam}.png"
            contact_sheet(frames, out)
            made[out.stem] = out
    gif_frames = sorted(renders.glob("anim_[0-9][0-9][0-9].png"))
    if gif_frames:
        g = cfg.get("gif", {})
        out = renders / f"{g.get('name', 'Animation')}.gif"
        make_gif(gif_frames, out, g.get("frame_ms", 66))
        made[out.stem] = out
    for stem in [s["name"] for s in cfg.get("shots", [])]:
        if (renders / f"{stem}.png").exists():
            made.setdefault(stem, renders / f"{stem}.png")
    print("review files:", ", ".join(sorted(p.name for p in made.values())))
    if "--publish" in sys.argv:
        prev = asset / "Previews"
        prev.mkdir(exist_ok=True)
        mapping = cfg.get("publish", {})
        for stem, path in made.items():
            target = mapping.get(stem, stem)
            shutil.copy(path, prev / f"{target}{path.suffix}")
        print("published to", prev)


if __name__ == "__main__":
    main()
