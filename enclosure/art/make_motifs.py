"""
Trace the lid's ornament from two reference images and write outlines for
enclosure.py.

    python3 enclosure/art/make_motifs.py PLATE COIN

PLATE  the "Indo-Persan" plate from Auguste Racinet's L'Ornement polychrome
       (1869-1887, public domain). The black-and-gold arabesque band at the
       bottom of the plate becomes the lid's border.
COIN   a gold Sikh Empire sun on a black background, cropped so the sun is the
       only gold in the middle of the picture.

Writes, next to this script:
  frame.json  the border: the arabesque band in a loop round all four sides,
              with a corner block at each lid screw (a ring round the screw
              and a small quatrefoil).
              Lid coordinates in mm (origin at the lid's front-left corner).
  sun.json    the traced sun, normalised to radius 1.
plus a -preview.png for each.

The band is cleaned up before it is traced: its repeats are aligned and
averaged, and the result is made mirror-symmetric, which removes most of the
print and scan noise. Gold strokes thinner than MIN_STROKE are thickened so a
0.4 mm nozzle can print them. Needs numpy, scipy, Pillow and matplotlib.

The lid numbers below must match enclosure.py (OUTER_W, OUTER_D, the lid screw
positions WALL + BOSS_INSET, and CBORE_R).
"""

import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd

from vectorize import trace

HERE = os.path.dirname(os.path.abspath(__file__))
PX = 40.0                                   # raster resolution, pixels per mm

# --- lid geometry (from enclosure.py)
LID_W, LID_D = 130.8, 96.8
SCREW = 6.4                                 # lid screw centres, in from each edge
CBORE_R = 3.1

# --- frame layout (mm)
RING_R, RULE_T = 4.0, 0.8                   # ring round each screw (centre line, stroke)
BAND_EDGE = 2.6                             # band's outer edge, in from every lid edge
BAND_H = 13.0                               # band height; the corner blocks are BAND_H square
END_BAR = 0.8                               # bar closing each end of a band
MIN_STROKE = 0.5                            # thinnest gold line after thickening

# --- source crops (pixels in the reference images)
PLATE_BAND = (300, 1228, 676, 1374)         # x0, y0, x1, y1 of the arabesque band
COIN_BOX = (140, 165, 392, 418)


def gold(img, box, up, thresh, blur=0.5):
    """Upsampled 'goldness' (mean of red and green) of a crop, and its gold mask."""
    x0, y0, x1, y1 = box
    a = np.asarray(img.crop(box).resize(((x1 - x0) * up, (y1 - y0) * up), Image.LANCZOS)).astype(float)
    lum = nd.gaussian_filter((a[..., 0] + a[..., 1]) / 2, up * blur)
    return lum, lum > thresh


def keep_big(mask, min_px):
    lab, n = nd.label(mask)
    if n == 0:
        return mask
    sz = nd.sum(mask, lab, range(1, n + 1))
    return np.isin(lab, 1 + np.where(sz >= min_px)[0])


def disc_struct(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def thicken(mask, px_per_mm):
    """Widen strokes thinner than MIN_STROKE, leaving bigger shapes alone."""
    r = max(1, int(MIN_STROKE * px_per_mm / 2))
    thin = mask & ~nd.binary_opening(mask, structure=disc_struct(r))
    thin = keep_big(thin, int(3 * (MIN_STROKE * px_per_mm) ** 2))   # real lines, not edge corners
    grow = max(1, int(0.12 * px_per_mm))
    return mask | nd.binary_dilation(thin, structure=disc_struct(grow))


# ----------------------------------------------------------------- band
def band_tile(plate_path):
    """One clean repeat of the arabesque band as a float image (1 = gold),
    centred on a medallion, so its edges fall at the junctions and tiles join."""
    up = 6
    lum, g = gold(Image.open(plate_path).convert("RGB"), PLATE_BAND, up, 95)
    f = lum / 255.0
    prof = g.mean(0) - g.mean()
    ac = np.correlate(prof, prof, "full")[len(prof) - 1:]
    period = 40 * up + int(np.argmax(ac[40 * up:140 * up]))
    k = period // 2

    def mirror_score(c):
        a, b = f[:, c - k:c], f[:, c:c + k][:, ::-1]
        a, b = a - a.mean(), b - b.mean()
        return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))

    # medallion centres are the mirror axes: find the first, then refine each repeat
    c0 = max(range(k, k + period), key=mirror_score)
    centres = []
    c = c0
    while c + k <= f.shape[1]:
        c = max(range(c - 3 * up, c + 3 * up + 1), key=lambda x: mirror_score(x) if k <= x <= f.shape[1] - k else -9)
        centres.append(c)
        c += period
    tiles = [f[:, c - k:c - k + period] for c in centres]
    tile = sum(tiles) / len(tiles)
    tile = (tile + tile[:, ::-1]) / 2          # the motif is mirror-symmetric
    print(f"band: period {period / up:.1f} px, {len(tiles)} repeats averaged, mirror score {mirror_score(centres[0]):.2f}")
    return tile


# ----------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w_mm, h_mm):
        self.w, self.h = w_mm, h_mm
        self.a = np.zeros((int(h_mm * PX) + 1, int(w_mm * PX) + 1), bool)

    def _draw(self, fn, fill):
        im = Image.new("1", (self.a.shape[1], self.a.shape[0]), 0)
        fn(ImageDraw.Draw(im))
        m = np.asarray(im, bool)
        self.a = (self.a | m) if fill else (self.a & ~m)

    def p(self, x, y):
        return (x * PX, (self.h - y) * PX)

    def disc(self, x, y, r, fill=True):
        cx, cy = self.p(x, y)
        self._draw(lambda d: d.ellipse((cx - r * PX, cy - r * PX, cx + r * PX, cy + r * PX), fill=1), fill)

    def rect(self, x0, y0, x1, y1, fill=True):
        a, b = self.p(x0, y1), self.p(x1, y0)
        self._draw(lambda d: d.rectangle((a[0], a[1], b[0], b[1]), fill=1), fill)

    def ring(self, x, y, r, t):
        ring = np.zeros_like(self.a)
        old, self.a = self.a, ring
        self.disc(x, y, r + t / 2)
        self.disc(x, y, r - t / 2, False)
        self.a = old | self.a

    def paste(self, mask, x0, y0):
        """OR a mask (rows top-down) with its bottom-left corner at (x0, y0) mm."""
        h, w = mask.shape
        r0 = int(round((self.h - y0) * PX)) - h
        c0 = int(round(x0 * PX))
        self.a[r0:r0 + h, c0:c0 + w] |= mask

    def save(self, name, loops, meta):
        with open(os.path.join(HERE, name + ".json"), "w") as f:
            json.dump(dict(meta, loops=loops), f, separators=(",", ":"))
        prev = Image.fromarray(np.where(self.a, 0, 255).astype(np.uint8))
        prev.thumbnail((2000, 2000))
        prev.save(os.path.join(HERE, name + "-preview.png"))
        print(f"{name}: {len(loops)} loops, {sum(len(l) for l in loops)} points")


def band_strip(tile, length, H):
    """The band as a mask, length x H mm, with a whole number of repeats
    (each stretched slightly to fit). Row 0 is the band's inner edge."""
    aspect = tile.shape[1] / tile.shape[0]
    n = max(1, round(length / (aspect * H)))
    row = np.tile(tile, (1, n))
    m = np.asarray(Image.fromarray((row * 255).astype(np.uint8)).resize(
        (int(round(length * PX)), int(round(H * PX))), Image.LANCZOS)) > 95
    m = keep_big(thicken(m, PX), int((0.4 * PX) ** 2))
    holes = nd.binary_fill_holes(m) & ~m
    m |= holes & ~keep_big(holes, int((0.45 * PX) ** 2))   # black specks too small to print
    print(f"band: {n} repeats over {length:.1f} mm, stretch {length / (n * aspect * H):.3f}")
    return m


def frame(plate_path):
    tile = band_tile(plate_path)
    W, D, E, H = LID_W, LID_D, BAND_EDGE, BAND_H
    c = Canvas(W, D)
    a0 = E + H                                         # inner edge of the corner blocks
    Lh = W - 2 * (a0 + END_BAR)
    Lv = D - 2 * (a0 + END_BAR)
    hb, vb = band_strip(tile, Lh, H), band_strip(tile, Lv, H)
    # each band's inner edge faces the middle of the lid
    c.paste(hb[::-1, ::-1], a0 + END_BAR, E)          # front
    c.paste(hb, a0 + END_BAR, D - E - H)              # back
    c.paste(np.rot90(vb, -1), E, a0 + END_BAR)        # left
    c.paste(np.rot90(vb, 1), W - E - H, a0 + END_BAR)  # right
    for x0 in (a0, W - a0 - END_BAR):                  # end bars of the front and back bands
        for y0 in (E, D - E - H):
            c.rect(x0, y0, x0 + END_BAR, y0 + H)
    for y0 in (a0, D - a0 - END_BAR):                  # end bars of the side bands
        c.rect(E, y0, a0 + END_BAR, y0 + END_BAR)     # overlap the front/back bars: an L, not a point
        c.rect(W - a0 - END_BAR, y0, W - E, y0 + END_BAR)
    # corner blocks: a ring round the screw and a quatrefoil in the inner corner
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        x = SCREW if sx > 0 else W - SCREW
        y = SCREW if sy > 0 else D - SCREW
        c.ring(x, y, RING_R, RULE_T)
        c.disc(x, y, CBORE_R + 0.45, False)
        qx = (a0 - 3.4) if sx > 0 else W - (a0 - 3.4)
        qy = (a0 - 3.4) if sy > 0 else D - (a0 - 3.4)
        for k in range(4):
            ang = math.pi / 4 + k * math.pi / 2
            c.disc(qx + 1.05 * math.cos(ang), qy + 1.05 * math.sin(ang), 0.95)
    loops = trace(c.a, tol_px=0.9, blur=1.2)
    out = [[[round(x / PX, 4), round(LID_D - y / PX, 4)] for x, y in lp] for lp in loops]
    c.save("frame", out, {"lid": [LID_W, LID_D], "band_h": H, "band_edge": E})


# ----------------------------------------------------------------- sun
def sun(coin_path):
    up = 6
    lum, g = gold(Image.open(coin_path).convert("RGB"), COIN_BOX, up, 140, blur=0.7)
    g = keep_big(g, (2 * up) ** 2)
    holes = nd.binary_fill_holes(g) & ~g
    g |= holes & ~keep_big(holes, (4 * up) ** 2)       # scratches in the gold face
    ys, xs = np.where(g)
    cy, cx = (ys.min() + ys.max()) / 2, (xs.min() + xs.max()) / 2
    ry, rx = (ys.max() - ys.min()) / 2, (xs.max() - xs.min()) / 2
    # the photo is slightly squashed: stretch it back to a circle, radius 18 mm at PX
    R = 18.0
    size = int(2 * R * PX) + 1
    yy, xx = np.mgrid[0:size, 0:size].astype(float)
    sy = cy + (yy - size / 2) / (R * PX) * ry
    sx = cx + (xx - size / 2) / (R * PX) * rx
    f = nd.map_coordinates(nd.gaussian_filter(g.astype(float), up * 0.6), [sy, sx], order=1)
    m = f > 0.5
    rr = np.hypot(yy - size / 2, xx - size / 2) / (R * PX)
    m &= ~((rr > 0.40) & (rr < 0.425))                 # reopen the gap between the face and the crosses
    m = keep_big(thicken(m, PX), int((0.6 * PX) ** 2))
    c = Canvas(2 * R, 2 * R)
    c.a = m
    loops = trace(m, tol_px=0.9, blur=1.2)
    out = [[[round((x - size / 2) / (R * PX), 5), round((size / 2 - y) / (R * PX), 5)] for x, y in lp] for lp in loops]
    c.save("sun", out, {})


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    frame(sys.argv[1])
    sun(sys.argv[2])
