"""
Turn a painting into a one-colour stencil and trace it to vector outlines
for enclosure.py to cut into the lid.

    python3 enclosure/art/make_stencil.py painting.jpg enclosure/art/nihang.json

Tuned for a figure painted on plain paper (the 19th-century Company-school
Nihang study the lid art is traced from). Needs numpy, scipy, Pillow and
matplotlib. Writes the outlines normalised to a height of 1.0, y up, centred
on the figure, plus a preview PNG next to the JSON.

Strokes are thickened to at least ~0.8 mm at the default 64 mm print height so
a 0.4 mm nozzle can resolve them.
"""

import json
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

from vectorize import trace


def keep_big(mask, min_px):
    lab, n = nd.label(mask)
    if n == 0:
        return mask
    sz = nd.sum(mask, lab, range(1, n + 1))
    return np.isin(lab, 1 + np.where(sz >= min_px)[0])


def stencil(path):
    im = np.asarray(Image.open(path).convert("RGB")).astype(float)
    R, G, B = im[..., 0], im[..., 1], im[..., 2]
    lum = 0.299 * R + 0.587 * G + 0.114 * B
    yellow = (R + G) / 2 - B                      # the paper is warm; the figure is white or dark

    fig = (yellow < 20) | (lum < 185)
    fig[:30] = False                              # mount edge at the top of the scan
    fig = nd.binary_opening(fig, iterations=2)
    fig = nd.binary_closing(fig, iterations=6)
    fig = nd.binary_fill_holes(fig)
    fig = keep_big(fig, fig.sum() // 2)           # largest blob = the figure

    L = nd.gaussian_filter(lum, 1.5)
    dark = (L < 130) & nd.binary_dilation(fig, iterations=3)      # turban, shield, sword, staff
    dark = keep_big(nd.binary_opening(dark, iterations=3), 900)
    lines = (L < nd.gaussian_filter(lum, 10) - 16) & fig & ~dark   # the painter's pencil lines
    lines = keep_big(nd.binary_opening(lines, iterations=1), 250)
    lines = nd.binary_dilation(lines, iterations=4)
    edge = fig & ~nd.binary_erosion(fig, iterations=12)            # outline of the silhouette

    ink = nd.gaussian_filter((dark | lines | edge).astype(float), 3.0) > 0.5
    ink = keep_big(ink, 500)
    holes = nd.binary_fill_holes(ink) & ~ink
    ink |= holes & ~keep_big(holes, 300)          # fill pinholes too small to print
    return ink


def normalise(loops):
    """Height 1, centred on the figure, y up."""
    allp = np.vstack(loops)
    x0, x1 = allp[:, 0].min(), allp[:, 0].max()
    y0, y1 = allp[:, 1].min(), allp[:, 1].max()
    s = 1.0 / (y1 - y0)
    out = [[[round((x - (x0 + x1) / 2) * s, 5), round(((y0 + y1) / 2 - y) * s, 5)] for x, y in lp] for lp in loops]
    return out, (x1 - x0) / (y1 - y0)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    ink = stencil(src)
    loops, aspect = normalise(trace(ink))
    json.dump({"aspect": round(aspect, 4), "loops": loops}, open(dst, "w"), separators=(",", ":"))
    out = np.full(ink.shape, 255, np.uint8)
    out[ink] = 0
    Image.fromarray(out).save(dst.rsplit(".", 1)[0] + "-preview.png")
    print(f"{len(loops)} loops, {sum(len(l) for l in loops)} points, aspect {aspect:.3f}")
