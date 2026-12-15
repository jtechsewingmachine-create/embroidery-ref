"""Redraw a flat artwork picture as clean vector layers (redraw workflow step 2, A-075).

  python toolkit/redraw.py outline samples/reference/p06_chatgpt_peacock.png --height 150 -o samples/redraw/p07_a

Layer (a), outline: the design's silhouette as smooth cubic Bezier curves fitted to the picture's outer edge
(sub-pixel), split only at real corners (feather, leaf and beak tips). Where the silhouette is an outline line
(gold + dark edges, then colour inside) it becomes the outline satin: ONE width for the whole design (median of the
picture's band), outer edge on the silhouette. Where the edge belongs to solid gold (stems, feet, beak) it is left
to layer (b). White holes inside the design smaller than HOLE_MIN or narrower than HOLE_W are filled.
Writes <out>.svg (mm), <out>_overlay.png, <out>_zoom_<name>.jpg and <out>.json with the checks:
deviation from the picture's edge, closed paths, kinks (tangent jumps away from the marked corners), satin width.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from skimage.measure import find_contours

sys.path.insert(0, str(Path(__file__).parent))
from trace_art import classify, skeleton_lines  # noqa: E402

TOL, MAX_DEV, KINK_DEG = 0.05, 0.3, 3.0      # mm fit tolerance; allowed deviation (A-075); tangent break at a joint
CORNER_DEG, HOLE_MIN, HOLE_W, SOLID_FROM, SOLID_RUN, TIP_RUN = 45.0, 3.0, 1.0, 3.0, 3.0, 9.0   # deg; mm2; mm; band over SOLID_FROM mm for over
# SOLID_RUN mm of edge is solid gold (stem, foot, beak), not an outline line
COLOURS = ("ivory", "blue", "green", "maroon")


# ---------- cubic Bezier fitting (Schneider, Graphics Gems 1990) ----------

def bez(c, t):
    t = np.asarray(t)[:, None]
    return (1 - t) ** 3 * c[0] + 3 * (1 - t) ** 2 * t * c[1] + 3 * (1 - t) * t ** 2 * c[2] + t ** 3 * c[3]


def bez_d(c, t):
    t = np.asarray(t)[:, None]
    return 3 * (1 - t) ** 2 * (c[1] - c[0]) + 6 * (1 - t) * t * (c[2] - c[1]) + 3 * t ** 2 * (c[3] - c[2])


def _unit(v):
    return v / (np.linalg.norm(v) + 1e-12)


def _fit_one(p, u, t1, t2):
    b = [(1 - u) ** 3, 3 * (1 - u) ** 2 * u, 3 * (1 - u) * u ** 2, u ** 3]
    A1, A2 = b[1][:, None] * t1, b[2][:, None] * t2
    tmp = p - (b[0] + b[1])[:, None] * p[0] - (b[2] + b[3])[:, None] * p[-1]
    C = np.array([[(A1 * A1).sum(), (A1 * A2).sum()], [(A1 * A2).sum(), (A2 * A2).sum()]])
    X = np.array([(A1 * tmp).sum(), (A2 * tmp).sum()])
    seg = np.linalg.norm(p[-1] - p[0])
    try:
        al1, al2 = np.linalg.solve(C, X)
    except np.linalg.LinAlgError:
        al1 = al2 = -1
    if not (1e-3 * seg < al1 < 2 * seg and 1e-3 * seg < al2 < 2 * seg):   # degenerate or looping: Wu/Barsky
        al1 = al2 = seg / 3
    return np.array([p[0], p[0] + al1 * t1, p[-1] + al2 * t2, p[-1]])


def _params(p):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return d / d[-1]


def _newton(c, p, u):
    q, q1 = bez(c, u) - p, bez_d(c, u)
    c2 = np.array([6 * (c[2] - 2 * c[1] + c[0]), 6 * (c[3] - 2 * c[2] + c[1])])
    q2 = (1 - u)[:, None] * c2[0] + u[:, None] * c2[1]
    num, den = (q * q1).sum(1), (q1 * q1 + q * q2).sum(1)
    return np.clip(u - np.where(np.abs(den) > 1e-12, num / den, 0), 0, 1)


def fit_cubic(p, t1, t2, tol):
    """Polyline p (N,2) between fixed end tangents -> list of cubic control arrays within tol (Schneider)."""
    if len(p) == 2:
        d = np.linalg.norm(p[1] - p[0]) / 3
        return [np.array([p[0], p[0] + d * t1, p[1] + d * t2, p[1]])]
    u = _params(p)
    c = _fit_one(p, u, t1, t2)
    for _ in range(4):
        err = np.linalg.norm(bez(c, u) - p, axis=1)
        if err.max() <= tol:
            return [c]
        if err.max() > tol * 8:
            break
        u = _newton(c, p, u)
        c = _fit_one(p, u, t1, t2)
    err = np.linalg.norm(bez(c, u) - p, axis=1)
    if err.max() <= tol:
        return [c]
    i = int(np.clip(np.argmax(err), 1, len(p) - 2))
    tc = _unit(p[i - 1] - p[i + 1])
    return fit_cubic(p[:i + 1], t1, tc, tol) + fit_cubic(p[i:], -tc, t2, tol)


def fit_path(p, closed, corners, tol):
    """Smooth polyline -> cubic segments, broken (G0) only at corner indices, G1 everywhere else."""
    n = len(p)
    k = 4                                                  # tangent from 4 px each side (points are smoothed)
    if closed:
        cs = sorted(set(corners)) or [0]
        runs = [(cs[i], cs[(i + 1) % len(cs)] + (n if i + 1 == len(cs) else 0)) for i in range(len(cs))]
        if len(cs) == 1:
            runs = [(cs[0], cs[0] + n)]
    else:
        cs = sorted(set([0, n - 1] + list(corners)))
        runs = list(zip(cs[:-1], cs[1:]))
    out = []
    for a, b in runs:
        idx = np.arange(a, b + 1) % n
        q = p[idx]
        if len(q) < 6:                                     # a few px between close corners: straight, no loop
            out.append(np.array([q[0], q[0] + (q[-1] - q[0]) / 3, q[0] + 2 * (q[-1] - q[0]) / 3, q[-1]]))
            continue
        smooth_a = closed and a not in corners
        t1 = _unit(p[(a + k) % n] - p[(a - k) % n]) if smooth_a else _unit(q[min(k, len(q) - 1)] - q[0])
        t2 = -t1 if (closed and len(cs) == 1 and not corners) else (
            _unit(q[max(-k - 1, -len(q))] - q[-1]))
        out += fit_cubic(q, t1, t2, tol)
    return out


# ---------- picture edge ----------

def silhouette(m, mm):
    """Sub-pixel outer edge (and kept holes) of everything that is not background white."""
    ink = cv2.morphologyEx((~m["white"]).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    cs, h = cv2.findContours(ink, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    filled = []
    for i, c in enumerate(cs):                           # fix 9: small or slit-thin holes become part of the design
        if h[0][i][3] == -1:
            continue
        hole = np.zeros_like(ink)
        cv2.drawContours(hole, [c], -1, 1, -1)
        width = 2 * cv2.distanceTransform(hole, cv2.DIST_L2, 5).max() * mm
        if cv2.contourArea(c) * mm * mm < HOLE_MIN or width < HOLE_W:
            cv2.drawContours(ink, [c], -1, 1, -1)
            filled.append(round(cv2.contourArea(c) * mm * mm, 2))
    soft = gaussian_filter(ink.astype(np.float32), 1.0)
    loops = [c[:, ::-1] for c in find_contours(soft, 0.5) if len(c) > 20]      # (x, y) px
    return ink, loops, filled


def resample(c, step):
    closed = np.allclose(c[0], c[-1])
    c = c[:-1] if closed else c
    seg = np.linalg.norm(np.diff(np.vstack([c, c[:1]]) if closed else c, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    pts = np.vstack([c, c[:1]]) if closed else c
    n = max(8, int(s[-1] / step))
    t = np.linspace(0, s[-1], n, endpoint=not closed)
    return np.c_[np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])], closed


def turning(p, k, closed=True):
    a, b = p - np.roll(p, k, 0), np.roll(p, -k, 0) - p
    ang = np.degrees(np.arctan2(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0], (a * b).sum(1)))
    if not closed:
        ang[:k] = ang[-k:] = 0
    return ang


def find_corners(p, k, deg, closed=True):
    ang = np.abs(turning(p, k, closed))
    idx = [i for i in range(len(p)) if ang[i] > deg and ang[i] == ang[max(0, i - k):i + k + 1].max()]
    idx = [i for j, i in enumerate(idx) if j == 0 or i - idx[j - 1] > k]
    if closed and len(idx) > 1 and idx[0] + len(p) - idx[-1] <= k:   # the same corner seen at both ends of the loop
        idx.pop()
    return idx


def band(cls, p, normal, mm, max_mm=5.0):
    """Walk inward from edge point p along normal over dark/gold pixels; return (thickness mm, what is inside)."""
    s = np.arange(0, max_mm / mm, 0.5)
    xy = (p + normal * s[:, None]).round().astype(int)
    keep = (xy[:, 0] >= 0) & (xy[:, 1] >= 0) & (xy[:, 0] < cls.shape[1]) & (xy[:, 1] < cls.shape[0])
    c = cls[xy[keep, 1], xy[keep, 0]]
    run = 6                                               # 3 px of the same colour: not an antialias speck
    for i in range(len(c) - run):
        if c[i] >= 3 and (c[i:i + run] == c[i]).all():
            return s[i] * mm, "colour" if c[i] < 7 else "white"
    return max_mm, "solid"


# ---------- layer (a) ----------

def outline_layer(img, height_mm):
    m = classify(img)
    ys = np.nonzero((~m["white"]).any(1))[0]
    mm = height_mm / (ys[-1] - ys[0] + 1)
    cls = np.zeros(img.shape[:2], np.uint8)               # 1 dark, 2 gold, 3.. colours, 7 white
    k3 = np.ones((3, 3), np.uint8)
    gold = cv2.morphologyEx(m["gold"].astype(np.uint8), cv2.MORPH_CLOSE, k3) > 0
    for i, n in enumerate(COLOURS):
        cls[m[n]] = 3 + i
    cls[m["white"]] = 7
    cls[m["dark"]] = 1
    cls[gold] = 2
    ink, loops, filled = silhouette(m, mm)
    paths, widths, solid_runs = [], [], []
    for loop in loops:
        p, closed = resample(loop, 1.0)                                   # 1 px steps
        p = np.c_[gaussian_filter1d(p[:, 0], 1.5, mode="wrap"), gaussian_filter1d(p[:, 1], 1.5, mode="wrap")]
        k = max(3, round(0.5 / mm))                                        # corner window 0.5 mm
        corners = find_corners(p, k, CORNER_DEG)
        segs = fit_path(p, closed, corners, TOL / mm)
        # inward normal: interior is ink
        tang = np.gradient(p, axis=0)
        nrm = _unit_rows(np.c_[-tang[:, 1], tang[:, 0]])
        probe = (p + nrm * 3).round().astype(int)
        inside = ink[np.clip(probe[:, 1], 0, ink.shape[0] - 1), np.clip(probe[:, 0], 0, ink.shape[1] - 1)] > 0
        if inside.mean() < 0.5:
            nrm = -nrm
        bands = [band(cls, p[i], nrm[i], mm) for i in range(len(p))]
        paths.append({"pts": p, "closed": closed, "corners": corners, "segs": segs, "normal": nrm, "bands": bands})
        widths += [t for t, what in bands if what == "colour" and t < SOLID_FROM]
    W = round(float(np.median(widths)), 1)
    return dict(m=m, mm=mm, cls=cls, ink=ink, paths=paths, W=W, filled=filled)


def _unit_rows(v):
    return v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-12)


def sample_segs(segs, per_px=2):
    """Points along the segments, about per_px per pixel of control-polygon length."""
    pts = [bez(c, np.linspace(0, 1, max(4, int(np.linalg.norm(np.diff(c, axis=0), axis=1).sum() * per_px)),
                                endpoint=False)) for c in segs]
    return np.vstack(pts + [segs[-1][3:4]])


def fill_short_runs(ok, n):
    """Runs of False shorter than n samples (wrapping) become True."""
    if ok.all() or not ok.any():
        return ok
    k = int(np.argmax(ok))                                 # rotate so the array starts on a True
    o = np.roll(ok, -k)
    out, i = o.copy(), 0
    while i < len(o):
        if not o[i]:
            j = i
            while j < len(o) and not o[j]:
                j += 1
            if j - i < n:
                out[i:j] = True
            i = j
        else:
            i += 1
    return np.roll(out, k)


def runs_of(ok, value=False):
    """(start, length) of each run of `value` in a closed array, start index unwrapped."""
    if (ok == value).all():
        return [(0, len(ok))]
    k = int(np.argmax(ok != value))
    o, out, i = np.roll(ok, -k), [], 0
    while i < len(o):
        if o[i] == value:
            j = i
            while j < len(o) and o[j] == value:
                j += 1
            out.append(((i + k) % len(ok), j - i))
            i = j
        else:
            i += 1
    return out


def fill_tips(ok, P, ink, n):
    """A non-outline run up to n samples long with a convex (pointing out of the ink) corner in its middle half is a
    tip the outline gold fills, not a stem: stems have corners only at their ends."""
    ok, pts, N = ok.copy(), P["pts"], len(P["pts"])
    for a, L in runs_of(ok):
        if L > n:
            continue
        for c in P["corners"]:
            off = (c - a) % N
            if L / 4 <= off <= 3 * L / 4:
                mid = ((pts[(c - 4) % N] + pts[(c + 4) % N]) / 2).round().astype(int)
                if ink[mid[1], mid[0]]:                    # chord inside the ink: convex corner, a tip
                    ok[(a + np.arange(L)) % N] = True
                    break
    return ok


def kink_points(P):
    """Tangent breaks at joints that are not marked corners, and cusps/loops inside a segment."""
    cpts = P["pts"][P["corners"]] if P["corners"] else np.zeros((0, 2))
    segs, bad = P["segs"], []
    pairs = list(zip(segs, segs[1:] + (segs[:1] if P["closed"] else [])))
    for a, b in pairs:
        if len(cpts) and np.linalg.norm(cpts - a[3], axis=1).min() < 1.0:
            continue
        ta, tb = _unit(bez_d(a, [1.0])[0]), _unit(bez_d(b, [0.0])[0])
        if np.degrees(np.arccos(np.clip(ta @ tb, -1, 1))) > KINK_DEG:
            bad.append(a[3])
    for c in segs:
        sp = np.linalg.norm(bez_d(c, np.linspace(0.02, 0.98, 49)), axis=1)
        if np.linalg.norm(c[3] - c[0]) > 1 and sp.min() < 0.05 * sp.mean():
            bad.append(bez(c, [0.5])[0])
    return np.array(bad).reshape(-1, 2)


def checks(r):
    mm, out = r["mm"], {"paths": [], "W_mm": r["W"]}
    for P in r["paths"]:
        dense = sample_segs(P["segs"])
        # deviation picture edge -> curve (nearest dense sample)
        from scipy.spatial import cKDTree
        d1, _ = cKDTree(dense).query(P["pts"])
        d2, _ = cKDTree(P["pts"]).query(dense)
        dev = np.r_[d1, d2] * mm
        kinks = kink_points(P)
        joints = [float(np.linalg.norm(a[3] - b[0]) * mm) for a, b in zip(P["segs"], P["segs"][1:] + P["segs"][:1])]
        if not P["closed"]:
            joints = joints[:-1]
        line = [t for t, w in P["bands"] if w == "colour" and t < SOLID_FROM]
        out["paths"].append({
            "closed": P["closed"], "length_mm": round(float(np.linalg.norm(np.diff(dense, axis=0), axis=1).sum() * mm)),
            "bezier_segments": len(P["segs"]), "corners": len(P["corners"]),
            "dev_max_mm": round(float(dev.max()), 3), "dev_p99_mm": round(float(np.percentile(dev, 99)), 3),
            "open_joints_over_0.01mm": sum(j > 0.01 for j in joints), "kinks": len(kinks),
            "kink_xy_px": [[int(x), int(y)] for x, y in kinks[:20]],
            "outline_share": round(float(P["outline_ok"].mean()), 3),
            "band_mm_p10_p50_p90": [round(float(v), 2) for v in np.percentile(line, [10, 50, 90])] if line else [],
            "band_off_W_over_0.3mm_share": round(float(np.mean(np.abs(np.array(line) - r["W"]) > MAX_DEV)), 3)
            if line else 0.0})
    out["filled_holes_mm2"] = r["filled"]
    out["pass"] = all(p["dev_max_mm"] <= MAX_DEV and p["open_joints_over_0.01mm"] == 0 and p["kinks"] == 0
                      for p in out["paths"]) and r["W"] >= 1.5
    return out


def rails(r):
    """Outline satin as two rails per loop: outer = fitted edge, inner = edge offset inward by W (tips fill solid).
    Returns the band mask (only where the edge is an outline line), inner rail segments and the solid-gold runs."""
    from shapely.geometry import Polygon
    from scipy.spatial import cKDTree
    mm, W = r["mm"], r["W"] / r["mm"]
    shape = r["ink"].shape
    band_all = np.zeros(shape, np.uint8)
    edge_xy, edge_ok = [], []
    for P in r["paths"]:
        dense = sample_segs(P["segs"])
        poly = Polygon(dense).buffer(0)
        hole = _is_hole(P, r["ink"])
        inner = poly.buffer(W) if hole else poly.buffer(-W, join_style=2, mitre_limit=10)
        ring = inner.difference(poly) if hole else poly.difference(inner)
        for g in getattr(ring, "geoms", [ring]):
            ext = np.array(g.exterior.coords).round().astype(np.int32)
            cv2.fillPoly(band_all, [ext], 1)
            for h in g.interiors:
                cv2.fillPoly(band_all, [np.array(h.coords).round().astype(np.int32)], 0)
        P["inner_poly"] = inner
        ok = np.array([w == "colour" and t < SOLID_FROM for t, w in P["bands"]])
        ok = np.convolve(ok.astype(float), np.ones(9) / 9, mode="same") > 0.5   # ignore 1-4 px flickers
        ok = fill_short_runs(ok, round(SOLID_RUN / mm))  # short gold joins are still the outline
        ok = fill_tips(ok, P, r["ink"], round(TIP_RUN / mm))   # gold filling a feather or leaf tip too
        P["outline_ok"] = ok
        edge_xy.append(P["pts"])
        edge_ok.append(ok)
    xy, ok = np.vstack(edge_xy), np.concatenate(edge_ok)
    ys, xs = np.nonzero(band_all)
    near = cKDTree(xy).query(np.c_[xs, ys])[1]
    band = np.zeros(shape, bool)
    band[ys, xs] = ok[near]
    solid = np.zeros(shape, bool)
    solid[ys, xs] = ~ok[near]
    r["band_all"] = band_all > 0                          # the full ring: the outline where no layer (b) part takes over
    return band, solid


def _is_hole(P, ink):
    i = len(P["pts"]) // 2
    x, y = (P["pts"][i] - P["normal"][i] * 3).round().astype(int)     # just outside the inward side
    return bool(ink[y, x])                                             # outside is ink -> this loop is a hole


def _area(p):
    return 0.5 * float(np.dot(p[:, 0], np.roll(p[:, 1], 1)) - np.dot(p[:, 1], np.roll(p[:, 0], 1)))


def svg_path(segs, mm):
    f = lambda q: "%.3f,%.3f" % (q[0] * mm, q[1] * mm)
    return "M " + f(segs[0][0]) + " " + " ".join("C %s %s %s" % (f(c[1]), f(c[2]), f(c[3])) for c in segs) + " Z"


def write_svg(r, path):
    mm, (h, w) = r["mm"], r["ink"].shape
    body = []
    for i, P in enumerate(r["paths"]):
        body.append('<path id="edge_%d" d="%s" style="fill:none;stroke:#000;stroke-width:0.1"/>' % (i, svg_path(P["segs"], mm)))
        inner = P["inner_poly"]
        for j, g in enumerate(getattr(inner, "geoms", [inner])):
            if g.is_empty or g.area * mm * mm < 0.5:
                continue
            q, _ = resample(np.array(g.exterior.coords), 1.0)
            segs = fit_path(q, True, find_corners(q, 3, CORNER_DEG), TOL / mm)
            body.append('<path id="inner_rail_%d_%d" d="%s" style="fill:none;stroke:#c08000;stroke-width:0.1"/>'
                        % (i, j, svg_path(segs, mm)))
    Path(path).write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.3f %.3f">\n'
        '<g id="layer_a_outline" data-satin-width-mm="%.1f">\n%s\n</g>\n</svg>\n'
        % (w * mm, h * mm, w * mm, h * mm, r["W"], "\n".join(body)))


def overlay(img, r, band, solid, chk):
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    pic = cv2.addWeighted(bgr, 0.55, np.full_like(bgr, 255), 0.45, 0)
    over = pic.copy()
    over[band] = (255, 200, 0)                                        # outline satin: cyan
    over[solid] = (230, 60, 0)                                         # solid gold edge: to layer (b)
    pic = cv2.addWeighted(over, 0.55, pic, 0.45, 0)
    clean = np.full_like(bgr, 255)
    clean[r["ink"] > 0] = (235, 235, 235)
    clean[band] = (55, 175, 212)                                       # gold
    clean[solid] = (200, 220, 240)
    for P in r["paths"]:
        dense = sample_segs(P["segs"]).round().astype(np.int32)
        for im in (pic, clean):
            cv2.polylines(im, [dense], P["closed"], (0, 0, 0), 1, cv2.LINE_AA)
        for c in P["corners"]:
            cv2.circle(pic, tuple(P["pts"][c].round().astype(int)), 4, (0, 0, 230), -1, cv2.LINE_AA)
    for pc in chk["paths"]:
        for x, y in pc["kink_xy_px"]:
            cv2.circle(pic, (x, y), 14, (255, 0, 255), 3, cv2.LINE_AA)
    return pic, clean


# ---------- gold line network (layers b, c) ----------

def line_network(img, height_mm, exclude=None):
    """The picture's gold lines: skeleton (minus already drawn pixels), seen width (gold + dark edges) per pixel."""
    from skimage.morphology import skeletonize
    m = classify(img)
    ys = np.nonzero((~m["white"]).any(1))[0]
    mm = height_mm / (ys[-1] - ys[0] + 1)
    k3 = np.ones((3, 3), np.uint8)
    gold = cv2.morphologyEx(m["gold"].astype(np.uint8), cv2.MORPH_CLOSE, k3)
    band = cv2.morphologyEx((m["gold"] | m["dark"]).astype(np.uint8), cv2.MORPH_CLOSE, k3)
    sk_full = skeletonize(gold > 0)
    sk = sk_full & ~exclude if exclude is not None else sk_full
    return dict(m=m, mm=mm, sk=sk, sk_full=sk_full, band=band, gold=gold,
                seen_w=cv2.distanceTransform(band, cv2.DIST_L2, 5) * 2 * mm)


def trace(sk, seeds, mm=0.085):
    """Follow the skeleton through the seed points in order (shortest route between consecutive seeds) -> (N, 2) x, y."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import dijkstra
    ys, xs = np.nonzero(sk)
    idx = -np.ones(sk.shape, int)
    idx[ys, xs] = np.arange(len(ys))
    rows, cols, wts = [], [], []
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        y2, x2 = ys + dy, xs + dx
        ok = (y2 < sk.shape[0]) & (x2 >= 0) & (x2 < sk.shape[1])
        ok[ok] = sk[y2[ok], x2[ok]]
        rows.append(idx[ys[ok], xs[ok]]), cols.append(idx[y2[ok], x2[ok]])
        wts.append(np.full(ok.sum(), np.hypot(dy, dx)))
    g = coo_matrix((np.concatenate(wts), (np.concatenate(rows), np.concatenate(cols))), shape=(len(ys),) * 2).tocsr()
    pts = np.c_[xs, ys]
    snap = [int(np.argmin(np.hypot(*(pts - np.array(s)).T))) for s in seeds]
    out = [pts[snap[0]].astype(float)[None]]
    for a, b in zip(snap, snap[1:]):
        while True:
            dist, pred = dijkstra(g, directed=False, indices=a, return_predecessors=True)
            if np.isfinite(dist[b]):
                break
            # the line is cut (an outline band crosses it): bridge the smallest gap towards b, if short
            reach = np.nonzero(np.isfinite(dist))[0]
            to_b = dijkstra(g, directed=False, indices=b)
            other = np.nonzero(np.isfinite(to_b))[0]
            d = np.hypot(*(pts[reach][:, None, :] - pts[other][None, :, :]).transpose(2, 0, 1))
            i, j = np.unravel_index(np.argmin(d), d.shape)
            if d[i, j] * mm > BRIDGE_MM:
                raise ValueError("no gold line joins %s and %s" % (pts[a].tolist(), pts[b].tolist()))
            out.append(_walk(pred, a, reach[i], pts))
            a = other[j]
        out.append(_walk(pred, a, b, pts))
    return np.vstack(out)


def _walk(pred, a, b, pts):
    seg, v = [], b
    while v != a:
        seg.append(v)
        v = pred[v]
    return pts[seg[::-1] + [] if seg else [a]].astype(float)


TAPER_MAX_MM = 3.0                   # a line end tapers over at most this; thinner for longer = a thin line
BRIDGE_MM = 1.5                      # a traced line may jump a cut this long (an outline band crossing it)
OVERLAP_MM, REACH_MM, CONE_DEG = 0.3, 2.5, 60.0   # overlap at joins; furthest an end looks for its join, how far off


def join_end(p, tangent, target_xy, tree, mm, local_w):
    """Where a line end goes: to the nearest other line centre within REACH_MM and CONE_DEG of its direction, plus
    OVERLAP_MM past it ("joined"), else on by half the picture's line width ("free end"). Returns (end point, kind)."""
    if tree is not None:
        idx = tree.query_ball_point(p, REACH_MM / mm)
        if idx:
            v = target_xy[idx] - p
            d = np.linalg.norm(v, axis=1)
            ok = (v @ tangent) > np.cos(np.radians(CONE_DEG)) * d
            if ok.any():
                j = np.array(idx)[ok][np.argmin(d[ok])]
                u = _unit(target_xy[j] - p)
                return target_xy[j] + u * OVERLAP_MM / mm, "joined"
    return p + tangent * local_w / 2 / mm, "free end"


def width_profile(path, net, edge_mm):
    """Seen width along a path: gold width plus one dark edge each side, capped at the band width."""
    xy = path.round().astype(int)
    gw = cv2.distanceTransform(net["gold"], cv2.DIST_L2, 5)[xy[:, 1], xy[:, 0]] * 2 * net["mm"]
    return np.minimum(net["seen_w"][xy[:, 1], xy[:, 0]], gw + 2 * edge_mm)


def shape_region(net, exclude, seed, clip=None, pieces=False):
    """A solid gold part (beak): the gold + dark region containing seed, minus pixels already drawn, inside the
    clip polygon (a rough loop drawn round the part, so it cannot run into the lines it touches).
    pieces=True (feet): the picture's gold inside the clip as the dark lines cut it, smoothed, nothing taken out:
    every toe, claw and branch piece is its own shape and the dark lines between them stay open."""
    if pieces:
        lasso = np.zeros_like(net["band"])
        cv2.fillPoly(lasso, [np.array(clip, np.int32)], 1)
        reg = (gaussian_filter((net["m"]["gold"] & (lasso > 0)).astype(np.float32), 1.2) > 0.5)
        n, lab, st, _ = cv2.connectedComponentsWithStats(reg.astype(np.uint8), connectivity=4)
        return np.isin(lab, [i for i in range(1, n) if st[i, 4] * net["mm"] ** 2 > 0.5])
    inner_dark = net["m"]["dark"] & (cv2.distanceTransform(net["band"], cv2.DIST_L2, 5) * net["mm"] > 0.45)
    reg = (net["band"] > 0) & ~exclude & ~inner_dark      # dark lines inside the part (toes, mouth) stay as gaps
    if clip is not None:
        lasso = np.zeros_like(net["band"])
        cv2.fillPoly(lasso, [np.array(clip, np.int32)], 1)
        reg &= lasso > 0
    n, lab = cv2.connectedComponents(reg.astype(np.uint8), connectivity=8)
    keep = [lab[seed[1], seed[0]]] + ([] if clip is None else          # every piece of the part inside the loop
            [i for i in range(1, n) if (lab == i).sum() * net["mm"] ** 2 > 2.0])
    return np.isin(lab, [k for k in keep if k])


def auto_strokes(net, region, exclude, mm, pair_deg=45.0, node_mm=0.8, spur_mm=0.6, min_mm=1.5):
    """Gold strokes inside a region, found by good continuation: skeleton pieces meeting at a junction are one
    stroke when they continue each other within pair_deg (the straightest pairs first). -> list of (N, 2) x, y."""
    from scipy.spatial import cKDTree
    lasso = np.zeros(net["gold"].shape, np.uint8)
    cv2.fillPoly(lasso, [np.array(region, np.int32)], 1)
    sk = net["sk_full"] & (lasso > 0) & ~exclude           # centre lines of the whole gold, minus what is drawn
    chains = [np.array(c, float)[:, ::-1] for c in skeleton_lines(None, sk) if len(c) > 1]
    length = lambda c: np.linalg.norm(np.diff(c, axis=0), axis=1).sum() * mm
    ends = np.array([c[i] for c in chains for i in (0, -1)])
    tree = cKDTree(ends)
    deg = np.array([len(tree.query_ball_point(e, node_mm / mm)) for e in ends])
    keep = [i for i, c in enumerate(chains) if length(c) >= spur_mm or (deg[2 * i] > 1 and deg[2 * i + 1] > 1)]
    chains = [chains[i] for i in keep if length(chains[i]) >= 0.3]
    ends = np.array([c[i] for c in chains for i in (0, -1)])
    tree = cKDTree(ends)
    k = max(3, round(0.5 / mm))
    tang = np.array([_unit(c[min(k, len(c) - 1)] - c[0]) if i == 0 else _unit(c[max(-k - 1, -len(c))] - c[-1])
                     for c in chains for i in (0, -1)])           # pointing from the end into its chain
    cand = []
    for a in range(len(ends)):
        for b in tree.query_ball_point(ends[a], node_mm / mm):
            if b > a and b // 2 != a // 2:
                ang = np.degrees(np.arccos(np.clip(tang[a] @ -tang[b], -1, 1)))
                if ang < pair_deg:
                    cand.append((ang, a, b))
    partner = {}
    for ang, a, b in sorted(cand):
        if a not in partner and b not in partner:
            partner[a], partner[b] = b, a
    used, out = set(), []

    def walk(a):
        seq = []
        while a is not None and a // 2 not in used:
            used.add(a // 2)
            seq.append(chains[a // 2] if a % 2 == 0 else chains[a // 2][::-1])
            a = partner.get(a ^ 1)
        return np.vstack(seq)

    for a in range(len(ends)):
        if a // 2 not in used and a not in partner:
            out.append(walk(a))
    for i in range(len(chains)):
        if i not in used:
            out.append(walk(2 * i))
    # rings (flower centres) belong to their flower, and short hooks that fold back are junction blobs: not strokes
    span = lambda c: np.linalg.norm(c[-1] - c[0]) * mm
    return [c for c in out if length(c) >= min_mm and span(c) > max(2.0, 0.25 * length(c))]


def centres_of(raw, skip, shape):
    """Raster of all traced paths except part `skip` (so auto strokes do not re-find clicked lines)."""
    m = np.zeros(shape, np.uint8)
    for n, ps in raw.items():
        if n != skip:
            for p in ps:
                cv2.polylines(m, [p.round().astype(np.int32)], False, 1, 3)
    return m


def parts_layer(img, height_mm, parts, exclude, outline_centre, W):
    """parts: {name: {"type": "line" | "strokes" | "inner", "lines": [[[x, y], ...], ...]} | {"type": "shape", "seed": [x, y], "clip": [[x, y], ...]}}.
    A line follows the picture's gold line through its points, is smoothed and fitted as Beziers, and each end is
    extended to join another line's centre (or the layer (a) outline) with an overlap; width = one per part:
    max(W, the picture's median). A shape is a solid gold part redrawn by its edge, like the outline."""
    net = line_network(img, height_mm, exclude=exclude)
    mm, edge = net["mm"], 0.34
    raw = {n: [trace(net["sk_full"], s, mm) for s in P.get("lines", [])] for n, P in parts.items()}   # clicks say which line
    lines_px = max(3, round(W / mm))
    drawn = exclude | (cv2.dilate(centres_of(raw, None, exclude.shape), np.ones((lines_px, lines_px), np.uint8)) > 0)
    regions = {n: shape_region(net, drawn, P["seed"], P.get("clip"), P.get("pieces", False))
               for n, P in parts.items() if P["type"] == "shape"}
    for r_ in regions.values():
        drawn |= cv2.dilate(r_.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    for n, P in parts.items():
        if P["type"] in ("strokes", "inner") and "region" in P:   # inner: found the same way, one width for the part
            skip = drawn
            if "skip_around" in P:                         # areas left for a later layer (feather eyes and their rings)
                zone = np.zeros(drawn.shape, np.uint8)
                for c in P["skip_around"]["colours"]:
                    zone |= net["m"][c].astype(np.uint8)
                lasso = np.zeros(drawn.shape, np.uint8)
                cv2.fillPoly(lasso, [np.array(P["region"], np.int32)], 1)
                g = 2 * round(P["skip_around"]["grow_mm"] / mm) + 1
                zone = cv2.morphologyEx(zone & lasso, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
                skip = skip | (cv2.dilate(zone, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (g, g))) > 0)
            found = auto_strokes(net, P["region"], skip, mm)
            drop = np.array(P.get("drop", []), float).reshape(-1, 2)   # points marking strokes left for a later layer
            raw[n] += [c for c in found if not len(drop) or np.hypot(*(c[:, None, :] - drop[None]).T).min() > 6]
    centres = outline_centre.copy()
    for n, ps in raw.items():
        for p in ps:
            cv2.polylines(centres, [p.round().astype(np.int32)], False, 1, 3)
    for r_ in regions.values():                           # lines may join onto a shape, 0.5 mm inside its edge
        centres |= cv2.erode(r_.astype(np.uint8), np.ones((2 * round(0.5 / mm) + 1,) * 2, np.uint8))
    details = {}                                          # layer (d): measured from the picture, drawn once, copied
    for n, P in parts.items():
        if P["type"] == "eyes":
            details[n] = feather_eyes(net, drawn, P, mm, W)
        elif P["type"] == "ring":
            # rings: lines are taken out by their centre lines only, so a line that starts at a ring's edge
            # (a petal wedge) does not cut the ring
            thin = exclude | (cv2.dilate(centres_of(raw, None, exclude.shape), np.ones((3, 3), np.uint8)) > 0)
            details[n] = [{"parts": ring_detail(net, thin, P, mm, W)}]
        elif P["type"] == "head_eye":
            got, d = head_eye(net, P, mm)
            details[n] = [{"parts": got, "iris_mm": round(d, 2)}]
    for items in details.values():                       # their gold rings are join targets too (feather spines)
        for it in items:
            for kind, segs, colour, *_ in it["parts"]:
                if kind == "line":
                    cv2.polylines(centres, [sample_segs(segs).round().astype(np.int32)], True, 1, 3)
    out = {}
    for name, spec in parts.items():
        P = out[name] = {"type": spec["type"], "paths": []}
        if spec["type"] in ("eyes", "ring", "head_eye"):
            for it in details[name]:
                for kind, segs, colour, *pic in it["parts"]:
                    pts = sample_segs(segs)
                    P["paths"].append({"kind": kind, "segs": segs, "colour": colour, "w": np.full(len(pts), W),
                                       "pts": pts, "picture": pic[0] if pic else None,
                                       "item": {k: v for k, v in it.items() if k not in ("parts", "eye")}})
            continue
        if spec["type"] == "pearls":
            lines = exclude.copy()                         # the lines as drawn so far, at their real widths
            for P2 in out.values():
                if P2["type"] not in ("pearls", "drops"):
                    for m in part_masks(P2, lines.shape, mm):
                        lines |= m
            room = cv2.distanceTransform((~lines).astype(np.uint8), cv2.DIST_L2, 5)
            placed = []
            for row in spec["rows"]:
                cs, curve = pearl_row(row["points"], row["d"], mm)
                if "stagger" in row:                       # bricks: into the gaps of the row named
                    other = placed[row["stagger"]]
                    mids = (other[1:] + other[:-1]) / 2
                    at = [int(np.argmin(np.hypot(*(curve - m).T))) for m in mids]
                    cs = curve[[i for i in at if 0 < i < len(curve) - 1]]   # gaps beyond this row's ends: no pearl
                if row.get("centre", True):               # a double row shares its band: it keeps the picture's rows
                    moved = np.array([centre_between(c, curve, room, mm) for c in cs])
                    for i in range(len(cs)):               # a move that brings a neighbour under the gap is undone
                        nb = [j for j in (i - 1, i + 1) if 0 <= j < len(cs)]
                        if all(np.hypot(*(moved[i] - (moved[j] if j < i else cs[j]))) * mm - row["d"] >= DOT_GAP_MM
                               for j in nb):
                            cs[i] = moved[i]
                placed.append(cs)
                for c in cs:
                    P["paths"].append({"centre": c, "d": row["d"], "row": np.array(row["points"], float), "curve": curve,
                                       "segs": circle_segs(c, row["d"] / 2 / mm)})
            for x, y, d in spec.get("single", []):
                P["paths"].append({"centre": np.array([x, y], float), "d": d, "segs": circle_segs((x, y), d / 2 / mm)})
            continue
        if spec["type"] == "drops":
            masks = []
            rim = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * round(0.34 / mm) + 1,) * 2)
            for x, y in spec["seeds"]:                     # a drop = its own gold ring, filled, plus its dark edge
                win = np.zeros_like(net["band"])
                cv2.circle(win, (x, y), round(spec["reach_mm"] / mm), 1, -1)
                n, lab, st, _ = cv2.connectedComponentsWithStats(((net["gold"] > 0) & ~drawn & (win > 0)).astype(np.uint8), 8)
                ring = (lab == 1 + int(np.argmax(st[1:, 4]))).astype(np.uint8)
                cs_, _ = cv2.findContours(ring, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
                cv2.drawContours(ring, cs_, -1, 1, -1)
                masks.append(cv2.dilate(ring, rim) > 0)
            cont, poses = teardrop_template(masks)
            q, _ = resample(np.vstack([cont, cont[:1]]), 1.0)
            tsegs = fit_path(q, True, find_corners(q, 4, CORNER_DEG), TOL / mm)      # the drop, drawn once
            P["template_mm"] = [round(float(np.ptp(cont[:, 0]) * mm), 2), round(float(np.ptp(cont[:, 1]) * mm), 2)]
            for (c, ang), m in zip(poses, masks):
                segs = [place(sg, c, ang) for sg in tsegs]                          # and copied, turned to each drop
                P["paths"].append({"centre": c, "angle": ang, "segs": segs, "picture": m})
            continue
        if spec["type"] == "shape":
            reg = regions[name]
            if spec.get("pieces"):
                P["own_edge"] = np.zeros(reg.shape, np.uint8)
                cv2.fillPoly(P["own_edge"], [np.array(spec["clip"], np.int32)], 1)
                P["own_edge"] = P["own_edge"] > 0
            soft = gaussian_filter(reg.astype(np.float32), 1.0)
            for c in find_contours(soft, 0.5):
                if np.linalg.norm(np.diff(c, axis=0), axis=1).sum() * mm < 1.0:
                    continue                               # a speck, not a line or hole of the part
                q, closed = resample(c[:, ::-1], 1.0)
                q = np.c_[gaussian_filter1d(q[:, 0], 1.5, mode="wrap"), gaussian_filter1d(q[:, 1], 1.5, mode="wrap")]
                corners = find_corners(q, max(3, round(0.5 / mm)), CORNER_DEG)
                P["paths"].append({"pts": q, "closed": True, "corners": corners, "segs": fit_path(q, True, corners, TOL / mm),
                                   "w": np.zeros(len(q)), "joins": [], "skeleton": q, "region": reg})
            continue
        w_part = spec.get("width") or max(W, round(float(np.median(np.concatenate([width_profile(p, net, edge) for p in raw[name]]))), 1))
        for p in raw[name]:
            own = np.zeros_like(centres)                   # a line does not join itself
            cv2.polylines(own, [p.round().astype(np.int32)], False, 1, 9)
            ty, tx = np.nonzero((centres > 0) & ~(own > 0))
            txy = np.c_[tx, ty].astype(float)
            from scipy.spatial import cKDTree
            tree = cKDTree(txy) if len(txy) else None
            q, _ = resample(p, 1.0)
            q = np.c_[gaussian_filter1d(q[:, 0], 3, mode="nearest"), gaussian_filter1d(q[:, 1], 3, mode="nearest")]
            corners = find_corners(q, max(3, round(0.5 / mm)), CORNER_DEG, closed=False) if len(q) > 12 else []
            segs = fit_path(q, False, corners, 0.06 / mm)
            ta, tb = -_unit(bez_d(segs[0], [0.0])[0]), _unit(bez_d(segs[-1], [1.0])[0])   # the curve's own end directions
            ea, ja = join_end(q[0], ta, txy, tree, mm, w_part)
            eb, jb = join_end(q[-1], tb, txy, tree, mm, w_part)
            line = lambda u, v: np.array([u, u + (v - u) / 3, u + 2 * (v - u) / 3, v])
            segs = [line(ea, q[0])] + segs + [line(q[-1], eb)]
            pts = np.vstack([ea, q, eb])
            corners = [0] + [c + 1 for c in corners] + [len(pts) - 1]
            corners += [1] * (ja == "joined") + [len(pts) - 2] * (jb == "joined")   # a join is a corner on purpose
            pic_w = gaussian_filter1d(width_profile(pts, net, edge), 3, mode="nearest")
            if spec["type"] == "strokes":                  # a stroke keeps the picture's own width along it
                w = np.maximum(W, gaussian_filter1d(width_profile(pts, net, edge), max(1, round(0.6 / mm)), mode="nearest"))
            else:
                w = np.full(len(pts), w_part)
            taper = np.zeros(len(pts), bool)
            for j, order in ((ja, np.arange(len(pts))), (jb, np.arange(len(pts))[::-1])):
                if j != "free end":
                    continue
                full = np.nonzero(pic_w[order] >= 0.8 * w_part)[0]       # where the picture's line is full width
                n = full[0] if len(full) else 0
                if 2 < n <= TAPER_MAX_MM / mm:                           # the picture tapers this end: so do we
                    # (longer than that, the picture's line is just thin all along: it is bolded, A-076)
                    w[order[:n]] = w[order[n]] * np.linspace(0.3, 1.0, n)
                    taper[order[:n]] = True
            P["paths"].append({"pts": pts, "closed": False, "corners": sorted(set(corners)), "segs": segs,
                               "w": w, "taper": taper, "joins": [ja, jb], "skeleton": p})
    return dict(net=net, mm=mm, parts=out)


def part_masks(P, shape, mm):
    """Rasters of a part: one per line; a shape's outlines filled together, so its holes stay open."""
    if P["type"] in ("eyes", "ring", "head_eye"):
        out = []
        for Q in P["paths"]:
            if Q["kind"] == "line":
                out.append(stroke_mask(Q, shape, mm))
            else:
                m = np.zeros(shape, np.uint8)
                d = sample_segs(Q["segs"]).round().astype(np.int32)
                if Q["kind"] == "fill":
                    cv2.fillPoly(m, [d], 1)
                else:
                    cv2.polylines(m, [d], False, 1, max(1, round(0.4 / mm)))
                out.append(m > 0)
        return out
    if P["type"] in ("pearls", "drops"):
        m = np.zeros(shape, np.uint8)
        cv2.fillPoly(m, [sample_segs(Q["segs"]).round().astype(np.int32) for Q in P["paths"]], 1)
        return [m > 0]
    if P["type"] != "shape":
        return [stroke_mask(Q, shape, mm) for Q in P["paths"]]
    m = np.zeros(shape, np.uint8)
    cv2.fillPoly(m, [sample_segs(Q["segs"]).round().astype(np.int32) for Q in P["paths"]], 1)
    return [m > 0]


def stroke_mask(P, shape, mm):
    """Raster of a part path drawn at its width (round ends); a shape is filled."""
    mask = np.zeros(shape, np.uint8)
    if "region" in P:
        cv2.fillPoly(mask, [sample_segs(P["segs"]).round().astype(np.int32)], 1)
        return mask > 0
    dense = sample_segs(P["segs"], 1)
    s_d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
    s_p = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P["pts"], axis=0), axis=1))]
    w = np.interp(s_d / s_d[-1] * s_p[-1], s_p, P["w"])               # width along the curve, by arc length
    for (x, y), wi in zip(dense, w):
        cv2.circle(mask, (int(round(x)), int(round(y))), max(1, int(round(wi / 2 / mm))), 1, -1, cv2.LINE_AA)
    return mask > 0


def outline_centre(r, band):
    """Centre line of the layer (a) outline satin (pixels about W/2 inside the silhouette)."""
    d = cv2.distanceTransform(r["ink"], cv2.DIST_L2, 5) * r["mm"]
    hole_side = cv2.distanceTransform((r["ink"] == 0).astype(np.uint8), cv2.DIST_L2, 5)
    return (band & (np.abs(d - r["W"] / 2) < 1.5 * r["mm"])).astype(np.uint8)


def parts_checks(res):
    from scipy.spatial import cKDTree
    mm, out = res["mm"], {}
    ys, xs = np.nonzero(res["net"]["sk_full"])
    all_centres = cKDTree(np.c_[xs, ys])                  # every gold centre line in the picture
    lines = np.zeros(res["net"]["band"].shape, bool)
    for P in res["parts"].values():
        if P["type"] not in ("pearls", "drops"):
            for m in part_masks(P, lines.shape, mm):
                lines |= m
    if "ring" in res:
        lines |= res["ring"]
    clear = cv2.distanceTransform((~lines).astype(np.uint8), cv2.DIST_L2, 5) * mm   # mm to the nearest drawn line
    for name, P in res["parts"].items():
        if P["type"] in ("pearls", "drops"):
            out[name] = detail_checks(P, clear, mm)
            continue
        if P["type"] in ("eyes", "ring", "head_eye"):
            out[name] = small_checks(P, all_centres, mm)
            continue
        rows = []
        for Q in P["paths"]:
            dense = sample_segs(Q["segs"])
            sk = Q["skeleton"]
            dd, ii = cKDTree(sk).query(dense)
            core = (ii > 2) & (ii < len(sk) - 3) if not Q["closed"] else np.ones(len(dense), bool)  # not the extensions
            d1 = cKDTree(dense).query(sk)[0] * mm            # the line drawn covers its picture line
            if P["type"] == "shape":
                d2 = dd[core] * mm if core.any() else np.zeros(1)
            else:                                             # every point drawn lies on a picture line centre
                d2 = all_centres.query(dense[core])[0] * mm if core.any() else np.zeros(1)
            dev = np.r_[d1, d2]
            n_in = max(1, round(1.0 / mm))
            inner_w = Q["w"][n_in:-n_in] if len(Q["w"]) > 2 * n_in else Q["w"]
            if "taper" in Q:                                   # a tapered end is a satin point, not a thin line
                inner_w = Q["w"][~Q["taper"]] if (~Q["taper"]).any() else Q["w"]
            rows.append({"closed": Q["closed"], "length_mm": round(float(np.linalg.norm(np.diff(dense, axis=0), axis=1).sum() * mm), 1),
                         "segments": len(Q["segs"]), "corners": len(Q["corners"]),
                         "dev_max_mm": round(float(dev.max()), 3), "dev_p95_mm": round(float(np.percentile(dev, 95)), 3),
                         "kinks": len(kink_points(Q)), "ends": Q["joins"],
                         "tapered_mm": round(float(Q.get("taper", np.zeros(1, bool)).sum() * mm), 1),
                         "width_mm": [round(float(inner_w.min()), 2), round(float(np.median(Q["w"])), 2), round(float(inner_w.max()), 2)]})
        out[name] = {"type": P["type"], "paths": rows}
    return {"parts": out, "pass": all(part_ok(p) for p in out.values())}


def part_ok(p):
    if "paths" not in p:
        return bool(p["pass"])
    return all(r["dev_max_mm"] <= MAX_DEV and r["kinks"] == 0 and (p["type"] == "shape" or r["width_mm"][0] >= 1.5)
               for r in p["paths"])


EYE_COPY_TOL_MM = 0.4     # a copied eye may differ this much in size from its picture eye (evenness over copying)


def small_checks(P, all_centres, mm):
    """Feather eyes: size of each copy against its picture eye, blue in view. Rings: centre line on the picture's
    gold. Head eye: shape against the picture's eye, iris size."""
    from scipy.spatial import cKDTree
    rep = {"type": P["type"]}
    if P["type"] == "eyes":
        items = [Q["item"] for Q in P["paths"] if Q["kind"] == "line"]
        rep.update(count=len(items), sizes_mm=sorted({tuple(i["size_mm"]) for i in items}),
                   size_dev_max_mm=max(i["dev_mm"] for i in items), blue_seen_min_mm=min(i["blue_seen_mm"] for i in items),
                   blue_moved_max_mm=max(i["blue_moved_mm"] for i in items))
        rep["pass"] = bool(rep["size_dev_max_mm"] <= EYE_COPY_TOL_MM and rep["blue_seen_min_mm"] >= BLUE_MIN_MM)
        return rep
    devs, dots = [], []
    for Q in P["paths"]:
        dense = sample_segs(Q["segs"])
        if Q["kind"] == "line":
            devs.append(float(all_centres.query(dense)[0].max() * mm))
        elif Q["picture"] is not None:
            devs.append(float(np.r_[cKDTree(Q["picture"]).query(dense)[0], cKDTree(dense).query(Q["picture"])[0]].max() * mm))
        elif Q["kind"] == "fill":
            dots.append(round(float(np.ptp(dense[:, 0]) * mm), 2))
    rep.update(dev_max_mm=round(max(devs), 3) if devs else 0.0, dots_mm=dots)
    if "iris_mm" in P["paths"][0]["item"]:
        rep["iris_mm"] = P["paths"][0]["item"]["iris_mm"]
    rep["pass"] = bool(rep["dev_max_mm"] <= MAX_DEV and all(d >= DOT_MIN_MM - 0.01 for d in dots))
    return rep


def detail_checks(P, clear, mm):
    """Pearls: size, gap to the next pearl, the row curve against the picture's pearl centres, how far a pearl runs
    under a drawn line. Drops: one size for all, shape against each picture drop, how far under a line."""
    from scipy.spatial import cKDTree
    Q = P["paths"]
    c = np.array([q["centre"] for q in Q])
    if P["type"] == "pearls":
        d = np.array([q["d"] for q in Q])
        others = lambda i: np.arange(len(c)) != i
        gaps = [float((np.hypot(*(c[others(i)] - c[i]).T) * mm - (d[others(i)] + d[i]) / 2).min()) for i in range(len(c))]
        row_dev = [float(cKDTree(q["curve"]).query(q["row"])[0].max() * mm) for q in Q if "row" in q]
        under = [float(d[i] / 2 - clear[int(round(c[i][1])), int(round(c[i][0]))]) for i in range(len(c))]
        rep = {"type": "pearls", "count": len(Q), "d_mm": sorted(set(float(x) for x in d)),
               "gap_min_mm": round(min(gaps), 2), "row_curve_dev_max_mm": round(max(row_dev), 3) if row_dev else 0.0,
               "under_lines_max_mm": round(max(under), 2)}
        rep["pass"] = bool(min(d) >= DOT_MIN_MM and min(gaps) >= DOT_GAP_MM - 0.01 and rep["row_curve_dev_max_mm"] <= MAX_DEV
                           and rep["under_lines_max_mm"] <= 0.3)
        return rep
    devs, under = [], []
    for q in Q:
        dense = sample_segs(q["segs"])
        pic = max(find_contours(q["picture"].astype(np.float32), 0.5), key=len)[:, ::-1]
        devs.append(float(np.r_[cKDTree(pic).query(dense)[0], cKDTree(dense).query(pic)[0]].max() * mm))
        m = np.zeros(clear.shape, np.uint8)
        cv2.fillPoly(m, [dense.round().astype(np.int32)], 1)
        under.append(float(((m > 0) & (clear == 0)).sum() * mm * mm))
    rep = {"type": "drops", "count": len(Q), "size_mm": P["template_mm"], "shape_dev_max_mm": round(max(devs), 3),
           "shape_dev_each_mm": [round(v, 2) for v in devs], "under_lines_mm2": round(max(under), 2)}
    rep["pass"] = bool(min(P["template_mm"]) >= DOT_MIN_MM and max(under) < 0.5)
    return rep


def parts_overlay(img, r_a, band_a, res):
    mm = res["mm"]
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    pic = cv2.addWeighted(bgr, 0.55, np.full_like(bgr, 255), 0.45, 0)
    over, clean = pic.copy(), np.full_like(bgr, 255)
    clean[r_a["ink"] > 0] = (235, 235, 235)
    ring = r_a.get("band_all", band_a)
    over[ring] = (200, 200, 200)
    clean[ring] = (55, 175, 212)
    thread = {"gold": (55, 175, 212), "ivory": (205, 232, 244), "blue": (168, 95, 31), "maroon": (91, 24, 194),
              "dark": (40, 40, 40)}
    for name, P in res["parts"].items():
        masks = part_masks(P, band_a.shape, mm)
        for k, m in enumerate(masks):
            over[m] = (200, 200, 200) if name in res.get("context", ()) else (255, 200, 0)
            if P["type"] in ("eyes", "ring", "head_eye"):
                clean[m] = thread[P["paths"][k]["colour"]]
            else:
                clean[m] = {"shape": (40, 150, 190), "pearls": (205, 232, 244)}.get(P["type"], (55, 175, 212))
    pic = cv2.addWeighted(over, 0.6, pic, 0.4, 0)
    for name, P in res["parts"].items():
        if P["type"] in ("pearls", "drops", "eyes", "ring", "head_eye"):   # small pieces: an edge so they read
            for Q in P["paths"]:
                if Q.get("kind") != "run":                     # a running line is its own edge
                    cv2.polylines(clean, [sample_segs(Q["segs"]).round().astype(np.int32)], True, (120, 120, 120), 1, cv2.LINE_AA)
        if name in res.get("context", ()):
            continue
        if P["type"] in ("pearls", "drops", "eyes", "ring", "head_eye"):
            for Q in P["paths"]:
                cv2.polylines(pic, [sample_segs(Q["segs"]).round().astype(np.int32)], Q.get("kind") != "run", (0, 0, 0), 1, cv2.LINE_AA)
                if "curve" in Q:
                    cv2.polylines(pic, [Q["curve"].round().astype(np.int32)], False, (0, 0, 230), 1, cv2.LINE_AA)
            continue
        for Q in P["paths"]:
            d = sample_segs(Q["segs"]).round().astype(np.int32)
            cv2.polylines(pic, [d], Q["closed"], (0, 0, 0), 1, cv2.LINE_AA)
            for c in Q["corners"]:
                cv2.circle(pic, tuple(Q["pts"][c].round().astype(int)), 4, (0, 0, 230), -1, cv2.LINE_AA)
            if not Q["closed"]:
                for e, j in zip((0, -1), Q["joins"]):
                    cv2.circle(pic, tuple(Q["pts"][e].round().astype(int)), 6, (0, 160, 0) if j == "joined" else (255, 0, 255), 2, cv2.LINE_AA)
            for x, y in kink_points(Q):
                cv2.circle(pic, (int(x), int(y)), 14, (255, 0, 255), 3, cv2.LINE_AA)
    return pic, clean


def parts_svg(res, r_a, path, layer):
    mm, (h, w) = res["mm"], r_a["ink"].shape
    body = []
    for name, P in res["parts"].items():
        if name in res.get("context", ()):
            continue
        body.append('<g id="%s" data-type="%s">' % (name, P["type"]))
        for i, Q in enumerate(P["paths"]):
            if P["type"] in ("eyes", "ring", "head_eye"):
                hexc = {"gold": "#d4af37", "ivory": "#f3ead2", "blue": "#1f5fa8", "maroon": "#c2185b", "dark": "#3c2a11"}[Q["colour"]]
                d = svg_path(Q["segs"], mm)
                if Q["kind"] == "fill":
                    body.append('<path id="%s_%d" d="%s" style="fill:%s;stroke:none"/>' % (name, i, d, hexc))
                elif Q["kind"] == "line":
                    body.append('<path id="%s_%d" d="%s" style="fill:none;stroke:%s;stroke-width:%.2f"/>' % (name, i, d, hexc, float(Q["w"][0])))
                else:                                      # a running line: one thread
                    body.append('<path id="%s_%d" d="%s" data-stitch="running" style="fill:none;stroke:%s;stroke-width:0.4"/>'
                                % (name, i, d[:-2], hexc))
                continue
            if P["type"] == "pearls":
                body.append('<circle id="%s_%d" cx="%.3f" cy="%.3f" r="%.3f" style="fill:#f3ead2;stroke:none"/>'
                            % (name, i, Q["centre"][0] * mm, Q["centre"][1] * mm, Q["d"] / 2))
                continue
            if P["type"] == "drops":
                body.append('<path id="%s_%d" d="%s" style="fill:#d4af37;stroke:none"/>' % (name, i, svg_path(Q["segs"], mm)))
                continue
            if P["type"] == "shape":                       # a solid part: all its edges in one path, holes open
                if i == 0:
                    body.append('<path id="%s" d="%s" style="fill:#b8860b;fill-rule:evenodd;stroke:none"/>'
                                % (name, " ".join(svg_path(R["segs"], mm) for R in P["paths"])))
            else:
                d = svg_path(Q["segs"], mm)
                d = d if Q["closed"] else d[:-2]
                body.append('<path id="%s_%d" d="%s" data-width-mm="%s" style="fill:none;stroke:#d4af37;stroke-width:%.2f;'
                            'stroke-linecap:round"/>' % (name, i, d, " ".join("%.2f" % v for v in Q["w"][::10]),
                                                         float(np.median(Q["w"]))))
        body.append("</g>")
    Path(path).write_text('<svg xmlns="http://www.w3.org/2000/svg" width="%.2fmm" height="%.2fmm" viewBox="0 0 %.3f %.3f">\n'
                          '<g id="%s">\n%s\n</g>\n</svg>\n' % (w * mm, h * mm, w * mm, h * mm, layer, "\n".join(body)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("layer", choices=["outline", "parts"])
    ap.add_argument("image")
    ap.add_argument("--height", type=float, required=True, help="final design height in mm")
    ap.add_argument("-o", "--out", required=True, help="output path prefix")
    ap.add_argument("--parts", action="append", default=[],
                    help="parts JSON (layer parts); repeat it: earlier files are approved layers, drawn as context")
    ap.add_argument("--zoom", action="append", default=[], metavar="NAME:X0,Y0,X1,Y1", help="pixel box to enlarge 3x")
    ap.add_argument("--colour", action="store_true", help="step 3: also write the clean colour picture of all parts")
    ap.add_argument("--edge", action="append", default=[], metavar="PART", help="colour picture: give this part a dark edge")
    a = ap.parse_args(argv)
    img = cv2.cvtColor(cv2.imread(a.image), cv2.COLOR_BGR2RGB)
    r = outline_layer(img, a.height)
    band, solid = rails(r)
    chk = checks(r)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    if a.layer == "outline":
        write_svg(r, a.out + ".svg")
        pic, clean = overlay(img, r, band, solid, chk)
    else:
        parts, context = {}, set()
        for i, f in enumerate(a.parts):
            got = {k: v for k, v in json.loads(Path(f).read_text()).items() if not k.startswith("_")}
            if i < len(a.parts) - 1:
                context |= set(got)
            parts.update(got)
        res = parts_layer(img, a.height, parts, band, outline_centre(r, r["band_all"]), r["W"])
        res["ring"] = r["band_all"]
        chk = parts_checks(res)
        failed = [k for k, v in chk["parts"].items() if k in context and not part_ok(v)]
        chk["parts"] = {k: v for k, v in chk["parts"].items() if k not in context}   # report this layer only
        chk["layer_pass"] = all(part_ok(v) for v in chk["parts"].values())
        chk["earlier_layers_failing"] = failed                                       # approved with known misses
        res["context"] = context
        parts_svg(res, r, a.out + ".svg", Path(a.parts[-1]).stem)
        pic, clean = parts_overlay(img, r, band, res)
        if a.colour:
            col, rep, small = colour_picture(img, r, res, edged=set(a.edge))
            cv2.imwrite(a.out + "_colour.png", col)
            half = cv2.resize(col, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_AREA)
            cv2.imwrite(a.out + "_compare.jpg", np.hstack([cv2.cvtColor(img, cv2.COLOR_RGB2BGR),
                        np.full((img.shape[0], 8, 3), 255, np.uint8), half]), [cv2.IMWRITE_JPEG_QUALITY, 92])
            flag = cv2.addWeighted(half, 0.45, np.full_like(half, 255), 0.55, 0)
            flag[small] = (0, 0, 255)
            cv2.imwrite(a.out + "_small_fills.png", flag)
            chk["colour"] = rep
    cv2.imwrite(a.out + "_overlay.png", np.hstack([pic, np.full((pic.shape[0], 8, 3), 255, np.uint8), clean]))
    for z in a.zoom:
        name, box = z.split(":")
        x0, y0, x1, y1 = map(int, box.split(","))
        trio = np.hstack([cv2.cvtColor(img, cv2.COLOR_RGB2BGR)[y0:y1, x0:x1], np.full((y1 - y0, 6, 3), 255, np.uint8),
                          pic[y0:y1, x0:x1], np.full((y1 - y0, 6, 3), 255, np.uint8), clean[y0:y1, x0:x1]])
        cv2.imwrite("%s_zoom_%s.jpg" % (a.out, name), cv2.resize(trio, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
    Path(a.out + ".json").write_text(json.dumps(chk, indent=1))
    print(json.dumps({k: v for k, v in chk.items()}, indent=1))



# ---------- step 3: the clean colour picture of the whole redraw ----------

FILL_MIN_MM2, FILL_MIN_W_MM = 2.5, 1.0      # a fill smaller or narrower than this cannot be sewn as a fill (trace_art MIN_AREA)


def colour_picture(img, r, res, S=2, edged=()):
    """Every redrawn part in its thread colour, drawn as vectors (cairo, antialiased) at S x the picture's pixels:
    fills between the lines (colour = the picture's main colour there), the outline ring and lines in zari, solid
    parts in gold blend, then the details on top. Parts named in `edged` get a dark edge (0.35 mm each side, one
    line after another), so touching gold strokes (toes) stay apart as in the picture.
    -> (BGR image, report, BGR map of the fills that are too small)."""
    import cairocffi as cairo
    from trace_art import classify, THREAD, ZARI
    mm, shape = res["mm"], r["ink"].shape
    hexrgb = lambda h: tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    col = {k: hexrgb(v) for k, v in THREAD.items()}
    col.update(gold=hexrgb(ZARI), dark=hexrgb("#3c2a11"))
    surf = cairo.ImageSurface(cairo.FORMAT_RGB24, shape[1] * S, shape[0] * S)
    cr = cairo.Context(surf)
    cr.set_source_rgb(1, 1, 1)
    cr.paint()
    cr.scale(S, S)

    def bez(segs):
        cr.move_to(*segs[0][0])
        for c in segs:
            cr.curve_to(*c[1], *c[2], *c[3])

    def mask_fill(m, rgb):                       # a raster region as smooth contours (holes kept open)
        cs, hier = cv2.findContours(m.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for c in cs:
            q = c[:, 0].astype(float)
            if len(q) > 8:
                q = np.c_[gaussian_filter1d(q[:, 0], 1.0, mode="wrap"), gaussian_filter1d(q[:, 1], 1.0, mode="wrap")]
            cr.move_to(*q[0])
            for x, y in q[1:]:
                cr.line_to(x, y)
            cr.close_path()
        cr.set_source_rgb(*rgb)
        cr.fill()

    def line(Q, rgb):                           # a line at its width; tapers as discs along the curve
        w = np.asarray(Q["w"], float)
        cr.set_source_rgb(*rgb)
        if np.ptp(w) < 0.01:
            bez(Q["segs"])
            cr.set_line_width(float(w[0]) / mm)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.stroke()
            return
        dense = sample_segs(Q["segs"], 0.5)
        s_d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
        s_p = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q["pts"], axis=0), axis=1))]
        wd = np.interp(s_d / s_d[-1] * s_p[-1], s_p, w)
        cr.set_fill_rule(cairo.FILL_RULE_WINDING)
        for (x, y), wi in zip(dense, wd):
            cr.new_sub_path()
            cr.arc(x, y, wi / 2 / mm, 0, 2 * np.pi)
        cr.fill()

    # 1. fills
    fills, ring, report, small = fill_regions(img, r, res)
    for k, grown, _ in fills:
        mask_fill(grown, col[k])
    # 2. the outline ring, solid parts and lines
    mask_fill(ring, col["gold"])
    for P in res["parts"].values():
        if P["type"] == "shape":
            if any(P_ is P and n_ in edged for n_, P_ in res["parts"].items()):   # gaps between pieces sewn dark
                reg = np.zeros(shape, np.uint8)
                cv2.fillPoly(reg, [sample_segs(Q["segs"]).round().astype(np.int32) for Q in P["paths"]], 1)
                g = cv2.morphologyEx(reg, cv2.MORPH_CLOSE, disc(0.6 / mm))
                mask_fill(cv2.dilate(g, disc(0.3 / mm)) > 0, col["dark"])
            cr.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            for Q in P["paths"]:
                bez(Q["segs"])
                cr.close_path()
            cr.set_source_rgb(*col["goldfill"])
            cr.fill()
        elif P["type"] in ("line", "strokes", "inner"):
            for name_ in [n_ for n_, P_ in res["parts"].items() if P_ is P]:
                for Q in P["paths"]:
                    if name_ in edged:
                        line(dict(Q, w=np.asarray(Q["w"], float) + 0.7), col["dark"])
                    line(Q, col["gold"])
    # 3. details on top
    for P in res["parts"].values():
        if P["type"] in ("pearls", "drops"):
            for Q in P["paths"]:
                bez(Q["segs"])
                cr.close_path()
                cr.set_source_rgb(*col["ivory" if P["type"] == "pearls" else "gold"])
                cr.fill_preserve()
                cr.set_source_rgb(*col["dark"])
                cr.set_line_width(0.08 / mm)     # a hairline so a pearl reads on ivory; not sewn
                cr.stroke()
        elif P["type"] in ("eyes", "ring", "head_eye"):
            for Q in P["paths"]:
                c = col["maroon" if Q["colour"] == "maroon" else Q["colour"]]
                if Q["kind"] == "line":
                    line(Q, c)
                    continue
                bez(Q["segs"])
                if Q["kind"] == "fill":
                    cr.close_path()
                    cr.set_source_rgb(*c)
                    cr.fill()
                else:
                    cr.set_source_rgb(*c)
                    cr.set_line_width(0.4 / mm)
                    cr.stroke()
    surf.flush()
    out = np.ndarray((shape[0] * S, shape[1] * S, 4), np.uint8, surf.get_data())[:, :, :3].copy()
    return out, report, small


def fill_regions(img, r, res):
    """The fills of the colour picture (step 3): the areas the lines close, each in the picture's main colour there
    (details and chest pearls left out of the count; two colours meeting at a dark line only are split at its middle).
    -> (fills [(colour, mask grown 2 px under its lines, mask as is)], outline ring mask, report, too-small mask)."""
    from trace_art import classify
    mm, shape = res["mm"], r["ink"].shape

    ring = r["band_all"].copy()
    for P in res["parts"].values():                # a shape cut into pieces (feet) is its own edge
        if P["type"] == "shape" and P.get("own_edge") is not None:
            ring &= ~P["own_edge"]
    barrier, on_top = ring.copy(), np.zeros(shape, bool)
    for P in res["parts"].values():
        if P["type"] == "shape" and P.get("own_edge") is not None:   # the gaps between its pieces belong to it
            g = cv2.morphologyEx(part_masks(P, shape, mm)[0].astype(np.uint8), cv2.MORPH_CLOSE, disc(0.6 / mm))
            barrier |= g > 0
        for k, m in enumerate(part_masks(P, shape, mm)):
            if P["type"] in ("line", "strokes", "inner", "shape") or \
                    (P["type"] in ("eyes", "ring", "head_eye") and P["paths"][k]["kind"] == "line"):
                barrier |= m                     # eye and flower rings close their insides too
            elif P["type"] in ("pearls", "drops") or P["paths"][k]["kind"] == "fill":
                on_top |= m
    m = classify(img)
    kinds = ("ivory", "maroon", "blue", "green", "white", "dark")
    pearls = np.zeros(shape, bool)
    for P in res["parts"].values():
        if P["type"] == "pearls":
            pearls |= part_masks(P, shape, mm)[0]
    n, lab, st, _ = cv2.connectedComponentsWithStats((~barrier).astype(np.uint8), connectivity=4)
    # a fill's colour is the picture's colour round the details, not the details' own: leave out what the details
    # cover, and in a band that holds pearls its ivory (the picture's 47 pearls are more than the 33 drawn)
    skip = cv2.dilate(on_top.astype(np.uint8), disc(0.5 / mm)) > 0
    skip |= m["ivory"] & np.isin(lab, np.unique(lab[pearls]))
    pick = np.full(shape, -1, np.int8)
    for j, k in enumerate(kinds):
        pick[m[k] & ~skip] = j
    report, small, fills = {k: 0 for k in kinds[:4]}, np.zeros(shape, bool), []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if x == 0 or y == 0 or x + w == shape[1] or y + h == shape[0] or a * mm * mm < 0.3:
            continue                             # the background round the design, or an antialias speck
        reg = lab[y:y + h, x:x + w] == i
        pk = pick[y:y + h, x:x + w]
        cnt = np.bincount(pk[reg & (pk >= 0)], minlength=len(kinds))
        if cnt.sum() == 0:
            continue
        keep = [j for j in range(4) if cnt[j] >= 0.12 * cnt[:4].sum()] if cnt[:4].sum() > cnt[4:].sum() else []
        if not keep:
            continue                             # fabric shows: a hole in the design, or a dark gap (toes)
        if len(keep) == 1:
            parts_ = [(keep[0], reg)]
        else:                                    # two colours meet here at a dark line only: split at its middle
            seeds = np.where(np.isin(pk, keep) & reg, pk, -1)
            _, near = cv2.distanceTransformWithLabels((seeds < 0).astype(np.uint8), cv2.DIST_L2, 5,
                                                      labelType=cv2.DIST_LABEL_PIXEL)
            val = np.zeros(near.max() + 1, np.int8)
            val[near[seeds >= 0]] = seeds[seeds >= 0]
            near = cv2.medianBlur(val[near].astype(np.uint8), 5)
            parts_ = [(j, reg & (near == j)) for j in keep]
        for j, sub in parts_:
            k = kinds[j]
            sa = sub.sum()
            if sa * mm * mm < 0.3:
                continue
            wide = 2 * cv2.distanceTransform(np.pad(sub, 1).astype(np.uint8), cv2.DIST_L2, 5).max() * mm
            if sa * mm * mm < FILL_MIN_MM2 or wide < FILL_MIN_W_MM:
                small[y:y + h, x:x + w] |= sub
            report[k] += 1
            grown = np.zeros(shape, bool)
            grown[y:y + h, x:x + w] = sub
            if len(parts_) > 1:                  # grow only under the lines, not over the other colour
                grown = (cv2.dilate(grown.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0) & (grown | barrier)
            else:
                grown = cv2.dilate(grown.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            fills.append((k, grown, _box(sub, (x, y), shape)))
    report = {"fills": report, "too_small": int(cv2.connectedComponents(small.astype(np.uint8), connectivity=4)[0] - 1)}
    return fills, ring, report, small


def _box(sub, at, shape):
    full = np.zeros(shape, bool)
    full[at[1]:at[1] + sub.shape[0], at[0]:at[0] + sub.shape[1]] = sub
    return full


# ---------- layer (d): repeated details, drawn once and copied ----------

DOT_MIN_MM, DOT_GAP_MM = 2.5, 1.0                         # step 1 limits (A-076)


def circle_segs(c, r):
    """A true circle as 4 cubic Beziers (kappa 0.5523)."""
    k = 0.5523 * r
    x, y = c
    P = [(x + r, y), (x, y + r), (x - r, y), (x, y - r), (x + r, y)]
    T = [(0, k), (-k, 0), (0, -k), (k, 0)]
    return [np.array([P[i], np.add(P[i], T[i]), np.subtract(P[i + 1], T[(i + 1) % 4]), P[i + 1]], float) for i in range(4)]


def pearl_row(points, d_mm, mm):
    """Pearls of one row: the row's curve through the picture's pearl centres; the end pearls stay put and the rest are
    spaced evenly along the curve, size d_mm, at least DOT_GAP_MM apart. -> centres (N, 2) px, curve (M, 2) px."""
    from scipy.interpolate import splprep, splev
    p = np.array(points, float)
    tck, _ = splprep(p.T, s=len(p) * 2.0, k=min(3, len(p) - 1))
    curve = np.array(splev(np.linspace(0, 1, 400), tck)).T
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(curve, axis=0), axis=1))]
    n = int(s[-1] * mm // (d_mm + DOT_GAP_MM + 0.1)) + 1     # as many as fit with the gap (0.1 mm spare for centring)
    at = np.linspace(0, s[-1], n)
    return np.c_[np.interp(at, s, curve[:, 0]), np.interp(at, s, curve[:, 1])], curve


def centre_between(c, curve, room, mm, reach_mm=0.5):
    """Move a pearl across its row (up to reach_mm) to where it is furthest from the drawn lines."""
    i = int(np.argmin(np.hypot(*(curve - c).T)))
    t = _unit(curve[min(i + 1, len(curve) - 1)] - curve[max(i - 1, 0)])
    nrm = np.array([-t[1], t[0]])
    cand = [c + nrm * s for s in np.linspace(-reach_mm / mm, reach_mm / mm, 13)]
    return max(cand, key=lambda q: room[int(round(q[1])), int(round(q[0]))])


def teardrop_template(masks):
    """One teardrop from several picture drops: each is centred, turned tip-up and averaged. -> (contour px (N, 2)
    around the origin, tip-up), and for each drop its (centre, angle of its tip)."""
    size = 160
    acc, poses = np.zeros((size, size), np.float32), []
    for m in masks:
        ys, xs = np.nonzero(m)
        c = np.array([xs.mean(), ys.mean()])
        far = np.argmax(np.hypot(xs - c[0], ys - c[1]))      # the tip is the point furthest from the centre
        ang = np.degrees(np.arctan2(ys[far] - c[1], xs[far] - c[0]))
        poses.append((c, ang))
        M = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), ang + 90, 1.0)   # tip to straight up
        M[:, 2] += size / 2 - c
        acc += cv2.warpAffine(m.astype(np.float32), M, (size, size))
    avg = gaussian_filter(acc / len(masks), 1.0)
    cont = max(find_contours(avg, 0.5), key=len)[:, ::-1] - size / 2
    return cont, poses


def place(cont, c, ang):
    a = np.radians(ang + 90)                                 # back from tip-up to the drop's own angle
    R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    return cont @ R.T + c



def ellipse_pts(c, a, b, ang_deg, n=240):
    """Points on an ellipse: centre c, semi-axes a (along ang) and b."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    A = np.radians(ang_deg)
    u = np.array([np.cos(A), np.sin(A)])
    v = np.array([-u[1], u[0]])
    return c + np.outer(a * np.cos(t), u) + np.outer(b * np.sin(t), v)


def closed_fit(q, mm):
    q, _ = resample(np.vstack([q, q[:1]]), 1.0)
    return fit_path(q, True, find_corners(q, 4, CORNER_DEG), TOL / mm)


def disc(r_px):
    r = max(1, int(round(r_px)))
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def feather_eyes(net, drawn, spec, mm, W):
    """Feather eyes: each picture eye is measured (outer ring by an ellipse fit to its undrawn gold, blue centre by its
    blue disc); one eye is made from the medians (in the eye's own frame) and copied onto every eye, one size per
    group. Parts: outer ring = gold line W; blue disc (at least BLUE_MIN_MM) with a zari running ring round it (the
    picture's thin double ring, A-076 fix 4); a blue that would touch the outer ring is moved toward the middle."""
    gold = cv2.morphologyEx(net["m"]["gold"].astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    resid = gold & ~cv2.dilate(drawn.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    lasso = np.zeros(gold.shape, np.uint8)
    cv2.fillPoly(lasso, [np.array(spec["region"], np.int32)], 1)
    n, lab, st, cen = cv2.connectedComponentsWithStats((net["m"]["blue"] & (lasso > 0)).astype(np.uint8), 8)
    meas = []
    for i in range(1, n):
        if not 4 < st[i, 4] * mm * mm < 20:
            continue
        x, y = cen[i]
        R = int(7 / mm)
        x0, y0 = int(x) - R, int(y) - R
        win = np.s_[y0:y0 + 2 * R, x0:x0 + 2 * R]
        # the eye's inside: its blue disc and the ivory touching it (across the thin inner ring)
        blue = (lab[win] == i).astype(np.uint8)
        near = cv2.dilate(blue, disc(1.2 / mm)) > 0
        k, ilab = cv2.connectedComponents(net["m"]["ivory"][win].astype(np.uint8), connectivity=8)
        inside = blue > 0
        for j in set(np.unique(ilab[near])) - {0}:
            inside |= ilab == j
        inside = cv2.morphologyEx(inside.astype(np.uint8), cv2.MORPH_CLOSE, disc(0.6 / mm))
        # outer ring = the undrawn gold hugging the inside, so feather spines meeting the ring are left out
        ring = resid[win] & (cv2.dilate(inside, disc(1.3 / mm)) > 0)
        rs = cv2.morphologyEx((ring | (inside > 0)).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        cs, _ = cv2.findContours(rs, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        (ex, ey), (w, h), ang = cv2.fitEllipse(max(cs, key=cv2.contourArea))
        if w > h:                                          # a = the long axis, along `ang`
            w, h, ang = h, w, ang - 90
        A = np.radians(ang + 90)
        u = np.array([np.cos(A), np.sin(A)])
        c = np.array([ex + x0, ey + y0])
        off = np.array([x, y]) - c
        if off @ u < 0:                                    # the long axis points toward the blue, so copies agree
            ang, u = ang + 180, -u
        meas.append(dict(c=c, ang=ang + 90, a=h / 2, b=w / 2, bu=off @ u / (h / 2), bv=off @ np.array([-u[1], u[0]]) / (h / 2),
                         br=np.sqrt(st[i, 4] / np.pi) / (h / 2)))
    split = spec.get("split_major_mm", 1e9)
    groups = [[e for e in meas if 2 * e["a"] * mm < split], [e for e in meas if 2 * e["a"] * mm >= split]]
    out = []
    for g in groups:
        if not g:
            continue
        a = float(np.median([e["a"] for e in g]))           # one size for the group
        t = {k: float(np.median([e[k] for e in g])) for k in ("bu", "bv", "br")}
        t["ratio"] = float(np.median([e["b"] / e["a"] for e in g]))
        a_group = a
        for e in g:
            a = e["a"] if spec.get("scale_each") else a_group   # scale_each: one shape, each eye at its picture size
            A = np.radians(e["ang"])
            u = np.array([np.cos(A), np.sin(A)])
            v = np.array([-u[1], u[0]])
            b = t["ratio"] * a
            ring = ellipse_pts(e["c"], a - W / 2 / mm, b - W / 2 / mm, e["ang"])       # outer ring centre line
            r_blue = max(t["br"] * a, BLUE_MIN_MM / 2 / mm)
            bc = e["c"] + u * t["bu"] * a + v * t["bv"] * a
            # the blue may tuck under the outer ring (sewn over it) as long as BLUE_MIN_MM of it stays in view
            inner = ellipse_pts(e["c"], a - W / mm, b - W / mm, e["ang"], 360)
            seen = lambda q: r_blue + min(r_blue, np.hypot(*(inner - q).T).min())
            moved = 0.0
            while seen(bc) * mm < BLUE_MIN_MM and moved < 1.5 / mm:
                bc = bc - u * np.sign(t["bu"]) * 1.0
                moved += 1.0
            out.append({"eye": e, "size_mm": [round(2 * b * mm, 2), round(2 * a * mm, 2)], "blue_moved_mm": round(moved * mm, 2),
                        "parts": [("line", closed_fit(ring, mm), "gold"),
                                  ("fill", circle_segs(bc, r_blue), "blue"),
                                  ("run", circle_segs(bc, r_blue + 0.25 / mm), "gold")],
                        "blue_d_mm": round(2 * r_blue * mm, 2), "blue_seen_mm": round(float(seen(bc) * mm), 2),
                        "dev_mm": round(float(max(abs(a - e["a"]), abs(b - e["b"])) * mm), 2)})
    return out


BLUE_MIN_MM = 2.7                                      # step 1 fix 4


def resid_gold(net, drawn):
    gold = cv2.morphologyEx(net["m"]["gold"].astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)) > 0
    return gold & ~cv2.dilate(drawn.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)


def ring_detail(net, drawn, spec, mm, W):
    """A closed gold ring round a point (flower centre, paisley eye): the undrawn gold piece that encloses `inside`,
    its centre line as one closed curve, width W; optionally the dot inside (its colour, at least d_min)."""
    from skimage.morphology import skeletonize
    x, y = spec["inside"]
    n, lab = cv2.connectedComponents(resid_gold(net, drawn).astype(np.uint8), connectivity=8)
    best = None
    for i in range(1, n):
        comp = (lab == i).astype(np.uint8)
        cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        c = max(cs, key=len)
        if cv2.pointPolygonTest(c, (float(x), float(y)), False) > 0 and (best is None or cv2.contourArea(c) < best[1]):
            best = (i, cv2.contourArea(c))
    ring = (lab == best[0]).astype(np.uint8)
    hole = np.zeros((ring.shape[0] + 2, ring.shape[1] + 2), np.uint8)   # the inside: flood from the point
    inside = (1 - ring).copy()
    cv2.floodFill(inside, hole, (int(x), int(y)), 2)
    hole = inside == 2
    cs, _ = cv2.findContours(ring | hole.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(ring)
    cv2.drawContours(filled, cs, -1, 1, -1)
    # centre line: halfway between the ring's inside edge and its outside edge
    f = cv2.distanceTransform((~hole).astype(np.uint8), cv2.DIST_L2, 5) - cv2.distanceTransform(filled, cv2.DIST_L2, 5)
    q = max(find_contours(gaussian_filter(f, 1.0), 0.0), key=len)[:, ::-1]
    q, _ = resample(q, 1.0)
    q = np.c_[gaussian_filter1d(q[:, 0], 2, mode="wrap"), gaussian_filter1d(q[:, 1], 2, mode="wrap")]
    parts = [("line", closed_fit(q, mm), "gold", q)]
    if "dot" in spec:
        m = net["m"][spec["dot"]["colour"]].astype(np.uint8)
        n2, lab2, st, cen = cv2.connectedComponentsWithStats(m, 8)
        j = lab2[y, x]
        d = max(2 * np.sqrt(st[j, 4] / np.pi) * mm, spec["dot"]["d_min"])
        parts.append(("fill", circle_segs(cen[j], d / 2 / mm), spec["dot"]["colour"], None))
    return parts


def head_eye(net, spec, mm):
    """The head eye simplified (A-076 fix 6): the eye shape = the filled outline of the picture's eye; the iris a true
    circle at least iris_min_mm; the lid = the eye's upper edge as one running line; highlight and liner left out."""
    dk = net["m"]["dark"]
    ys, xs = np.nonzero(dk)
    k = int(np.argmin(np.hypot(xs - spec["outline_at"][0], ys - spec["outline_at"][1])))   # nearest dark pixel
    x, y = xs[k], ys[k]
    n, lab = cv2.connectedComponents(dk.astype(np.uint8), connectivity=8)
    comp = (lab == lab[y, x]).astype(np.uint8)
    cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    filled = np.zeros_like(comp)
    cv2.drawContours(filled, cs, -1, 1, -1)
    c = max(find_contours(gaussian_filter(filled.astype(np.float32), 1.0), 0.5), key=len)[:, ::-1]
    q, _ = resample(c, 1.0)
    q = np.c_[gaussian_filter1d(q[:, 0], 1.5, mode="wrap"), gaussian_filter1d(q[:, 1], 1.5, mode="wrap")]
    corners = find_corners(q, 4, CORNER_DEG)
    eye = fit_path(q, True, corners, TOL / mm)
    left, right = int(np.argmin(q[:, 0])), int(np.argmax(q[:, 0]))
    a, b = sorted((left, right))
    arcs = [q[a:b + 1], np.vstack([q[b:], q[:a + 1]])]
    lid = min(arcs, key=lambda t: t[:, 1].mean())                  # the upper edge, corner to corner
    ix, iy = spec["iris_at"]
    n2, lab2, st, cen = cv2.connectedComponentsWithStats(net["m"]["maroon"].astype(np.uint8), 8)
    j = lab2[iy, ix]
    d = max(2 * np.sqrt(st[j, 4] / np.pi) * mm, spec["iris_min_mm"])
    return [("fill", eye, "ivory", q), ("fill", circle_segs(cen[j], d / 2 / mm), "maroon", None),
            ("run", fit_path(lid, False, [], TOL / mm), "dark", lid)], d


if __name__ == "__main__":
    main()
