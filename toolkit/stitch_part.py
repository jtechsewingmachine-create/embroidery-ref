"""Redraw step 4 (A-075): one part of an approved redraw -> stitch SVG -> DST, through digitise.py and Ink/Stitch.

  python toolkit/stitch_part.py samples/reference/p06_chatgpt_peacock.png --height 150 \
      --parts samples/redraw/p07_parts_b1.json ... --parts samples/redraw/p07_parts_d2.json \
      --part samples/redraw/p07_part_headneck.json --fabric cotton -o samples/output/P07HEAD

The part JSON names the part and gives a clip polygon (picture pixels). Everything of the step 3 colour picture
whose centre line lies mostly inside the polygon is sewn; lines and fills are cut at the polygon.
Sewing order: fills (blue, green, maroon), ivory (fills, then pearls and the eye), magenta, dark lines,
gold blend shapes, then zari: lines first, the outline last (it covers where lines end on it).
A line of one width is a one-line satin stroke; a line whose width changes (tapers) is a two-rail satin column
with rungs; a shape with exactly two corners (a crescent) is a satin column between its two edges; other shapes
are fills. Fills stop 0.3 mm inside the details on top of them, so nothing is sewn twice.
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).parent))
import digitise as dg                                    # noqa: E402
import redraw as rd                                      # noqa: E402
from trace_art import THREAD, ZARI                       # noqa: E402

COLOUR = {**THREAD, "magenta": THREAD["maroon"], "shine": THREAD["ivory"], "gold": ZARI, "dark": "#3c2a11"}   # magenta: the iris, after the ivory eye
# fills first, then details on top of them (_d: same thread, sewn after every fill: a fill sewn after a detail
# overlapped it and shrank the tail's blue eye centres), then gold, then the dark lines
ORDER = ("blue", "green", "maroon", "ivory", "ivory_d", "blue_d", "magenta", "shine", "goldfill", "gold", "dark")
COLOUR.update({k + "_d": COLOUR[k] for k in ("ivory", "blue")})
DARK_RUN = {"running_stitch_length_mm": 1.0, "bean_stitch_repeats": 1}
# thin gold (drop rings, moon): one pass; the bean version sent 21% of needle 5's stitches back into the same
# hole and needle 5 broke on the sew-out (A-088)
GOLD_RUN = {"running_stitch_length_mm": 0.8, "bean_stitch_repeats": 0}   # 0.4 mm picture lines: a short bean stitch
RUNG_MM = 2.5                                            # rung spacing on two-rail satins


def poly_d(p, closed):
    return "M " + " L ".join("%.2f,%.2f" % tuple(q) for q in p) + (" Z" if closed else "")


def segs_d(segs, closed=True):
    d = "M %.2f,%.2f " % tuple(segs[0][0]) + " ".join(
        "C %.2f,%.2f %.2f,%.2f %.2f,%.2f" % (*c[1], *c[2], *c[3]) for c in segs)
    return d + (" Z" if closed else "")


def mask_d(mask):
    """A raster region as smooth closed subpaths (holes included; sew with fill-rule evenodd)."""
    from scipy.ndimage import gaussian_filter1d
    cs, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    for c in cs:
        q = c[:, 0].astype(float)
        if len(q) < 8:
            continue
        q = np.c_[gaussian_filter1d(q[:, 0], 1.0, mode="wrap"), gaussian_filter1d(q[:, 1], 1.0, mode="wrap")]
        q = cv2.approxPolyDP(q.astype(np.float32).reshape(-1, 1, 2), 0.3, True)[:, 0]
        if len(q) >= 3:
            out.append(poly_d(q, True))
    return " ".join(out)


def axis_angle(mask):
    """Fill row angle: along the region's long axis (degrees, Ink/Stitch convention)."""
    ys, xs = np.nonzero(mask)
    if len(xs) < 3:
        return 0
    ev, vec = np.linalg.eigh(np.cov(np.c_[xs, ys].T))
    v = vec[:, -1]
    return round(float(np.degrees(np.arctan2(-v[1], v[0]))) % 180)


def inside_share(pts, clip, mask=None):
    if mask is not None:
        xy = pts.round().astype(int)
        return float(mask[xy[:, 1].clip(0, mask.shape[0] - 1), xy[:, 0].clip(0, mask.shape[1] - 1)].mean())
    return float(np.mean([clip.contains_point(tuple(q)) for q in pts])) if len(pts) else 0.0


def clip_line(pts, clip_poly):
    """Pieces of a polyline inside the clip polygon (shapely), as (N, 2) arrays."""
    from shapely.geometry import LineString
    g = LineString(pts).intersection(clip_poly)
    geoms = getattr(g, "geoms", [g])
    return [np.array(x.coords) for x in geoms if x.geom_type == "LineString" and len(x.coords) > 1]


SPLIT_DEG = 60.0                                          # a satin line turning sharper than this is split there


def split_sharp(pts, mm, deg=SPLIT_DEG, win_mm=0.6, ext_px=0.0):
    """Cut a polyline where it turns sharply: a one-line satin fans long stitches round a sharp corner (crest base).
    ext_px: each cut end runs on past the corner along its own direction, so the tip stays covered (square satin
    ends left the cloth showing at every feather tip)."""
    q, _ = rd.resample(pts, 1.0)
    k = max(2, round(win_mm / mm))
    if len(q) < 2 * k + 2:
        return [q]
    a_ = q[k:-k] - q[:-2 * k]
    b_ = q[2 * k:] - q[k:-k]
    ang = np.degrees(np.abs(np.arctan2(a_[:, 0] * b_[:, 1] - a_[:, 1] * b_[:, 0], (a_ * b_).sum(1))))
    sharp = np.nonzero(ang > deg)[0] + k
    cuts, last = [], -10 * k
    for i in sharp:                                       # one cut per corner: its sharpest point
        if i - last > k:
            cuts.append([i])
        else:
            cuts[-1].append(i)
        last = i
    at = [c[int(np.argmax(ang[np.array(c) - k]))] for c in cuts]
    pieces, start = [], 0
    for i in at + [len(q) - 1]:
        if i - start > 2:
            piece = q[start:i + 1]
            if ext_px and start in at:
                t_ = piece[0] - piece[min(k, len(piece) - 1)]
                piece = np.vstack([piece[0] + t_ / (np.hypot(*t_) + 1e-9) * ext_px, piece])
            if ext_px and i in at:
                t_ = piece[-1] - piece[max(-k - 1, -len(piece))]
                piece = np.vstack([piece, piece[-1] + t_ / (np.hypot(*t_) + 1e-9) * ext_px])
            pieces.append(piece)
        start = i
    return pieces


def stroke_params(width_mm, zari, fabric):
    """Ink/Stitch params for a stroke we build ourselves (apply_profile leaves elements that carry params alone)."""
    p = {**dg.stroke_params(width_mm, fabric, []), **dg.lock_params()}
    if zari:
        z = dg.PROFILE["zari"]
        p.update(ties=z["ties"], trim_after="True", lock_start_scale_mm=z["lock_scale_mm"], lock_end_scale_mm=z["lock_scale_mm"])
        if p.get("satin_column") == "True":
            p["zigzag_spacing_mm"] = z["satin_spacing_mm"]
    return p


def satin_column(left, right, step_px):
    """Two rails (same direction) + rungs every step_px along them -> path d for an Ink/Stitch satin column."""
    if len(left) < 2 or len(right) < 2:
        return None
    left, _ = rd.resample(left, 1.0)
    right, _ = rd.resample(right, 1.0)
    n = max(len(left), len(right))
    t = np.linspace(0, 1, n)
    L = np.c_[[np.interp(t, np.linspace(0, 1, len(left)), left[:, i]) for i in (0, 1)]].T
    R = np.c_[[np.interp(t, np.linspace(0, 1, len(right)), right[:, i]) for i in (0, 1)]].T
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
    at = np.unique(np.r_[np.searchsorted(s, np.arange(step_px / 2, s[-1], step_px)), 0, n - 1].clip(0, n - 1))
    # a rung must cross both rails, not just touch them (end-on-rail rungs broke Ink/Stitch on the full design)
    rungs = [poly_d(np.array([L[i] + (L[i] - R[i]) * 0.2, R[i] + (R[i] - L[i]) * 0.2]), False) for i in at[1:-1]
             if np.hypot(*(L[i] - R[i])) > 1]
    return " ".join([poly_d(L, False), poly_d(R, False)] + rungs)


SATIN_SOLID_MM = 5.0
SOLID_SPLIT_MM = 4.5                                     # longest satin stitch in a blend solid (A-088)                                     # a solid this narrow (dot, crescent, drop, eye) is sewn as satin


def solid_satin(cont, step_px):
    """A small solid (one closed outline, no holes) as a satin column: the outline split at its two farthest points
    (the tips along its long axis) gives the two rails; stitches run across it like a hand-digitised dot."""
    from scipy.spatial.distance import pdist, squareform
    q, _ = rd.resample(np.vstack([cont, cont[:1]]), 1.0)
    q = q[:-1]
    sub = q[::max(1, len(q) // 120)]
    i, j = np.unravel_index(np.argmax(squareform(pdist(sub))), (len(sub), len(sub)))
    a, b = sorted((int(np.argmin(np.hypot(*(q - sub[i]).T))), int(np.argmin(np.hypot(*(q - sub[j]).T)))))
    left, right = q[a:b + 1], np.vstack([q[b:], q[:a + 1]])[::-1]
    return satin_column(left, right, step_px)


def mask_solid(mask, mm):
    """(outline, widest mm) when a region is one piece without holes, else None."""
    cs, hier = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    if len(cs) != 1:
        return None
    wide = 2 * cv2.distanceTransform(np.pad(mask, 1).astype(np.uint8), cv2.DIST_L2, 5).max() * mm
    return cs[0][:, 0].astype(float), wide


def line_rails(Q, mm):
    """Rails of a line whose width changes: the centre line offset by half its width each side."""
    dense = rd.sample_segs(Q["segs"], 1)
    s_d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(dense, axis=0), axis=1))]
    s_p = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q["pts"], axis=0), axis=1))]
    w = np.interp(s_d / s_d[-1] * s_p[-1], s_p, np.asarray(Q["w"], float)) / mm / 2
    t = np.gradient(dense, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    nrm = np.c_[-t[:, 1], t[:, 0]]
    w = np.maximum(w, 0.15 / mm)                         # a tip keeps a hair of width so the rails stay apart
    return dense + nrm * w[:, None], dense - nrm * w[:, None]


def build_part(img, height, parts_files, part, fabric, edged=()):
    from matplotlib.path import Path as MPath
    from shapely.geometry import Polygon
    r = rd.outline_layer(img, height)
    band, _ = rd.rails(r)
    parts = {}
    for f in parts_files:
        parts.update({k: v for k, v in json.loads(Path(f).read_text()).items() if not k.startswith("_")})
    res = rd.parts_layer(img, height, parts, band, rd.outline_centre(r, r["band_all"]), r["W"])
    mm, shape = res["mm"], band.shape
    clip = MPath(np.array(part["clip"], float))
    clip_poly = Polygon(part["clip"])
    clip_mask = np.zeros(shape, np.uint8)
    cv2.fillPoly(clip_mask, [np.array(part["clip"], np.int32)], 1)
    clip_mask = clip_mask > 0
    fills, ring, rep, small = rd.fill_regions(img, r, res)
    items = {k: [] for k in ORDER}                       # colour -> [(element attrs, kind note)]
    report = {"fills": 0, "satin_lines": 0, "satin_columns": 0, "running": 0, "details": 0, "dark_lines": 0, "gold_bean": 0}
    dark = part.get("dark_lines", False)                 # the picture's thin dark lines, sewn as bean stitch (A-085)

    def add(colour, d, style, params=None, note="", pts=None):
        items[colour].append(({"d": d, "style": style, **{"{%s}%s" % (dg.NS["inkstitch"], k): str(v)
                                                         for k, v in (params or {}).items()}}, note, pts))

    def dark_lines(chains, note, colour="dark", min_mm=1.0, bean=True, gold=False):
        for c_ in chains:
            closed_small = np.hypot(*(c_[0] - c_[-1])) < 2 and np.linalg.norm(np.diff(c_, axis=0), axis=1).sum() * mm < 12
            for piece in [c_]:                       # a running line turns corners itself: splitting only added trims
                if np.linalg.norm(np.diff(piece, axis=0), axis=1).sum() * mm < min_mm:
                    continue
                run = {"running_stitch_length_mm": 0.8, "bean_stitch_repeats": 0} if closed_small else DARK_RUN
                if not bean:
                    run = {**run, "bean_stitch_repeats": 0}
                if gold:
                    run = GOLD_RUN
                    report["gold_bean"] += 1
                if note == "eye shine":
                    run = {"running_stitch_length_mm": 0.8, "bean_stitch_repeats": 1}
                q_ = rd.resample(piece, 2.0)[0]
                add(colour, poly_d(q_, False), "fill:none;stroke:%s;stroke-width:%.3f"
                    % (COLOUR[colour], 0.3 / mm), {**run, **dg.lock_params(), "trim_after": "True"}, note, q_)
                report["dark_lines"] += 1

    def hole_lines(hole, slit):
        """A closed hole's dark line: a slit's centre line, or a small hole's own outline."""
        from scipy.ndimage import gaussian_filter1d
        if slit:
            return [smooth(np.array(c_, float)[:, ::-1]) for c_ in skeleton_lines(hole > 0) if len(c_) > 4]
        c_ = cv2.findContours(hole, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0][0][:, 0].astype(float)
        c_ = np.c_[gaussian_filter1d(c_[:, 0], 1.5, mode="wrap"), gaussian_filter1d(c_[:, 1], 1.5, mode="wrap")]
        return [np.vstack([c_, c_[:1]])]

    def solid(colour, mask, note):
        """A filled area: satin when it is small and narrow (dot, crescent, drop, eye, beak), else a fill.
        Holes under 2 mm2 (the beak's nostril) are closed first: a gap that small does not stay open in stitches."""
        cs_, hier_ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
        if hier_ is not None:
            mask = mask.astype(np.uint8)
            for c_, h_ in zip(cs_, hier_[0]):
                if h_[3] < 0:
                    continue
                (cx, cy), (w_, h2), _ = cv2.minAreaRect(c_)
                slit = max(w_, h2) > 4 * max(1.0, min(w_, h2))
                if dark and colour in ("gold", "goldfill") and (slit or cv2.contourArea(c_) * mm * mm < 6.0):
                    cv2.drawContours(mask, [c_], -1, 1, -1)   # sewn closed; the picture's dark line goes on top
                    hole = np.zeros(shape, np.uint8)
                    cv2.drawContours(hole, [c_], -1, 1, -1)
                    dark_lines(hole_lines(hole, slit), "hole line")
                    continue
                if cv2.contourArea(c_) * mm * mm < 2.0:
                    cv2.drawContours(mask, [c_], -1, 1, -1)
                    continue
                if slit:                                      # a slit (the beak's mouth): open it to the edge
                    outer_ = np.vstack([c2[:, 0] for c2, h3 in zip(cs_, hier_[0]) if h3[3] < 0]).astype(float)
                    q_ = c_[:, 0].astype(float)
                    vx, vy, _, _ = cv2.fitLine(c_, cv2.DIST_L2, 0, 0.01, 0.01).ravel()
                    along = q_ @ np.array([vx, vy])
                    for e_ in (q_[np.argmin(along)], q_[np.argmax(along)]):   # each end of the slit, by the
                        t_ = outer_[np.argmin(np.hypot(*(outer_ - e_).T))]   # shortest cut to the edge
                        cv2.line(mask, tuple(int(v) for v in e_), tuple(int(v) for v in t_), 0,
                                 max(2, int(round(min(w_, h2)))))
            mask = mask > 0
            n_, lab_ = cv2.connectedComponents(mask.astype(np.uint8), connectivity=4)
            if n_ > 2:                                    # the cut made pieces: each on its own
                for i_ in range(1, n_):
                    if (lab_ == i_).sum() * mm * mm >= 0.5:
                        solid(colour, lab_ == i_, note)
                return
        sol = mask_solid(mask, mm)
        d_ = solid_satin(sol[0], 0.8 / mm) if sol is not None and sol[1] <= SATIN_SOLID_MM else None
        if d_ is not None:
            prm = stroke_params(max(sol[1], dg.PROFILE["satin"]["min_width_mm"]), colour == "gold", fabric)
            prm["satin_column"] = "True"
            prm["trim_after"] = "True"                     # no thread sewn across the cloth to the next dot
            # P07FULL sew-out (A-088): ~1,900 blend satin stitches over 4 mm and needle 1 broke at the wing
            # feathers; split them at 4.5 mm, random phase so the split holes do not line up into a seam
            prm.update(max_stitch_length_mm=SOLID_SPLIT_MM, random_split_phase="True")
            add(colour, d_, "fill:none;stroke:%s;stroke-width:%.3f" % (COLOUR[colour], 0.1 / mm),
                prm, note + " (satin)")
            report["satin_columns"] += 1
        else:
            add(colour, mask_d(mask), "fill:%s;fill-rule:evenodd;stroke:none" % COLOUR[colour],
                {**dg.fill_params(fabric), **dg.lock_params(), "angle": axis_angle(mask)}, note + " (fill)")
            report["fills"] += 1

    # every zari line and the outline ring, each as a mask: a line that ends on another stops 0.4 mm inside it,
    # so its satin ends square instead of turning the join's corner (that fanned long stitches, first P07HEAD try)
    line_masks = [(id(Q), rd.stroke_mask(Q, shape, mm)) for P in res["parts"].values()
                  if P["type"] in ("line", "strokes", "inner") for Q in P["paths"]]
    all_lines = ring.copy()
    for _, m_ in line_masks:
        all_lines |= m_

    def trim_ends(Q, dense):
        own = next(m_ for i_, m_ in line_masks if i_ == id(Q))
        others = all_lines & ~(own & ~cv2.dilate(
            (all_lines & ~own).astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool))
        depth = cv2.distanceTransform(others.astype(np.uint8), cv2.DIST_L2, 5)
        own_only = cv2.distanceTransform((~(all_lines & ~own)).astype(np.uint8), cv2.DIST_L2, 5)
        xy = dense.round().astype(int)
        deep = own_only[xy[:, 1], xy[:, 0]] == 0         # inside another line
        inside = depth[xy[:, 1], xy[:, 0]] * mm
        a_, b_ = 0, len(dense)
        for end in ("start", "end"):
            if Q["joins"][0 if end == "start" else -1] != "joined":
                continue
            idx = range(len(dense)) if end == "start" else range(len(dense) - 1, -1, -1)
            last_in = None
            for i_ in idx:
                if not deep[i_]:
                    break
                if inside[i_] > 0.4 or last_in is None:
                    last_in = i_
            if last_in is not None:
                cut = [i_ for i_ in idx if deep[i_] and inside[i_] <= 0.45]
                k_ = cut[-1] if cut else last_in
                if end == "start":
                    a_ = max(a_, k_)
                else:
                    b_ = min(b_, k_ + 1)
        return dense[a_:b_] if b_ - a_ > 2 else dense

    def seg_mask(segs_list):
        m = np.zeros(shape, np.uint8)
        cv2.fillPoly(m, [rd.sample_segs(sg).round().astype(np.int32) for sg in segs_list], 1)
        return m > 0

    # details on top (eye, pearls, dots): the fills under them stop 0.3 mm inside their edge
    on_top = np.zeros(shape, bool)
    for P in res["parts"].values():
        for Q in P["paths"]:
            fill_detail = P["type"] in ("pearls", "drops") or Q.get("kind") == "fill"
            if fill_detail and inside_share(rd.sample_segs(Q["segs"]), clip) > 0.5:
                m = np.zeros(shape, np.uint8)
                cv2.fillPoly(m, [rd.sample_segs(Q["segs"]).round().astype(np.int32)], 1)
                on_top |= cv2.erode(m, rd.disc(0.3 / mm)) > 0
    for k, grown, _ in fills:
        m = grown & clip_mask & ~on_top
        if m.sum() * mm * mm < 0.5 or m.sum() < 0.3 * grown.sum():
            continue                                     # a speck, or an area that belongs to the next part
        if (m & small).sum() > 0.5 * m.sum():
            continue                                     # too small to sew as a fill: the lines round it cover it
        solid(k, m, "fill area")

    for name, P in res["parts"].items():
        t = P["type"]
        if t in ("pearls", "drops"):
            for Q in P["paths"]:
                if inside_share(rd.sample_segs(Q["segs"]), clip) > 0.5:
                    solid("ivory_d", seg_mask([Q["segs"]]), t)
                    report["details"] += 1
                    if t == "drops" and dark:               # owner (A-087): a drop is ivory inside a thin gold ring,
                        from shapely.geometry import Polygon as SPoly   # as in the picture: ivory satin, then the
                        q_ = np.array(SPoly(rd.sample_segs(Q["segs"])).buffer(-0.3 / mm).exterior.coords)  # ring on top
                        add("goldfill", poly_d(q_, False), "fill:none;stroke:%s;stroke-width:%.3f" % (COLOUR["goldfill"], 0.3 / mm),
                            {**GOLD_RUN, **dg.lock_params(), "trim_after": "True"}, "drop ring", q_)
                        report["gold_bean"] += 1
        elif t in ("eyes", "ring", "head_eye"):
            for Q in P["paths"]:
                pts = rd.sample_segs(Q["segs"])
                if inside_share(pts, clip) <= 0.5:
                    continue
                c = {"maroon": "magenta"}.get(Q["colour"], Q["colour"])
                if Q["kind"] == "fill":
                    solid(c + "_d" if c in ("ivory", "blue") else c, seg_mask([Q["segs"]]), name)
                    report["details"] += 1
                elif Q["kind"] == "line":
                    add(c, segs_d(Q["segs"]), "fill:none;stroke:%s;stroke-width:%.3f" % (COLOUR[c], float(Q["w"][0]) / mm),
                        stroke_params(float(Q["w"][0]), c == "gold", fabric), "ring satin")
                    report["satin_lines"] += 1
                elif not (dark and t == "head_eye"):     # with dark lines on, the picture's own eye outline replaces the lid
                    add(c, segs_d(Q["segs"], False), "fill:none;stroke:%s;stroke-width:%.3f" % (COLOUR[c], 0.3 / mm),
                        stroke_params(0.3, c == "gold", fabric), "running")
                    report["running"] += 1
        elif t == "shape":
            if inside_share(np.vstack([rd.sample_segs(Q["segs"]) for Q in P["paths"]]), clip) <= 0.5:
                continue
            m = rd.part_masks(P, shape, mm)[0]
            n_, lab_ = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
            for i_ in range(1, n_):                      # each piece (a foot, a claw) on its own
                solid("goldfill", lab_ == i_, name)
        elif t in ("line", "strokes", "inner"):
            for Q in P["paths"]:
                dense = rd.sample_segs(Q["segs"], 1)
                if inside_share(dense, clip) <= 0.5:
                    continue
                w = np.asarray(Q["w"], float)
                if np.ptp(w) < 0.05:
                    for piece in [x for c_ in clip_line(trim_ends(Q, dense), clip_poly)
                                  for x in split_sharp(c_, mm, ext_px=w[0] / 2 / mm)]:
                        if np.linalg.norm(np.diff(piece, axis=0), axis=1).sum() * mm < max(1.0, w[0]):
                            continue                     # a stub shorter than its width (broke Ink/Stitch: 0.7 mm)
                        q_ = rd.resample(piece, 2.0)[0]
                        add("gold", poly_d(q_, False), "fill:none;stroke:%s;stroke-width:%.3f"
                            % (ZARI, w[0] / mm), stroke_params(float(w[0]), True, fabric), "satin line", q_)
                        report["satin_lines"] += 1
                else:
                    L, R = line_rails(Q, mm)
                    prm = stroke_params(float(w.max()), True, fabric)
                    prm["satin_column"] = "True"
                    d_ = satin_column(L, R, RUNG_MM / mm)
                    if d_ is None:
                        continue
                    add("gold", d_, "fill:none;stroke:%s;stroke-width:%.3f" % (ZARI, 0.1 / mm), prm, "tapered satin")
                    report["satin_columns"] += 1
    # the outline ring: its centre line, W/2 inside the silhouette, sewn last
    W = r["W"] / mm
    solids = np.zeros(shape, bool)
    for P in res["parts"].values():
        if P["type"] == "shape":
            solids |= rd.part_masks(P, shape, mm)[0]
    solids = cv2.dilate(solids.astype(np.uint8), rd.disc(0.3 / mm)) > 0
    from shapely.geometry import Polygon as SPoly
    for P in r["paths"]:
        loop = SPoly(rd.sample_segs(P["segs"])).buffer(0)
        hole = rd._is_hole(P, r["ink"])
        centre = loop.buffer(W / 2 if hole else -W / 2)
        for g in getattr(centre, "geoms", [centre]):
            if g.is_empty:
                continue
            for b in [g.exterior, *g.interiors]:
                pts, _ = rd.resample(np.array(b.coords), 1.0)
                xy = np.c_[np.clip(pts[:, 0].round().astype(int), 0, shape[1] - 1),
                           np.clip(pts[:, 1].round().astype(int), 0, shape[0] - 1)]
                # the outline where it is an outline line: not where a solid part (beak, feet) owns its edge,
                # as in the approved colour picture (the solid is drawn over the ring there)
                ok = ring[xy[:, 1], xy[:, 0]] & ~solids[xy[:, 1], xy[:, 0]]
                if not ok.any():
                    continue
                if not ok.all():                          # start the loop where the outline is off: no seam mid-run
                    k0 = int(np.argmin(ok))
                    pts, ok = np.roll(pts, -k0, axis=0), np.roll(ok, -k0)
                runs, cur = [], []
                for q_, o_ in zip(pts, ok):
                    if o_:
                        cur.append(q_)
                    elif cur:
                        runs.append(np.array(cur))
                        cur = []
                if cur:
                    runs.append(np.array(cur))
                if ok.all():
                    runs = [np.vstack([pts, pts[:1]])]
                for piece in [x for run in runs if len(run) > 2 for c_ in clip_line(run, clip_poly)
                              for x in split_sharp(c_, mm, ext_px=W / 2)]:
                    if np.linalg.norm(np.diff(piece, axis=0), axis=1).sum() * mm < max(1.0, r["W"]):
                        continue
                    q_ = rd.resample(piece, 2.0)[0]
                    add("gold", poly_d(q_, False), "fill:none;stroke:%s;stroke-width:%.3f"
                        % (ZARI, W), stroke_params(r["W"], True, fabric), "outline satin", q_)
                    report["satin_lines"] += 1
    if dark:
        add_dark_lines(img, res, r, ring & ~solids, line_masks, clip_mask, on_top, mm, dark_lines)
        items["dark"] = chain_order(items["dark"], 1.0 / mm)
    # zari: lines nearest-first, then the outline nearest-first (still last, over the line ends); no trim between
    # pieces that meet (A-069 still holds: zari never crosses the cloth)
    g_ = items["gold"]
    items["gold"] = ([e for e in g_ if e[2] is None]
                     + chain_order([e for e in g_ if e[2] is not None and e[1] != "outline satin"], 1.0 / mm)
                     + chain_order([e for e in g_ if e[1] == "outline satin"], 1.0 / mm))
    report["trims_saved"] = sum(1 for k_ in ("dark", "gold") for a_, _, _ in items[k_]
                                if a_.get("{%s}trim_after" % dg.NS["inkstitch"]) == "False")
    return items, (shape, mm), report


def link_trims(entries, near_px):
    """No trim after a line when the next one starts where it ends (within near_px): no thread crosses the cloth."""
    key = "{%s}trim_after" % dg.NS["inkstitch"]
    for (a, _, p), (_, _, q) in zip(entries, entries[1:]):
        if p is not None and q is not None and np.hypot(*(q[0] - p[-1])) <= near_px:
            a[key] = "False"


def chain_order(entries, near_px):
    """Sew dark lines nearest-first, each turned to start at the end nearest the last one; trim only when the next
    line starts more than near_px away (one trim per line gave 776 trims on the full design)."""
    key = "{%s}trim_after" % dg.NS["inkstitch"]
    left, out, at = list(entries), [], None
    while left:
        if at is None:
            i, flip = 0, False
        else:
            d = [(min(np.hypot(*(e[2][0] - at)), np.hypot(*(e[2][-1] - at))), k) for k, e in enumerate(left)]
            i = min(d)[1]
            flip = np.hypot(*(left[i][2][-1] - at)) < np.hypot(*(left[i][2][0] - at))
        attrs, note, pts = left.pop(i)
        if flip:
            pts = pts[::-1]
            attrs = {**attrs, "d": poly_d(pts, False)}
        if out:
            gap = np.hypot(*(pts[0] - out[-1][2][-1]))
            out[-1][0][key] = "True" if gap > near_px else "False"
        out.append((dict(attrs), note, pts))
        at = pts[-1]
    return out


def smooth(c, sigma=2.0):
    from scipy.ndimage import gaussian_filter1d
    return np.c_[gaussian_filter1d(c[:, 0], sigma, mode="nearest"), gaussian_filter1d(c[:, 1], sigma, mode="nearest")]


def skeleton_lines(mask):
    from trace_art import skeleton_lines as sl
    return sl(mask)


def add_dark_lines(img, res, r, ring_sewn, line_masks, clip_mask, on_top, mm, dark_lines):
    """The picture's thin dark lines (A-085), sewn last as bean stitch:
    1. round every gold part: the edge of everything sewn in gold, 0.35 mm out (as the picture's dark edge sits
       on the gold's edge); holes under 6 mm2 (crest centres) get none, they would close up;
    2. the picture's dark lines away from gold (eye outline, iris ring), along their centre lines;
    3. thin colour lines inside a detail (the eye's maroon liner), in their own colour;
    4. the eye's shine: a tiny ivory tack where the picture has a white dot under 1.2 mm2 on the iris."""
    from trace_art import classify
    shape = clip_mask.shape
    gold = ring_sewn.copy()
    for _, m_ in line_masks:
        gold |= m_
    for P in res["parts"].values():
        if P["type"] in ("shape", "drops"):
            gold |= rd.part_masks(P, shape, mm)[0]
        elif P["type"] in ("eyes", "ring", "head_eye"):
            for k, m_ in enumerate(rd.part_masks(P, shape, mm)):
                if P["paths"][k]["kind"] == "line" and P["paths"][k]["colour"] == "gold":
                    gold |= m_
    gold &= clip_mask
    inner = cv2.erode(clip_mask.astype(np.uint8), rd.disc(0.4 / mm)) > 0        # not along the part's cut edge
    # a single 0.4 mm thread on the gold's edge (the satin's pull compensation reaches 0.2 mm out): crisp, and the
    # line adds about 0.3 mm, not the 0.7 mm a line beside the gold added
    grown = cv2.dilate(gold.astype(np.uint8), rd.disc(0.1 / mm))
    cs, hier = cv2.findContours(grown, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    chains = []
    for c_, h_ in zip(cs, hier[0]):
        if h_[3] >= 0 and cv2.contourArea(c_) * mm * mm < 6.0:
            continue
        q = smooth(c_[:, 0].astype(float), 1.5)
        ok = inner[q[:, 1].round().astype(int).clip(0, shape[0] - 1), q[:, 0].round().astype(int).clip(0, shape[1] - 1)]
        if ok.all():
            chains.append(np.vstack([q, q[:1]]))
            continue
        k0 = int(np.argmin(ok))
        q, ok = np.roll(q, -k0, axis=0), np.roll(ok, -k0)
        run = []
        for p_, o_ in zip(q, ok):
            if o_:
                run.append(p_)
            elif run:
                chains.append(np.array(run))
                run = []
        if run:
            chains.append(np.array(run))
    # single running: the picture's edge is 0.37 mm; bean (3 threads) made every gold line read 1.4 mm wider
    dark_lines([c_ for c_ in chains if len(c_) > 3], "gold edge", bean=False)
    # the picture's thin gold pieces that no part draws (the moon under the belly pearl, A-087): too thin for satin
    # (0.5 mm), so a gold blend bean line along their centre line
    m0 = classify(img)
    n, lab, st, _ = cv2.connectedComponentsWithStats((m0["gold"] & clip_mask).astype(np.uint8), connectivity=8)
    drawn = cv2.dilate(grown, rd.disc(0.3 / mm)) > 0
    for i in range(1, n):
        if not 0.8 <= st[i, 4] * mm * mm <= 4.0:
            continue
        piece = lab == i
        if (piece & drawn).sum() > 0.2 * st[i, 4]:
            continue                                     # part of something already drawn (a drop ring, a line)
        if 2 * cv2.distanceTransform(piece.astype(np.uint8), cv2.DIST_L2, 5).max() * mm > 1.0:
            continue
        lines_ = [smooth(np.array(c_, float)[:, ::-1], 2.0) for c_ in skeleton_lines(piece) if len(c_) * mm >= 1.5]
        dark_lines(lines_, "thin gold", "goldfill", min_mm=1.5, gold=True)
        edge_ = np.zeros(shape, np.uint8)                 # and its dark edge, like every gold part
        for c_ in lines_:
            cv2.polylines(edge_, [c_.round().astype(np.int32)], False, 1, max(1, round(1.0 / mm)))
        for c_ in cv2.findContours(edge_, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
            q = smooth(c_[:, 0].astype(float), 1.5)
            dark_lines([np.vstack([q, q[:1]])], "thin gold edge", bean=False)
    m = classify(img)
    # real gold only: antialias pixels between ivory and dark also read as gold and hid the eye's outline
    g_ = cv2.morphologyEx(m["gold"].astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    n, lab, st, _ = cv2.connectedComponentsWithStats(g_, connectivity=8)
    g_ = np.isin(lab, [i for i in range(1, n) if st[i, 4] * mm * mm >= 1.0])
    near_gold = cv2.dilate(g_.astype(np.uint8), rd.disc(0.6 / mm)) > 0
    # pearls are redrawn (fewer, moved): the picture's rims would miss them, so each drawn pearl gets its own rim
    dots = np.zeros(shape, bool)
    n, lab, st, _ = cv2.connectedComponentsWithStats(m["ivory"].astype(np.uint8), connectivity=8)
    for i in range(1, n):
        if 2.0 <= st[i, 4] * mm * mm <= 12 and 0.75 < st[i, 2] / st[i, 3] < 1.33:
            dots |= lab == i
    # drawn details outline themselves from their own smooth shape (pearls, eye white, iris, eye and flower dots):
    # the picture's lines round them are pixel-traced and miss them where the redraw moved or rounded them
    from shapely.geometry import Polygon as SPoly
    rims, own = [], np.zeros(shape, np.uint8)
    for P in res["parts"].values():
        if P["type"] == "drops":
            dots |= rd.part_masks(P, shape, mm)[0]          # gold: already edged with the gold parts
        for Q in P["paths"]:
            if not (P["type"] == "pearls" or (P["type"] in ("ring", "head_eye") and Q.get("kind") == "fill")):
                continue
            q = rd.sample_segs(Q["segs"])
            if inside_share(q, None, clip_mask) <= 0.5:
                continue
            g = SPoly(q).buffer(0.15 / mm)                  # on the satin's edge (pull compensation 0.2 mm)
            q = np.array(g.exterior.coords)
            rims.append(q)
            cv2.polylines(own, [q.round().astype(np.int32)], True, 1, 1)
    dots |= own > 0
    dark_lines(rims, "detail rim")
    lone = m["dark"] & clip_mask & ~near_gold & inner & ~(cv2.dilate(dots.astype(np.uint8), rd.disc(0.6 / mm)) > 0)
    # a dark ring under 1.5 mm across is a shine dot's antialias rim, not a line
    dark_lines([smooth(np.array(c_, float)[:, ::-1], 3.0) for c_ in skeleton_lines(lone)
                if len(c_) * mm >= 1.5 and np.ptp(np.array(c_), axis=0).max() * mm >= 1.5], "picture dark line")
    in_detail = cv2.dilate(on_top.astype(np.uint8), rd.disc(0.3 / mm)) > 0
    for k, colour in (("maroon", "magenta"),):           # the eye's liner; blue slivers at a detail's edge are not lines
        n, lab, st, _ = cv2.connectedComponentsWithStats((m[k] & in_detail & clip_mask).astype(np.uint8), connectivity=8)
        for i in range(1, n):
            piece = lab == i
            if 2 * cv2.distanceTransform(piece.astype(np.uint8), cv2.DIST_L2, 5).max() * mm < 1.2:
                dark_lines([smooth(np.array(c_, float)[:, ::-1], 3.0) for c_ in skeleton_lines(piece)
                            if len(c_) * mm >= 2.0], "thin %s line" % k, colour)
    # the shine is the head eye's only: elsewhere light specks on magenta matched and got 5-pass tacks (14 of them,
    # needle 12 broke, A-088)
    iris_zone = np.zeros(shape, bool)
    for P in res["parts"].values():
        if P["type"] == "head_eye":
            for m_ in rd.part_masks(P, shape, mm):
                iris_zone |= m_
    n, lab, st, cen = cv2.connectedComponentsWithStats((m["ivory"] & on_top & iris_zone & clip_mask).astype(np.uint8),
                                                       connectivity=8)
    iris = cv2.erode(on_top.astype(np.uint8), rd.disc(0.2 / mm)) > 0
    for i in range(1, n):
        x, y = cen[i]
        if 0.2 <= st[i, 4] * mm * mm <= 1.2 and m["maroon"][max(0, int(y) - 8):int(y) + 9, max(0, int(x) - 8):int(x) + 9].any():
            half = 0.4 / mm                                       # a 0.8 mm tack, sewn 5 times (C78 keeps >= 0.5 mm)
            dark_lines([np.array([[x - half, y], [x + half, y]])], "eye shine", "shine", min_mm=0.5)


def write_svg(items, shape, mm, path):
    h, w = shape
    root = ET.Element("{%s}svg" % dg.NS["svg"], {"width": "%.3fmm" % (w * mm), "height": "%.3fmm" % (h * mm),
                                                 "viewBox": "0 0 %d %d" % (w, h)})
    n = 0
    for colour in ORDER:
        g = ET.SubElement(root, "{%s}g" % dg.NS["svg"], {"id": colour})
        for attrs, note, _ in items[colour]:
            n += 1
            el = ET.SubElement(g, "{%s}path" % dg.NS["svg"], {"id": "%s_%d" % (colour, n), **attrs})
            el.set("{%s}label" % dg.NS["inkscape"], note)
    tree = ET.ElementTree(root)
    tree.write(path, xml_declaration=True, encoding="utf-8")
    return tree


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--height", type=float, required=True)
    ap.add_argument("--parts", action="append", required=True)
    ap.add_argument("--part", required=True, help="part JSON: name, clip polygon")
    ap.add_argument("--fabric", default="cotton", choices=sorted(dg.PROFILE["fabrics"]))
    ap.add_argument("--hoop", default="270x170")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    img = cv2.cvtColor(cv2.imread(a.image), cv2.COLOR_BGR2RGB)
    part = json.loads(Path(a.part).read_text())
    items, (shape, mm), report = build_part(img, a.height, a.parts, part, a.fabric)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    tree = write_svg(items, shape, mm, out.with_name(out.stem + "_art.svg"))
    notes = dg.apply_profile(tree, a.fabric, [ZARI])     # only elements without params get the profile
    print(json.dumps({"part": part.get("name"), "elements": report,
                      "colours": [c for c in ORDER if items[c]]}, indent=1))
    dg.finish(tree, out, a.hoop, notes)


if __name__ == "__main__":
    main()
