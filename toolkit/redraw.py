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


def shape_region(net, exclude, seed, clip=None):
    """A solid gold part (beak): the gold + dark region containing seed, minus pixels already drawn, inside the
    clip polygon (a rough loop drawn round the part, so it cannot run into the lines it touches)."""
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
    regions = {n: shape_region(net, drawn, P["seed"], P.get("clip")) for n, P in parts.items() if P["type"] == "shape"}
    for r_ in regions.values():
        drawn |= cv2.dilate(r_.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
    for n, P in parts.items():
        if P["type"] in ("strokes", "inner"):              # inner: found the same way, one width for the part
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
    out = {}
    for name, spec in parts.items():
        P = out[name] = {"type": spec["type"], "paths": []}
        if spec["type"] == "shape":
            reg = regions[name]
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
        w_part = max(W, round(float(np.median(np.concatenate([width_profile(p, net, edge) for p in raw[name]]))), 1))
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
    for name, P in res["parts"].items():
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
    ok = all(r["dev_max_mm"] <= MAX_DEV and r["kinks"] == 0 for p in out.values() for r in p["paths"])
    ok &= all(r["width_mm"][0] >= 1.5 for p in out.values() if p["type"] != "shape" for r in p["paths"])
    return {"parts": out, "pass": bool(ok)}


def parts_overlay(img, r_a, band_a, res):
    mm = res["mm"]
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    pic = cv2.addWeighted(bgr, 0.55, np.full_like(bgr, 255), 0.45, 0)
    over, clean = pic.copy(), np.full_like(bgr, 255)
    clean[r_a["ink"] > 0] = (235, 235, 235)
    ring = r_a.get("band_all", band_a)
    over[ring] = (200, 200, 200)
    clean[ring] = (55, 175, 212)
    for name, P in res["parts"].items():
        for m in part_masks(P, band_a.shape, mm):
            over[m] = (200, 200, 200) if name in res.get("context", ()) else (255, 200, 0)
            clean[m] = (40, 150, 190) if P["type"] == "shape" else (55, 175, 212)
    pic = cv2.addWeighted(over, 0.6, pic, 0.4, 0)
    for name, P in res["parts"].items():
        if name in res.get("context", ()):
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
        chk = parts_checks(res)
        chk["parts"] = {k: v for k, v in chk["parts"].items() if k not in context}   # report this layer only
        res["context"] = context
        parts_svg(res, r, a.out + ".svg", Path(a.parts[-1]).stem)
        pic, clean = parts_overlay(img, r, band, res)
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


if __name__ == "__main__":
    main()
