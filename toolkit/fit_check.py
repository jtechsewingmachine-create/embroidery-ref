"""Size-and-fit check (redraw workflow step 1, A-075): mark every place in a flat artwork picture too fine to sew.

  python toolkit/fit_check.py samples/reference/p06_chatgpt_peacock.png --height 150 -o samples/fit/p07 \
      [--zoom NAME:X0,Y0,X1,Y1 ...]

Picture rules as trace_art.py: flat palette colours, gold lines with thin dark edges, white background.
At the given design height it measures, in mm:
- gold lines along their centre line: the gold alone and the line as seen (gold + its dark edges). The plan is one
  zari satin per line in place of gold + edges, at the line's own width but at least SEW_W, so a line is "matched"
  when its as-seen width is at least SATIN_MIN, "bolder" (the satin will look heavier than the picture) when under it
- dark lines away from gold (dot rings, eye, veins): one thread wide, running stitch at most
- dots (round colour shapes under DOT_MAX: pearls, drops, eyes): size as sewn = the shape with its dark ring, minus
  what the widened gold covers; under DOT_MIN is too small; dots closer than GAP_MIN edge to edge merge when sewn
- colour areas, and white slits inside the design, left after every gold line is widened to SEW_W: parts narrower
  than GAP_MIN and at least SLIVER_LEN long cannot be filled (shorter ones are corners where lines meet)
Writes <out>_marked.png (whole design), <out>_zoom_<name>.jpg (3x crops) and <out>.json (all numbers).
"""
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from skimage.measure import label, regionprops
from skimage.morphology import skeletonize

sys.path.insert(0, str(Path(__file__).parent))
from trace_art import classify  # noqa: E402

PROFILE = json.loads((Path(__file__).parent / "profile.json").read_text())
SATIN_MIN = PROFILE["satin"]["min_width_mm"]            # 1.5, S-03
SEW_W, DOT_MIN, DOT_MAX, GAP_MIN = 1.6, 2.5, 5.0, 1.0   # mm; workflow step 1 limits (CLAUDE.md, A-075)
COLOURS = ("ivory", "blue", "green", "maroon")
SLIVER_LEN = 2.0   # mm
# BGR marks
RED, ORANGE, GREEN, PURPLE, MAGENTA, YELLOW = (0, 0, 230), (0, 140, 255), (0, 170, 0), (160, 0, 120), \
    (255, 0, 255), (0, 200, 255)


def sewn_gold(gold, lines, dg, mm):
    """Where gold thread will lie once every gold line is a satin at least SEW_W wide."""
    sew = np.zeros_like(gold)
    for y, x in zip(*np.nonzero(lines)):
        cv2.circle(sew, (int(x), int(y)), max(1, round(max(SEW_W, dg[y, x]) / 2 / mm)), 1, -1)
    return (sew > 0) | (gold > 0)


def measure(img, height_mm):
    m = classify(img)
    ink = ~m["white"]
    ys = np.nonzero(ink.any(1))[0]
    mm = height_mm / (ys[-1] - ys[0] + 1)
    k = np.ones((3, 3), np.uint8)                       # bridge 1-px antialias specks inside lines
    gold = cv2.morphologyEx(m["gold"].astype(np.uint8), cv2.MORPH_CLOSE, k)
    dark = m["dark"].astype(np.uint8)
    line = cv2.morphologyEx(gold | dark, cv2.MORPH_CLOSE, k)
    dg = cv2.distanceTransform(gold, cv2.DIST_L2, 5) * 2 * mm      # local width at the centre line
    dl = cv2.distanceTransform(line, cv2.DIST_L2, 5) * 2 * mm
    sk = skeletonize(gold > 0) & (dg > 0.3)
    lines = sk
    gold_pts = {"matched": lines & (dl >= SATIN_MIN), "bolder": lines & (dl < SATIN_MIN)}

    # dark lines away from gold: one thread wide
    near_gold = cv2.dilate(gold, np.ones((3, 3), np.uint8), iterations=max(2, round(0.6 / mm))) > 0
    dsk = skeletonize(dark > 0) & ~near_gold
    dark_w = cv2.distanceTransform(dark, cv2.DIST_L2, 5)[dsk] * 2 * mm

    ring = float(np.median(dark_w)) if len(dark_w) else 0.0
    sew = sewn_gold(gold, lines, dg, mm)
    # dots: small round colour shapes (pearls, drops, eyes, centres); sewn size = the shape with its dark ring,
    # minus what the widened gold covers
    dots, grow = [], np.ones((3, 3), np.uint8)
    for col in COLOURS:
        for r in regionprops(label(m[col], connectivity=2)):
            d = 2 * np.sqrt(r.area / np.pi) * mm
            circ = 4 * np.pi * r.area / (r.perimeter ** 2 + 1e-9)
            if d < 0.6 or d >= DOT_MAX or not (circ >= 0.85 or (circ >= 0.8 and d < DOT_MIN)):
                continue                                 # specks, or shapes (scales, petals, pockets) not dots
            y0, x0, y1, x1 = r.bbox
            pad = round(ring / mm) + 2
            win = np.zeros((y1 - y0 + 2 * pad, x1 - x0 + 2 * pad), np.uint8)
            win[pad:-pad, pad:-pad] = r.image
            win = cv2.dilate(win, grow, iterations=pad - 2) > 0
            sw = sew[max(y0 - pad, 0):y1 + pad, max(x0 - pad, 0):x1 + pad]
            win = win[max(0, pad - y0):, max(0, pad - x0):][:sw.shape[0], :sw.shape[1]]
            d_sewn = 2 * np.sqrt((win & ~sw).sum() / np.pi) * mm
            y, x = r.centroid
            dots.append({"colour": col, "x": int(x), "y": int(y), "d_fill": round(d, 2),
                         "d_sewn": round(float(d_sewn), 2), "round": round(circ, 2)})
    for a in dots:                                       # nearest dot, edge to edge, at sewn size
        g = [(np.hypot(a["x"] - b["x"], a["y"] - b["y"]) * mm - (a["d_sewn"] + b["d_sewn"]) / 2, b)
             for b in dots if b is not a]
        gap, b = min(g, key=lambda t: t[0]) if g else (None, None)
        a["gap"] = None if gap is None else round(float(gap), 2)
        a["next"] = None if b is None else [b["x"], b["y"]]

    # colour areas left after the gold lines become SEW_W satins
    disc = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (round(GAP_MIN / mm) | 1,) * 2)
    thin = np.zeros(gold.shape, bool)
    outside = label(m["white"], connectivity=1)
    edge = set(np.unique(np.concatenate([outside[0], outside[-1], outside[:, 0], outside[:, -1]])))
    inner_white = m["white"] & ~np.isin(outside, list(edge))
    for col in COLOURS + ("inner_white",):
        left = ((inner_white if col == "inner_white" else m[col]) & ~sew).astype(np.uint8)
        thin |= (left > 0) & (cv2.morphologyEx(left, cv2.MORPH_OPEN, disc) == 0)
    thin = cv2.morphologyEx(thin.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0  # drop specks
    slivers = [r for r in regionprops(label(thin)) if r.axis_major_length * mm >= SLIVER_LEN]
    thin = np.isin(label(thin), [r.label for r in slivers])
    return dict(mm=mm, m=m, gold_pts=gold_pts, dg=dg, dl=dl, dsk=dsk, dark_w=dark_w, ring=ring, dots=dots,
                slivers=slivers, thin=thin)


def report(r, height_mm):
    def pct(a):
        return [round(float(v), 2) for v in np.percentile(a, [10, 50, 90])] if len(a) else []
    gp, mm = r["gold_pts"], r["mm"]
    lines = gp["matched"] | gp["bolder"]
    small = [d for d in r["dots"] if d["d_sewn"] < DOT_MIN]
    return {
        "height_mm": height_mm, "mm_per_px": round(mm, 4),
        "limits_mm": {"satin_min": SATIN_MIN, "zari_satin_planned": SEW_W,
                      "dot_min": DOT_MIN, "gap_min": GAP_MIN},
        "gold_line_core_mm_p10_p50_p90": pct(r["dg"][lines]),
        "gold_line_seen_mm_p10_p50_p90": pct(r["dl"][lines]),
        "gold_line_length_mm": {k: round(float(v.sum() * mm)) for k, v in gp.items()},
        "gold_bolder_by_mm_p50_p90": [round(float(v), 2) for v in np.percentile(
            np.maximum(SEW_W, r["dg"][gp["bolder"]]) - r["dl"][gp["bolder"]], [50, 90])] if gp["bolder"].any() else [],
        "dark_only_lines": {"width_mm_p10_p50_p90": pct(r["dark_w"]), "length_mm": round(float(r["dsk"].sum() * mm))},
        "dots": {"count": len(r["dots"]), "under_min": len(small),
                 "by_colour": {c: {"count": len(v), "d_sewn_mm_min_max": [min(v), max(v)] if v else []}
                               for c in COLOURS for v in [[d["d_sewn"] for d in r["dots"] if d["colour"] == c]]},
                 "gap_under_min": sum(1 for d in r["dots"] if d["gap"] is not None and d["gap"] < GAP_MIN)},
        "thin_colour_areas": {"count": len(r["slivers"]),
                              "area_mm2": round(sum(s.area for s in r["slivers"]) * mm * mm, 1)},
        "dot_list": r["dots"],
    }


def draw(img, r):
    out = cv2.addWeighted(cv2.cvtColor(cv2.cvtColor(img, cv2.COLOR_RGB2GRAY), cv2.COLOR_GRAY2BGR), 0.35,
                          np.full(img.shape, 255, np.uint8), 0.65, 0)
    mm = r["mm"]
    out[r["thin"]] = MAGENTA
    t = max(2, round(0.25 / mm))
    for key, col in (("matched", GREEN), ("bolder", ORANGE)):
        pts = cv2.dilate(r["gold_pts"][key].astype(np.uint8), np.ones((t, t), np.uint8)) > 0
        out[pts] = col
    out[cv2.dilate(r["dsk"].astype(np.uint8), np.ones((t, t), np.uint8)) > 0] = PURPLE
    for d in r["dots"]:
        bad = d["d_sewn"] < DOT_MIN
        rad = round(max(d["d_sewn"], d["d_fill"]) / 2 / mm) + t + 2
        cv2.circle(out, (d["x"], d["y"]), rad, RED if bad else GREEN, t, cv2.LINE_AA)
        if d["gap"] is not None and d["gap"] < GAP_MIN:
            cv2.line(out, (d["x"], d["y"]), tuple(d["next"]), YELLOW, 2 * t, cv2.LINE_AA)
    return out


def legend(width, mm, height_mm):
    rows = [(GREEN, "gold line: as seen (gold + brown edges) >= 1.5 mm -> one zari satin, same weight as now"),
            (ORANGE, "gold line: as seen < 1.5 mm -> 1.6 mm satin will look bolder than the picture"),
            (PURPLE, "brown line with no gold, about 0.35 mm -> drop, or 1 running stitch"),
            (RED, "dot under 2.5 mm as sewn (red circle; green = OK) -> too small to sew round"),
            (YELLOW, "link: dots under 1 mm apart (as sewn) -> they merge into one blob"),
            (MAGENTA, "colour or white strip under 1 mm wide after gold lines go to 1.6 mm -> cannot fill")]
    h = 34 * len(rows) + 50
    leg = np.full((h, width, 3), 255, np.uint8)
    cv2.putText(leg, "Fit check at %g mm tall (%.3f mm per pixel)" % (height_mm, mm), (16, 32),
                cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 2, cv2.LINE_AA)
    for i, (c, s) in enumerate(rows):
        y = 60 + 34 * i
        cv2.rectangle(leg, (16, y), (46, y + 22), c, -1)
        cv2.putText(leg, s, (58, y + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2, cv2.LINE_AA)
    return leg


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("image")
    ap.add_argument("--height", type=float, required=True, help="final design height in mm")
    ap.add_argument("-o", "--out", required=True, help="output path prefix")
    ap.add_argument("--zoom", action="append", default=[], metavar="NAME:X0,Y0,X1,Y1", help="pixel box to enlarge 3x")
    a = ap.parse_args(argv)
    img = cv2.cvtColor(cv2.imread(a.image), cv2.COLOR_BGR2RGB)
    r = measure(img, a.height)
    rep = report(r, a.height)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    marked = draw(img, r)
    cv2.imwrite(a.out + "_marked.png", np.vstack([marked, legend(marked.shape[1], r["mm"], a.height)]))
    orig = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    for z in a.zoom:
        name, box = z.split(":")
        x0, y0, x1, y1 = map(int, box.split(","))
        pair = np.hstack([orig[y0:y1, x0:x1], np.full((y1 - y0, 6, 3), 255, np.uint8), marked[y0:y1, x0:x1]])
        cv2.imwrite("%s_zoom_%s.jpg" % (a.out, name), cv2.resize(pair, None, fx=3, fy=3, interpolation=cv2.INTER_NEAREST),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
    Path(a.out + ".json").write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: v for k, v in rep.items() if k != "dot_list"}, indent=1))


if __name__ == "__main__":
    main()
