"""Texture helpers: turn painted reference views into flat, engine-ready maps.

Runs in plain Python with numpy, scipy, OpenCV and Pillow (all present in the installed
ComfyUI environment). Images are float32 RGB arrays in 0..1, rows top to bottom.
Normal maps use the OpenGL convention (green = +V), which Blender and Unity expect.
"""
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def load_rgb(path):
    return np.asarray(Image.open(path).convert("RGB")).astype(np.float32) / 255.0


def load_rgba(path):
    return np.asarray(Image.open(path).convert("RGBA")).astype(np.float32) / 255.0


def save_png(arr, path):
    """Save a 0..1 array as 8-bit PNG: (h, w) grey, (h, w, 3) RGB or (h, w, 4) RGBA."""
    a = np.clip(np.asarray(arr) * 255 + 0.5, 0, 255).astype(np.uint8)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(a).save(path)


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], np.float32) / 255.0


def rectify(img, quad, w, h):
    """Warp the quad (TL, TR, BR, BL pixel corners in img) to a flat w x h image."""
    src = np.float32(quad)
    dst = np.float32([(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)])
    m = cv2.getPerspectiveTransform(src, dst)
    return cv2.warpPerspective(img, m, (w, h), flags=cv2.INTER_LANCZOS4, borderMode=cv2.BORDER_REPLICATE)


def draw_quad(img, quad, path):
    """Debug image of a rectify quad over its source."""
    im = (np.clip(img, 0, 1) * 255).astype(np.uint8).copy()
    cv2.polylines(im, [np.int32(quad)], True, (255, 0, 255), 2)
    save_png(im.astype(np.float32) / 255.0, path)


def hsv(img):
    """H in degrees 0..360, S and V 0..1."""
    return cv2.cvtColor(np.clip(img, 0, 1).astype(np.float32), cv2.COLOR_RGB2HSV)


def hue_mask(img, h_range, s_min=0.0, v_min=0.0, v_max=1.0, s_max=1.0):
    h = hsv(img)
    m = ((h[..., 0] > h_range[0]) & (h[..., 0] < h_range[1]) & (h[..., 1] > s_min) & (h[..., 1] <= s_max)
         & (h[..., 2] > v_min) & (h[..., 2] <= v_max))
    return m.astype(np.float32)


def gold_mask(img):
    return hue_mask(img, (28, 62), s_min=0.45, v_min=0.55)


def bevel(mask, px):
    """Rounded height profile rising over px pixels from the mask edge."""
    d = ndi.distance_transform_edt(mask > 0.5)
    return np.clip(d / px, 0, 1) ** 0.6


def feather(mask, px):
    return np.clip(ndi.gaussian_filter(mask.astype(np.float32), px), 0, 1)


def flatten_light(img, mask, sigma=70, clamp=(0.8, 1.25)):
    """Remove a soft lighting gradient measured on the pixels in mask (e.g. plain leather)."""
    lum = img.mean(2)
    low = ndi.gaussian_filter(lum * mask, sigma) / np.maximum(ndi.gaussian_filter(mask, sigma), 1e-3)
    factor = np.clip(np.median(low[mask > 0.5]) / np.maximum(low, 1e-3), *clamp)
    return np.clip(img * factor[..., None], 0, 1)


def mirror_side(img, fraction=0.30, band=0.04, from_right=True):
    """Rebuild one side of a symmetric design from the other (removes one-sided occluders)."""
    w = img.shape[1]
    k, b = int(w * fraction), max(int(w * band), 1)
    ramp = np.clip((k - np.arange(w)) / b, 0, 1)
    if not from_right:
        ramp = ramp[::-1]
    wgt = ramp[None, :, None]
    return img * (1 - wgt) + img[:, ::-1] * wgt


def mirrored_tile(img, box):
    """Seamless tile (2x2 mirror) from a plain region box=(x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    t = img[y0:y1, x0:x1]
    t = np.concatenate([t, t[:, ::-1]], 1)
    return np.concatenate([t, t[::-1]], 0)


def tile_fill(tile, w, h):
    reps = (int(np.ceil(h / tile.shape[0])), int(np.ceil(w / tile.shape[1])), 1)
    return np.tile(tile, reps)[:h, :w].copy()


def frame_bbox(mask, line_fraction=(0.5, 0.8)):
    """Outer bounding box (x0, x1, y0, y1) of a rectangular painted frame in a mask.

    Vertical lines are columns where line_fraction[0] of the middle rows are set,
    horizontal lines are rows where line_fraction[1] of the middle columns are set.
    """
    h, w = mask.shape
    cols = mask[int(h * 0.3):int(h * 0.7)].mean(0)
    rows = mask[:, int(w * 0.3):int(w * 0.7)].mean(1)
    xs = np.where(cols > line_fraction[0])[0]
    ys = np.where(rows > line_fraction[1])[0]
    return int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())


def fit_design(img, bbox, margin_px, background, pad=12, keep_px=(4, 5)):
    """Scale the framed design so its frame sits margin_px=(x, y) from the image edges.

    Use it when geometry (corner caps, clasps) would otherwise cover painted ornaments.
    Everything outside the frame (plus keep_px of bevel and shadow) is replaced by
    background, which also drops painted copies of parts that now exist as geometry.
    Returns the new image and the scale (sx, sy).
    """
    h, w = img.shape[:2]
    x0, x1, y0, y1 = bbox
    tx0, ty0 = margin_px
    tx1, ty1 = w - 1 - tx0, h - 1 - ty0
    sx, sy = (tx1 - tx0) / (x1 - x0), (ty1 - ty0) / (y1 - y0)
    cx0, cy0 = max(x0 - pad, 0), max(y0 - pad, 0)
    crop = img[cy0:min(y1 + pad + 1, h), cx0:min(x1 + pad + 1, w)]
    nw, nh = int(round(crop.shape[1] * sx)), int(round(crop.shape[0] * sy))
    crop = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_LANCZOS4)
    ox, oy = int(round(tx0 - (x0 - cx0) * sx)), int(round(ty0 - (y0 - cy0) * sy))
    mask = np.zeros((nh, nw), np.float32)
    lx0, ly0 = int(round((x0 - cx0 - keep_px[0]) * sx)), int(round((y0 - cy0 - keep_px[0]) * sy))
    lx1, ly1 = int(round((x1 - cx0 + keep_px[1]) * sx)), int(round((y1 - cy0 + keep_px[1]) * sy))
    mask[max(ly0, 0):ly1, max(lx0, 0):lx1] = 1
    mask = feather(mask, 1.5)[..., None]
    out = background.copy()
    a0x, a0y, a1x, a1y = max(ox, 0), max(oy, 0), min(ox + nw, w), min(oy + nh, h)
    sub = crop[a0y - oy:a1y - oy, a0x - ox:a1x - ox]
    m = mask[a0y - oy:a1y - oy, a0x - ox:a1x - ox]
    out[a0y:a1y, a0x:a1x] = out[a0y:a1y, a0x:a1x] * (1 - m) + sub * m
    return out, (sx, sy)


def paste_rgba(dst, rgba, x, y):
    """Alpha-composite rgba onto dst at (x, y) in place; returns the alpha placed in dst's frame."""
    h, w = rgba.shape[:2]
    a = np.clip(rgba[..., 3:4], 0, 1)
    dst[y:y + h, x:x + w] = dst[y:y + h, x:x + w] * (1 - a) + rgba[..., :3] * a
    full = np.zeros(dst.shape[:2], np.float32)
    full[y:y + h, x:x + w] = a[..., 0]
    return full


def detail_height(img, sigma=2.0):
    """High-pass luminance: painted grain and texture as a small height signal."""
    lum = img.mean(2)
    return lum - ndi.gaussian_filter(lum, sigma)


def height_to_normal(height, strength):
    """Tangent-space normal map (OpenGL, 0..1 encoded) from a height field in pixel units."""
    gy, gx = np.gradient(height)
    n = np.dstack([-gx * strength, gy * strength, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    return n * 0.5 + 0.5


def save_metal_rough(metal, smooth, folder, prefix):
    """Unity MetallicSmoothness (R metallic, A smoothness) plus separate Blender maps."""
    folder = Path(folder)
    ms = np.dstack([metal, metal, metal, smooth])
    save_png(ms, folder / f"{prefix}_MetallicSmoothness.png")
    save_png(metal, folder / f"{prefix}_Metallic.png")
    save_png(1 - smooth, folder / f"{prefix}_Roughness.png")
