"""Edge checks for keyed sprites, used to decide what to show on the review page.

edges(img) -> (halo, fringe): among soft edge pixels (alpha 0.1..0.9), the share LIGHTER (halo) or DARKER (fringe)
than the nearest fully opaque pixel by more than 40 levels. Comparing with the nearest opaque pixel, not the object's
mean colour, keeps a light rim or a dark outline that is part of the art from counting; what remains is colour the
art next to it does not have: background spill from keying or a wrong downscale.
body_diff(a, b) -> mean |a - b| over pixels opaque in both (eroded 2 px): ~0 means the same artwork.

Usage: python edge_metrics.py sprite.png [other.png]
"""
import sys

import numpy as np
from PIL import Image
from scipy import ndimage


def edges(img):
    a = np.asarray(img.convert('RGBA')).astype(np.float64)
    al = a[..., 3] / 255
    opaque = al > 0.98
    soft = (al > 0.1) & (al < 0.9)
    if not opaque.any() or soft.sum() < 4:
        return None, None
    lum = a[..., :3].mean(2)
    _, (iy, ix) = ndimage.distance_transform_edt(~opaque, return_indices=True)
    d = lum - lum[iy, ix]
    n = soft.sum()
    return round(float(((d > 40) & soft).sum() / n), 3), round(float(((d < -40) & soft).sum() / n), 3)


def body_diff(img_a, img_b):
    a = np.asarray(img_a.convert('RGBA')).astype(np.float64)
    b = np.asarray(img_b.convert('RGBA')).astype(np.float64)
    if a.shape != b.shape:
        return None
    m = ndimage.binary_erosion((a[..., 3] > 250) & (b[..., 3] > 250), iterations=2)
    return round(float(np.abs(a[..., :3] - b[..., :3]).mean(2)[m].mean()), 2) if m.any() else None


if __name__ == '__main__':
    a = Image.open(sys.argv[1])
    print('halo, fringe:', edges(a))
    if len(sys.argv) > 2:
        b = Image.open(sys.argv[2])
        print('other halo, fringe:', edges(b), ' body diff:', body_diff(a, b))
