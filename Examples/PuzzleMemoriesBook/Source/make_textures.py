"""Build the leather and paper atlases for the Puzzle Memories book.

Inputs live in ../References, outputs go to ../Textures, debug images to ../Work.
Run with the installed ComfyUI Python (numpy, scipy, Pillow, OpenCV). The BlenderProps
library is found through BLENDER_PROPS_LIB or the repository layout.
"""
import os
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy import ndimage as ndi

HERE = Path(__file__).resolve().parent


def _add_toolkit():
    candidates = [os.environ.get("BLENDER_PROPS_LIB", ""),
                  HERE.parents[2] / "Pipelines" / "BlenderProps" / "lib"]
    for c in candidates:
        if c and (Path(c) / "bpp_tex.py").exists():
            sys.path.insert(0, str(c))
            return
    raise SystemExit("BlenderProps lib not found: set BLENDER_PROPS_LIB")


_add_toolkit()
sys.path.insert(0, str(HERE))
import book_config as C  # noqa: E402
import bpp_tex as T  # noqa: E402

ROOT = HERE.parent
REF = ROOT / "References"
OUT = ROOT / "Textures"
WORK = ROOT / "Work"
rng = np.random.default_rng(7)

# Board corners in the reference images: top-left, top-right, bottom-right, bottom-left
FRONT_QUAD = [(283, 140), (1004, 125), (1078, 955), (300, 985)]
BACK_QUAD = [(325, 132), (1005, 160), (905, 1000), (163, 960)]
# Distance of the painted gold frame from the board edges (sides, top/bottom), mm.
# The L-shaped corner caps cover 16.5 mm from each edge.
FRAME_MARGIN_MM = (20.0, 21.0)


def leather_mask(img):
    return T.hue_mask(img, (95, 160), s_min=0.55, v_max=0.62)


def main():
    OUT.mkdir(exist_ok=True)
    WORK.mkdir(exist_ok=True)
    T.draw_quad(T.load_rgb(REF / "closed_back.webp"), BACK_QUAD, WORK / "quad_closed_back.png")
    wb = C.COL_BACK[1] - C.COL_BACK[0]
    wf = C.COL_FRONT[1] - C.COL_FRONT[0]
    ws = C.COL_SPINE[1] - C.COL_SPINE[0]
    hh = C.WRAP_H

    # The back view is the clean source: no title. The front reuses it mirrored.
    back = T.rectify(T.load_rgb(REF / "closed_back.webp"), BACK_QUAD, wb, hh)
    T.save_png(back, WORK / "rect_back_raw.png")
    back = T.flatten_light(back, leather_mask(back))
    # The fore-edge side (left on the back) carries the painted caps of the reference;
    # the design is symmetric, so rebuild that side from the clean spine side.
    back = T.mirror_side(back, 0.30, 0.04)
    tile = T.mirrored_tile(back, (int(wb * 0.22), int(hh * 0.28), int(wb * 0.78), int(hh * 0.70)))

    def plain_fill(w, h):
        return T.tile_fill(tile, w, h)

    # Pull the painted frame inwards so the corner caps never cover it.
    px_mm = C.PX_PER_M / 1000.0
    bbox = T.frame_bbox(T.gold_mask(back))
    back, scale = T.fit_design(back, bbox, (FRAME_MARGIN_MM[0] * px_mm, FRAME_MARGIN_MM[1] * px_mm),
                               plain_fill(wb, hh))
    print(f"frame {bbox} scaled {scale[0]:.3f} x {scale[1]:.3f}")
    T.save_png(back, WORK / "rect_back_fitted.png")
    clean = cv2.resize(back[:, ::-1], (wf, hh), interpolation=cv2.INTER_LANCZOS4)
    front = clean.copy()

    # Approved logo, 12% taller, with a soft drop shadow
    logo = T.load_rgba(REF / "logo.png")
    lw = int(wf * 0.94)
    lh = int(round(lw * logo.shape[0] / logo.shape[1] * 1.12))
    logo = cv2.resize(logo, (lw, lh), interpolation=cv2.INTER_LANCZOS4)
    lx, ly = (wf - lw) // 2, int(hh * 0.42 - lh / 2)
    shadow = np.zeros((hh, wf), np.float32)
    shadow[ly + 10:ly + lh + 10, lx + 5:lx + lw + 5] = logo[..., 3]
    front *= (1 - np.clip(ndi.gaussian_filter(shadow, 9) * 0.45, 0, 1))[..., None]
    logo_alpha = T.paste_rgba(front, logo, lx, ly)
    logo_rgb = np.zeros((hh, wf, 3), np.float32)
    logo_rgb[ly:ly + lh, lx:lx + lw] = logo[..., :3]

    # Spine: plain leather strip, darker towards the joints, gold puzzle piece from the cover art
    spine = plain_fill(ws, hh)
    xs = np.linspace(-1, 1, ws)
    spine *= (0.80 + 0.20 * np.cos(xs * np.pi / 2) ** 0.5)[None, :, None]
    px0, py0 = int(wf * 0.40), int(hh * 0.74)
    pc = clean[py0:py0 + int(hh * 0.11), px0:px0 + int(wf * 0.20)]
    pm = T.gold_mask(pc)
    lab, n = ndi.label(pm > 0.5)
    if n:
        keep = lab == (1 + int(np.argmax(ndi.sum(pm, lab, range(1, n + 1)))))
        ys, xs_ = np.where(keep)
        pc = pc[ys.min() - 3:ys.max() + 4, xs_.min() - 3:xs_.max() + 4]
        pm = ndi.binary_fill_holes(keep[ys.min() - 3:ys.max() + 4, xs_.min() - 3:xs_.max() + 4]).astype(np.float32)
        tw = int(ws * 0.62)
        th = int(round(tw * pc.shape[0] / pc.shape[1]))
        pc = cv2.resize(pc, (tw, th), interpolation=cv2.INTER_LANCZOS4)
        pm = T.feather(cv2.resize(pm, (tw, th), interpolation=cv2.INTER_LINEAR), 0.8)[..., None]
        sx, sy = (ws - tw) // 2, int(hh * 0.48 - th / 2)
        spine[sy:sy + th, sx:sx + tw] = spine[sy:sy + th, sx:sx + tw] * (1 - pm) + pc * pm

    # Atlas: outer wrap (back | spine | front), plain leather patch, ribbon sprite
    atlas = np.zeros((C.ATLAS, C.ATLAS, 3), np.float32)
    atlas[:] = clean[int(hh * 0.45), int(wf * 0.5)]
    atlas[0:hh, C.COL_BACK[0]:C.COL_BACK[1]] = back
    atlas[0:hh, C.COL_SPINE[0]:C.COL_SPINE[1]] = spine
    atlas[0:hh, C.COL_FRONT[0]:C.COL_FRONT[1]] = front
    x0, y0, x1, y1 = C.PLAIN_RECT
    atlas[y0:y1, x0:x1] = plain_fill(x1 - x0, y1 - y0) * 0.92
    rx0, ry0, rx1, ry1 = C.RIBBON_RECT
    rib = cv2.resize(T.load_rgba(REF / "bookmark.png"), (rx1 - rx0, ry1 - ry0), interpolation=cv2.INTER_LANCZOS4)
    T.paste_rgba(atlas, rib, rx0, ry0)

    # Height: painted grain, logo plaque, gold, letters and leaves as raised layers
    height = 0.6 * T.detail_height(atlas)
    gold = T.gold_mask(atlas)
    gold[ry0:ry1, rx0:rx1] *= 0.6
    logo_full = np.zeros((C.ATLAS, C.ATLAS), np.float32)
    logo_full[0:hh, C.COL_FRONT[0]:C.COL_FRONT[1]] = logo_alpha
    lrgb = np.zeros_like(atlas)
    lrgb[0:hh, C.COL_FRONT[0]:C.COL_FRONT[1]] = logo_rgb
    lh_ = T.hsv(lrgb)
    letters = ((lh_[..., 1] < 0.42) & (lh_[..., 2] > 0.72) & (logo_full > 0.5)).astype(np.float32)
    leaves = ((lh_[..., 0] > 70) & (lh_[..., 0] < 135) & (lh_[..., 2] > 0.42) & (logo_full > 0.5)).astype(np.float32)
    plaque = (logo_full > 0.5).astype(np.float32)
    height += 0.40 * T.bevel(plaque, 12)
    height += 0.42 * T.bevel(gold, 4) * (1 - letters)
    height += 0.85 * T.bevel(letters, 7)
    height += 0.25 * T.bevel(leaves, 6)
    height = ndi.gaussian_filter(height, 0.8)
    T.save_png(np.clip(height / max(height.max(), 1e-4), 0, 1), OUT / "Leather_Height.png")
    T.save_png(T.height_to_normal(height, 7.5), OUT / "Leather_Normal.png")

    metal = np.clip(T.feather(gold * (1 - letters), 0.7) * 0.45, 0, 1)
    smooth = np.full_like(metal, 0.42)
    smooth = smooth * (1 - plaque) + 0.58 * plaque
    smooth = smooth * (1 - metal) + 0.72 * metal
    smooth = np.where(letters > 0.5, 0.50, smooth)
    T.save_metal_rough(metal, smooth, OUT, "Leather")
    T.save_png(atlas, OUT / "Leather_BaseColor.png")

    make_paper()
    print("textures written")


def make_paper():
    P = C.PAPER
    hexc = T.hexc
    img = np.zeros((P, P, 3), np.float32)
    height = np.zeros((P, P), np.float32)

    # Page face: u = 0 gutter .. 1 fore-edge, v = 0 head .. 1 tail
    r0, r1 = C.PAPER_FACE_ROWS
    fh = r1 - r0
    u = np.linspace(0, 1, P)[None, :]
    v = np.linspace(0, 1, fh)[:, None]
    d_edge = np.minimum(np.minimum(1 - u, v), 1 - v)
    t = np.clip(1 - d_edge / 0.09, 0, 1) ** 1.6
    face = hexc("#fde3bb") * (1 - t[..., None]) + hexc("#f4cc98") * t[..., None]
    g = np.clip(1 - u / 0.16, 0, 1) ** 1.8
    face = face * (1 - 0.85 * g[..., None]) + hexc("#c98547") * (0.85 * g[..., None])
    for inset, strength in ((0.012, 0.10), (0.024, 0.08), (0.036, 0.06)):
        line = np.clip(1 - np.abs(d_edge - inset) / 0.0018, 0, 1) * strength
        line *= np.clip((u - 0.12) / 0.05, 0, 1)
        face = face * (1 - line[..., None]) + hexc("#d9a56a") * line[..., None]
    # painted page stack: thick along the tail, thinner along the fore-edge and head
    for dist, width, count in ((1 - v, 0.045, 6), (1 - u, 0.022, 4), (v, 0.010, 2)):
        band = np.clip(1 - dist / width, 0, 1)
        face = face * (1 - 0.55 * band[..., None]) + hexc("#e9b67c") * (0.55 * band[..., None])
        for k in range(1, count + 1):
            c = width * k / (count + 1)
            ln = np.clip(1 - np.abs(dist - c) / (width * 0.07), 0, 1) * 0.55 * np.ones_like(face[..., 0])
            face = face * (1 - ln[..., None]) + hexc("#c4874f") * ln[..., None]
    # illustrated outline along the outer page edges
    d_out = d_edge * np.ones_like(face[..., 0])
    outline = np.clip(1 - d_out / 0.0040, 0, 1) * 0.65
    face = face * (1 - outline[..., None]) + hexc("#a96a38") * outline[..., None]
    face *= (1 + 0.012 * ndi.gaussian_filter(rng.standard_normal((fh, P)).astype(np.float32), 1.2))[..., None]
    img[r0:r1] = face

    # Page edges: v = 0 board side .. 1 top page, lines run along u
    e0, e1 = C.PAPER_EDGE_ROWS
    eh = e1 - e0
    vv = np.linspace(0, 1, eh)
    lines = np.zeros(eh, np.float32)
    for k in range(1, 9):
        lines += np.exp(-((vv - (k / 9 + rng.uniform(-0.012, 0.012))) / 0.010) ** 2)
    col = hexc("#e3a86d")[None, :] * (1 - 0.35 * lines[:, None]) + hexc("#b9763f")[None, :] * (0.35 * lines[:, None])
    col *= (1 + 0.10 * np.exp(-((vv - 0.97) / 0.03) ** 2))[:, None]
    edge_img = np.repeat(col[:, None, :], P, 1)
    edge_img *= (1 + 0.02 * ndi.gaussian_filter(rng.standard_normal((eh, P)).astype(np.float32), (0.6, 8)))[..., None]
    img[e0:e1] = edge_img
    height[e0:e1] = -np.repeat(lines[:, None], P, 1) * 0.5
    img[r1:e0] = img[r1 - 1]
    T.save_png(img, OUT / "Paper_BaseColor.png")
    T.save_png(T.height_to_normal(ndi.gaussian_filter(height, 0.7), 4), OUT / "Paper_Normal.png")


if __name__ == "__main__":
    main()
