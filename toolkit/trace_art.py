"""Flat artwork picture (e.g. from an image generator, A-072) -> embroidery SVG for digitise.py.

  python toolkit/trace_art.py art.png --height 160 -o samples/artwork/design.svg
  python toolkit/digitise.py svg samples/artwork/design.svg --fabric cotton --zari "#d4af37" --hoop 270x170 -o samples/output/NAME

The picture must be flat: solid colours from the palette below, gold outlines, plain white background.
- Every pixel is matched to the nearest palette colour (one refinement pass adapts the palette to the picture).
- Colour areas become fills, grown under the gold lines (G-02) but never into the background.
- Gold lines and gold shapes (beak, feet, branch) become zari satin along their centre line (skeleton), each as wide as
  that piece of gold is (its median width, at least ZARI_W), so a thick branch stays thick and an outline stays thin.
  Line ends are lengthened by half their width (a skeleton stops that short), so pieces of a branch meet.
- Gold wider than SATIN_MAX mm, and gold inside a --gold-fill box (a solid gold part such as a beak, marked by the
  digitiser because its width alone does not tell it from a line), becomes a fill in gold blend thread
  (zari fills sew as an open net, A-051).
- Thin dark edges are only boundaries: no stitches of their own.
- Shapes under MIN_AREA mm2 and zari lines under MIN_LINE mm are dropped: too small to sew cleanly.
- Sewing order: ivory, maroon, blue, green, gold fill, zari, so later fills hide earlier travel stitches.
"""
import argparse
import math

import cv2
import numpy as np
from shapely.geometry import LineString, Polygon
from skimage.morphology import skeletonize

PALETTE = {"white": (255, 255, 255), "dark": (60, 42, 17), "gold": (213, 175, 65), "ivory": (241, 230, 204),
           "blue": (34, 94, 163), "green": (52, 135, 57), "maroon": (120, 19, 38)}
THREAD = {"ivory": "#f3ead2", "maroon": "#c2185b",  # magenta stands in for maroon: maroon vanishes on red cloth
           "blue": "#1f5fa8", "green": "#2e8b3a", "goldfill": "#b8860b"}
ZARI = "#d4af37"
FILL_ORDER = ("ivory", "maroon", "blue", "green", "goldfill")
SATIN_MAX, ZARI_W, HW_MIN, MIN_AREA, MIN_LINE, MIN_LOOP, GROW = 7.0, 1.6, 0.5, 2.5, 2.5, 12.0, 0.7   # mm; SATIN_MAX = profile satin max


def classify(img):
    names = list(PALETTE)
    cols = np.array([PALETTE[n] for n in names], np.float32)
    flat = img.reshape(-1, 3).astype(np.float32)
    for _ in range(2):                                                   # nearest colour, then refit means once
        lab = np.argmin(((flat[:, None, :] - cols[None]) ** 2).sum(2), 1)
        cols = np.array([flat[lab == i].mean(0) if (lab == i).any() else cols[i] for i in range(len(names))], np.float32)
    return {n: (lab == i).reshape(img.shape[:2]) for i, n in enumerate(names)}


def polygons(mask, mm, min_area):
    """Mask -> shapely polygons (with holes) in mm, y down."""
    cs, hier = cv2.findContours(mask.astype(np.uint8), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_NONE)
    out = []
    if hier is None:
        return out
    for i, c in enumerate(cs):
        if hier[0][i][3] != -1 or len(c) < 4:
            continue
        holes, j = [], hier[0][i][2]
        while j != -1:
            if len(cs[j]) >= 4 and cv2.contourArea(cs[j]) * mm * mm >= min_area:   # pinholes from soft edges are not holes
                holes.append(cs[j][:, 0, :] * mm)
            j = hier[0][j][0]
        p = Polygon(cs[i][:, 0, :] * mm, holes).buffer(0).simplify(0.08)
        for g in getattr(p, "geoms", [p]):
            if g.area >= min_area:
                out.append(g)
    return out


def skeleton_lines(mask, sk=None):
    """Skeleton (of mask, or given) -> pixel polylines, split at junctions; closed loops kept whole."""
    sk = skeletonize(mask) if sk is None else sk
    ys, xs = np.nonzero(sk)
    pts = set(zip(ys.tolist(), xs.tolist()))
    nb = lambda p: [(p[0] + dy, p[1] + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (dy or dx) and (p[0] + dy, p[1] + dx) in pts]
    ring = ((-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1))
    def crossings(p):                                                     # 0->1 changes round the pixel: 1 end, 2 line, 3+ junction
        on = [(p[0] + dy, p[1] + dx) in pts for dy, dx in ring]
        return sum(1 for i in range(8) if not on[i] and on[(i + 1) % 8])
    nodes = {p for p in pts if crossings(p) != 2}                         # neighbour counts see false junctions at stair corners
    used, lines = set(), []
    for n in nodes:
        for q in nb(n):
            if (n, q) in used:
                continue
            path, prev, cur = [n, q], n, q
            used |= {(n, q), (q, n)}
            while cur not in nodes:
                nxt = [r for r in nb(cur) if r != prev and (cur, r) not in used]
                if not nxt:
                    break
                prev, cur = cur, nxt[0]
                used |= {(prev, cur), (cur, prev)}
                path.append(cur)
            lines.append(path)
    seen = {p for e in used for p in e}
    for p in pts - seen - nodes:                                          # pure loops (no node on them)
        if p in seen:
            continue
        path, prev, cur = [p], None, p
        while True:
            seen.add(cur)
            nxt = [r for r in nb(cur) if r != prev and r not in seen]
            if not nxt:
                break
            prev, cur = cur, nxt[0]
            path.append(cur)
        path.append(p)
        lines.append(path)
    return lines


def smooth(ls, closed, rounds=3):
    """Chaikin corner cutting: rounds off pixel stair-steps so satin edges are not jagged."""
    pts = list(ls.coords)
    for _ in range(rounds):
        if len(pts) < 3:
            break
        out = [] if closed else [pts[0]]
        seg = list(zip(pts, pts[1:]))
        for (x0, y0), (x1, y1) in seg:
            out += [(0.75 * x0 + 0.25 * x1, 0.75 * y0 + 0.25 * y1), (0.25 * x0 + 0.75 * x1, 0.25 * y0 + 0.75 * y1)]
        pts = out + ([out[0]] if closed else [pts[-1]])
    return LineString(pts)


def half_widths(ls, half, mm):
    """Half the gold's width at each point of a centre line, smoothed so the satin edge does not wobble."""
    h, w = half.shape
    hw = np.array([half[min(int(y / mm), h - 1), min(int(x / mm), w - 1)] for x, y in ls.coords])
    hw = np.convolve(np.pad(hw, 3, mode="edge"), np.ones(7) / 7, "valid")
    return np.clip(hw, HW_MIN, SATIN_MAX / 2)


def extend(ls, a, b):
    """Lengthen an open line by a at its start and b at its end, along its direction there."""
    c = np.array(ls.coords)
    step = min(1.0, ls.length / 2)
    q0, q1 = (np.array(ls.interpolate(t).coords[0]) for t in (step, ls.length - step))
    tip = lambda p, q, by: p + (p - q) / (np.linalg.norm(p - q) + 1e-9) * by
    return LineString([tip(c[0], q0, a), *c, tip(c[-1], q1, b)])


def chain(items, key_start, key_end):
    """Greedy nearest-neighbour order so the machine travels little; returns (item, reversed?) pairs."""
    left, out, here = list(items), [], (0.0, 0.0)
    while left:
        best = min(left, key=lambda it: min(math.dist(here, key_start(it)), math.dist(here, key_end(it))))
        rev = math.dist(here, key_end(best)) < math.dist(here, key_start(best))
        out.append((best, rev))
        here = key_start(best) if rev else key_end(best)
        left.remove(best)
    return out


def trace(path, height_mm, fill_boxes=()):
    img = cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2RGB)
    ink = (img < 235).any(2)
    ys, xs = np.nonzero(ink)
    pad = 20
    y0, y1, x0, x1 = max(ys.min() - pad, 0), ys.max() + pad, max(xs.min() - pad, 0), xs.max() + pad
    img = img[y0:y1, x0:x1]
    mm = height_mm / (y1 - y0 - 2 * pad)
    m = classify(img)
    px = lambda v: max(1, int(round(v / mm)))
    disk = lambda r: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    u8 = lambda a: a.astype(np.uint8)

    gold = cv2.morphologyEx(u8(m["gold"]), cv2.MORPH_CLOSE, disk(1)).astype(bool)
    line = gold                                                           # dark edges (e.g. round pearls) are not zari
    thick = cv2.morphologyEx(u8(line), cv2.MORPH_OPEN, disk(px(SATIN_MAX / 2))).astype(bool)
    for bx0, by0, bx1, by1 in fill_boxes:                                 # box in design mm
        box = np.zeros_like(thick)
        box[int(by0 / mm):int(by1 / mm), int(bx0 / mm):int(bx1 / mm)] = True
        thick |= line & box
    half = cv2.distanceTransform(u8(gold), cv2.DIST_L2, 5) * mm          # mm from a gold pixel to the gold's edge
    under = line | m["dark"]                                              # fills may grow only under lines and edges
    fills = {}
    for name in ("ivory", "maroon", "blue", "green"):
        core = cv2.morphologyEx(cv2.morphologyEx(u8(m[name]), cv2.MORPH_OPEN, disk(1)), cv2.MORPH_CLOSE, disk(2))
        grown = cv2.dilate(core, disk(px(GROW))).astype(bool) & (core.astype(bool) | under) & ~thick
        fills[name] = polygons(grown, mm, MIN_AREA)
    gf = cv2.dilate(u8(thick), disk(px(GROW))).astype(bool) & (thick | m["dark"])   # grown under its dark edge
    fills["goldfill"] = polygons(gf, mm, MIN_AREA)

    thin = line & ~cv2.dilate(u8(thick), disk(px(0.3))).astype(bool)
    thin = cv2.morphologyEx(cv2.morphologyEx(u8(thin), cv2.MORPH_CLOSE, disk(2)), cv2.MORPH_OPEN, disk(1)).astype(bool)
    paths = skeleton_lines(thin)
    ends = {}
    for p in paths:
        for q in (p[0], p[-1]):
            ends[q] = ends.get(q, 0) + 1
    zari = []
    for p in paths:
        closed = len(p) > 3 and p[0] == p[-1]
        ls = smooth(LineString([(c * mm, r * mm) for r, c in p]).simplify(0.15), closed)
        spur = not closed and (ends[p[0]] == 1 or ends[p[-1]] == 1)       # a branch with a loose end
        # loops under MIN_LOOP mm (rings round drops, pearls) would bury their dot under 1.6 mm zari; short spurs are noise
        if ls.length >= (MIN_LOOP if closed else 4.0 if spur else MIN_LINE):
            hw = half_widths(ls, half, mm)
            zari.append((ls if closed else extend(ls, hw[0], hw[-1]), max(2 * float(np.median(hw)), ZARI_W)))
    return fills, zari, (x1 - x0) * mm, (y1 - y0) * mm


def svg(fills, zari, W, H):
    d = lambda coords, close: "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in coords) + (" Z" if close else "")
    out = []
    for name in FILL_ORDER:
        for g, _ in chain(fills[name], lambda g: g.centroid.coords[0], lambda g: g.centroid.coords[0]):
            rings = [g.exterior, *g.interiors]
            out.append(f'<path d="{" ".join(d(r.coords, True) for r in rings)}" style="fill:{THREAD[name]};stroke:none;fill-rule:evenodd"/>')
    order = chain(zari, lambda z: z[0].coords[0], lambda z: z[0].coords[-1])
    for i, ((l, width), rev) in enumerate(order):
        cs = np.array(l.coords)[::-1] if rev else np.array(l.coords)
        nxt = order[i + 1] if i + 1 < len(order) else None
        joined = nxt and math.dist(cs[-1], (nxt[0][0].coords[-1] if nxt[1] else nxt[0][0].coords[0])) < 0.6
        mark = ' inkstitch:trim_after="False"' if joined else ""                 # touching zari runs on without a cut
        # shortcut: one width per line (its median), so tips do not taper; two-rail satins fanned out at every bend
        out.append(f'<path d="{d(cs, False)}" style="fill:none;stroke:{ZARI};stroke-width:{width:.2f}"{mark}/>')
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- Traced by toolkit/trace_art.py. Canvas centre = DST origin. -->\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkstitch="http://inkstitch.org/namespace" '
            f'width="{W:.1f}mm" height="{H:.1f}mm" viewBox="0 0 {W:.2f} {H:.2f}">\n' + "\n".join("  " + e for e in out) + "\n</svg>\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--height", type=float, required=True, help="height of the design in mm")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--gold-fill", action="append", default=[], metavar="X0,Y0,X1,Y1",
                    help="box in design mm whose gold is a solid part (e.g. a beak): sewn as gold fill, not zari lines")
    a = ap.parse_args(argv)
    fills, zari, W, H = trace(a.image, a.height, [tuple(map(float, b.split(","))) for b in a.gold_fill])
    open(a.out, "w").write(svg(fills, zari, W, H))
    print(f"{W:.0f} x {H:.0f} mm; fills: " + ", ".join(f"{k} {len(v)}" for k, v in fills.items()) + f"; zari lines {len(zari)}")


if __name__ == "__main__":
    main()
