"""Shared helpers: trace a boolean raster into closed outlines (mm, y up)."""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy import ndimage as nd  # noqa: E402


def rdp(p, eps):
    """Ramer-Douglas-Peucker on a closed loop (first point may repeat at the end)."""
    if np.allclose(p[0], p[-1]):
        p = p[:-1]

    def go(a):
        if len(a) < 3:
            return a
        d = a[-1] - a[0]
        n = np.hypot(*d) or 1.0
        dist = np.abs(d[0] * (a[:, 1] - a[0, 1]) - d[1] * (a[:, 0] - a[0, 0])) / n
        i = int(np.argmax(dist))
        if dist[i] > eps:
            return np.vstack([go(a[: i + 1])[:-1], go(a[i:])])
        return np.vstack([a[0], a[-1]])

    k = len(p) // 2
    return np.vstack([go(p[: k + 1])[:-1], go(np.vstack([p[k:], p[:1]]))[:-1]])


def trace(mask, tol_px=0.7, blur=1.0):
    """Outlines of a boolean raster in pixel coordinates (x right, y down).
    Loops nest cleanly, so filling them even-odd gives back the mask."""
    f = nd.gaussian_filter(mask.astype(float), blur)
    f = np.pad(f, 2)
    cs = plt.contour(f, levels=[0.5])
    loops = []
    for path in cs.allsegs[0]:
        if len(path) < 8:
            continue
        pts = rdp(np.asarray(path), tol_px) - 2.0
        if len(pts) >= 4:
            loops.append(pts)
    plt.close("all")
    return loops
