"""
Put a stencil of a painting on the back silkscreen of the PCB.

    python3 hardware/art/make_pcb_art.py PAINTING [--width MM]

Made for the 19th-century Company-school painting of a Sikh horseman
(Akali/Nihang cavalryman with a matchlock) that the v1.3 board carries. It:

  1. lists every pad, hole and via on the back of the board (via KiCad's own
     Python, so it always matches the current layout),
  2. turns the painting into a one-colour stencil: the horse and rider are cut
     out from the sky and ground, then drawn as their outline, their dark
     areas and the painter's lines,
  3. finds the biggest size and position on the back where no ink lands within
     CLEARANCE of a pad or via, mirrored so it reads correctly from below,
  4. writes it into the .kicad_pcb as filled B.SilkS polygons, grouped as
     "Horseman art" so it can be moved or deleted in one piece. Running the
     script again replaces the group.

Needs numpy, scipy, Pillow and matplotlib, and KiCad 10 for step 1. Writes
horseman-preview.png (the stencil) next to this script. Run
scripts/export.sh afterwards to refresh DRC, Gerbers and renders.
"""

import json
import os
import re
import subprocess
import sys
import uuid

import numpy as np
from matplotlib.path import Path
from PIL import Image
from scipy import ndimage as nd
from scipy.signal import fftconvolve
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "enclosure", "art"))
from vectorize import trace  # noqa: E402

PCB = os.path.join(ROOT, "hardware/kicad/solar-mppt-charge-controller/solar-mppt-charge-controller.kicad_pcb")
KICAD_PY = "/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3"
GROUP = "Horseman art"

PX = 40.0             # raster resolution, pixels per mm
CLEARANCE = 0.8       # ink to pad / via copper (bounding boxes)
EDGE_MARGIN = 1.0     # ink to board edge
MIN_STROKE = 0.18     # JLCPCB's minimum silkscreen line is 0.153 mm
MIN_GAP = 0.15


# ----------------------------------------------------------------- obstacles
DUMP = r'''
import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
bb = b.GetBoardEdgesBoundingBox()
mm = pcbnew.ToMM
out = {"board": [mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetWidth()), mm(bb.GetHeight())], "obst": []}
for fp in b.GetFootprints():
    for p in fp.Pads():
        if p.IsOnLayer(pcbnew.B_Cu) or p.GetDrillSize().x > 0:
            r = p.GetBoundingBox()
            out["obst"].append([mm(r.GetX()), mm(r.GetY()), mm(r.GetWidth()), mm(r.GetHeight())])
for t in b.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        r = t.GetBoundingBox()
        out["obst"].append([mm(r.GetX()), mm(r.GetY()), mm(r.GetWidth()), mm(r.GetHeight())])
print("JSON" + json.dumps(out))
'''


def obstacles():
    res = subprocess.run([KICAD_PY, "-c", DUMP, PCB], capture_output=True, text=True)
    line = next((l for l in res.stdout.splitlines() if l.startswith("JSON")), None)
    if not line:
        sys.exit("could not read the board with KiCad's Python:\n" + res.stderr[-2000:])
    return json.loads(line[4:])


# ----------------------------------------------------------------- stencil
def keep_big(mask, min_px):
    lab, n = nd.label(mask)
    if n == 0:
        return mask
    sz = nd.sum(mask, lab, range(1, n + 1))
    return np.isin(lab, 1 + np.where(sz >= min_px)[0])


def stencil(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(float)
    R, G, B = a[..., 0], a[..., 1], a[..., 2]
    lum = (R + G + B) / 3
    sat = (a.max(2) - a.min(2)) / (a.max(2) + 1)
    h, w = lum.shape
    yy, xx = np.mgrid[0:h, 0:w]
    horizon = int(0.62 * h)                           # where the sky meets the hedge and ground
    hedge = (G > R + 8) & (G >= B - 4) & (abs(yy - horizon - 10) < 28)
    hedge |= (G >= R - 5) & (abs(yy - horizon - 12) < 24) & ((xx < 0.41 * w) | (xx > 0.59 * w))
    above = ((lum < 165) | (sat > 0.22)) & (yy < horizon)          # anything that isn't sky
    below = (nd.gaussian_filter(lum, 1.2) < 92) & (yy >= horizon - 22) & (yy < 0.795 * h)  # dark legs, not ground
    fig = (above | below) & ~hedge
    fig &= ~((xx < 0.207 * w) & (yy > horizon))      # ground strip left of the front hooves
    fig = nd.binary_opening(fig, iterations=2)
    fig = nd.binary_closing(fig, iterations=3)
    fig = keep_big(fig, fig.sum() // 2)
    fig = nd.binary_fill_holes(fig)

    U = 3                                            # work at 3x for smoother strokes
    L = np.asarray(Image.fromarray(lum.astype(np.uint8)).resize((w * U, h * U), Image.LANCZOS)).astype(float)
    F = np.asarray(Image.fromarray((fig * 255).astype(np.uint8)).resize((w * U, h * U), Image.LANCZOS)) > 127
    Ls = nd.gaussian_filter(L, 0.6 * U)
    dark = (Ls < 62) & nd.binary_dilation(F, iterations=2 * U)        # rider's robe, legs, hooves, gun
    dark = keep_big(dark, 40 * U * U)
    lines = (Ls < nd.gaussian_filter(L, 4 * U) - 18) & F & ~dark      # the painter's lines
    lines = nd.binary_dilation(keep_big(lines, 25 * U * U), iterations=1)
    edge = F & ~nd.binary_erosion(F, iterations=int(2.2 * U))         # outline
    ink = nd.gaussian_filter((dark | lines | edge).astype(float), 0.6 * U) > 0.5
    ink = keep_big(ink, 30 * U * U)
    ys, xs = np.where(ink)
    return ink[ys.min():ys.max() + 1, xs.min():xs.max() + 1]


def disc(r):
    y, x = np.ogrid[-r:r + 1, -r:r + 1]
    return x * x + y * y <= r * r


def at_size(ink, width_mm):
    """Resample the stencil to width_mm at PX, then enforce minimum stroke and gap."""
    hpx = int(round(width_mm * PX * ink.shape[0] / ink.shape[1]))
    m = np.asarray(Image.fromarray((ink * 255).astype(np.uint8)).resize(
        (int(round(width_mm * PX)), hpx), Image.LANCZOS)) > 127
    r = max(1, int(MIN_STROKE * PX / 2))
    thin = m & ~nd.binary_opening(m, structure=disc(r))
    m |= nd.binary_dilation(keep_big(thin, int(4 * (MIN_STROKE * PX) ** 2)), structure=disc(max(1, int(0.05 * PX))))
    holes = nd.binary_fill_holes(m) & ~m
    m |= holes & ~keep_big(holes, int((MIN_GAP * PX) ** 2 * 2))
    return keep_big(m, int((MIN_STROKE * PX) ** 2 * 2))


# ----------------------------------------------------------------- placement
def place(ink, ob, width=None):
    bx, by, bw, bh = ob["board"]
    W, H = int(bw * PX) + 1, int(bh * PX) + 1
    keep_out = np.zeros((H, W), bool)
    m = int(EDGE_MARGIN * PX)
    keep_out[:m] = keep_out[-m:] = True
    keep_out[:, :m] = keep_out[:, -m:] = True
    c = CLEARANCE
    for x, y, w, h in ob["obst"]:
        keep_out[max(0, int((y - by - c) * PX)):int((y + h - by + c) * PX) + 1,
                 max(0, int((x - bx - c) * PX)):int((x + w - bx + c) * PX) + 1] = True
    soft = nd.binary_dilation(keep_out, structure=disc(int(1.5 * PX)))   # prefer breathing room
    widths = [width] if width else np.arange(min(bw, bh * ink.shape[1] / ink.shape[0]), 20, -1.0)
    for wmm in widths:
        art = at_size(ink, wmm)[:, ::-1]             # mirrored: it is read from the back
        k = art[::-1, ::-1].astype(float)
        hit = fftconvolve(keep_out.astype(float), k, mode="valid") > 0.5
        if hit.all():
            continue
        near = fftconvolve(soft.astype(float), k, mode="valid")
        cy, cx = (H - art.shape[0]) / 2, (W - art.shape[1]) / 2
        yy, xx = np.mgrid[0:hit.shape[0], 0:hit.shape[1]]
        score = np.where(hit, np.inf, near + 0.02 * np.hypot(yy - cy, xx - cx))
        r0, c0 = np.unravel_index(np.argmin(score), score.shape)
        print(f"art: {wmm:.0f} x {art.shape[0] / PX:.1f} mm at board ({bx + c0 / PX:.1f}, {by + r0 / PX:.1f})")
        return art, bx + c0 / PX, by + r0 / PX
    sys.exit("no room for the art on the back of the board")


# ----------------------------------------------------------------- polygons
def fracture(loops):
    """Turn even-odd nested loops into hole-free polygons by splicing each hole
    into its outline with a zero-width bridge (as KiCad's own image converter
    does). Each hole is bridged to the nearest point of the outline, nearest
    hole first, so no bridge crosses another hole."""
    paths = [Path(lp) for lp in loops]
    depth = []
    for i, lp in enumerate(loops):
        p = lp[0]
        depth.append(sum(1 for j, pj in enumerate(paths) if j != i and pj.contains_point(p)))
    outers = [i for i, d in enumerate(depth) if d % 2 == 0]
    polys = []
    for o in outers:
        holes = [i for i, d in enumerate(depth) if d == depth[o] + 1 and paths[o].contains_point(loops[i][0])]
        P = np.asarray(loops[o])
        if signed_area(P) < 0:
            P = P[::-1]
        hs = [np.asarray(loops[h]) if signed_area(np.asarray(loops[h])) < 0 else np.asarray(loops[h])[::-1] for h in holes]
        while hs:
            tree = cKDTree(P)
            best = None
            for k, Hh in enumerate(hs):
                d, idx = tree.query(Hh)
                j = int(np.argmin(d))
                if best is None or d[j] < best[0]:
                    best = (d[j], k, int(idx[j]), j)
            _, k, i, j = best
            Hh = hs.pop(k)
            P = np.vstack([P[:i + 1], Hh[j:], Hh[:j + 1], P[i:]])
        polys.append(P)
    return polys


def signed_area(p):
    x, y = p[:, 0], p[:, 1]
    return 0.5 * float(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def sexpr_block_end(s, start):
    depth = 0
    for i in range(start, len(s)):
        if s[i] == "(":
            depth += 1
        elif s[i] == ")":
            depth -= 1
            if depth == 0:
                return i + 1
    raise ValueError("unbalanced")


def remove_group(s):
    m = re.search(r'\n\t\(group "%s"' % re.escape(GROUP), s)
    if not m:
        return s
    end = sexpr_block_end(s, m.start() + 2)
    ids = re.findall(r'"([0-9a-f-]{36})"', s[m.start():end])
    s = s[:m.start()] + s[end:]
    for u in ids:
        k = s.find('(uuid "%s")' % u)
        if k < 0:
            continue
        start = s.rfind("\n\t(gr_poly", 0, k)
        s = s[:start] + s[sexpr_block_end(s, start + 2):]
    return s


def write_pcb(polys):
    s = open(PCB).read()
    s = remove_group(s)
    blocks, ids = [], []
    for P in polys:
        u = str(uuid.uuid4())
        ids.append(u)
        pts = " ".join(f"(xy {x:.4f} {y:.4f})" for x, y in P)
        blocks.append(f'\t(gr_poly\n\t\t(pts {pts})\n\t\t(stroke\n\t\t\t(width 0)\n\t\t\t(type solid)\n\t\t)\n'
                      f'\t\t(fill yes)\n\t\t(layer "B.SilkS")\n\t\t(uuid "{u}")\n\t)\n')
    group = f'\t(group "{GROUP}"\n\t\t(uuid "{uuid.uuid4()}")\n\t\t(members ' + " ".join(f'"{u}"' for u in ids) + ")\n\t)\n"
    end = s.rstrip().rfind(")")
    s = s[:end] + "".join(blocks) + group + s[end:]
    open(PCB, "w").write(s)
    print(f"wrote {len(polys)} polygons, {sum(len(p) for p in polys)} points, to B.SilkS")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    width = float(sys.argv[sys.argv.index("--width") + 1]) if "--width" in sys.argv else None
    ink = stencil(sys.argv[1])
    Image.fromarray(np.where(ink, 0, 255).astype(np.uint8)).save(os.path.join(HERE, "horseman-preview.png"))
    art, x0, y0 = place(ink, obstacles(), width)
    loops = trace(art, tol_px=0.8, blur=1.0)
    loops = [[(x0 + x / PX, y0 + y / PX) for x, y in lp] for lp in loops]
    write_pcb(fracture(loops))
