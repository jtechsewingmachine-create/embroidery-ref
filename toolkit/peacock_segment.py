"""P-05: segment 1 of the reference-1 bridal back (A-070): one large peacock, about 11 x 11 cm, as rich as flat thread and
zari allow. Our own drawing in the style of the reference, not a copy.

  python toolkit/peacock_segment.py -o samples/artwork/pilot_p05_peacock.svg
  python toolkit/digitise.py svg samples/artwork/pilot_p05_peacock.svg --fabric cotton --zari "#d4af37" --hoop 270x170 -o samples/output/P05PEACK

Peacock facing left: blue head with ivory eye, zari beak and crest with ivory tips, blue S-neck with a green stripe
flowing into a blue chest, ivory body with a zari-scaled wing, and a three-row fan of feathers (green body, blue ring,
ivory centre, zari outline) tucked behind the body and behind each other.
Motifs are listed front to back and each is cut where the ones in front cover it, so no fill is stacked on another;
fills meet under a zari satin edge (G-02); zari running only on bare fabric (A-062); zari trimmed after each shape (A-069).
Drawn in mm with y up; flipped to SVG (y down) on output.
"""
import argparse
import math

from shapely.geometry import LineString, Point, Polygon

IVORY, BLUE, GREEN, ZARI = "#f3ead2", "#1f5fa8", "#2e8b3a", "#d4af37"
ORDER = (IVORY, BLUE, GREEN, ZARI)


def ellipse(cx, cy, rx, ry, rot=0.0, n=72):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + rx * math.cos(t) * c - ry * math.sin(t) * s, cy + rx * math.cos(t) * s + ry * math.sin(t) * c)
            for t in (2 * math.pi * i / n for i in range(n))]


def bezier(p0, p1, p2, p3, n=40):
    return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * e
                  for a, b, c, e in zip(p0, p1, p2, p3)) for t in (i / n for i in range(n + 1))]


def teardrop(cx, cy, r, length, ang, n=64):
    """Round end centred (cx, cy) with radius r; tip `length` away, pointing back along ang + pi."""
    c, s = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = math.cos(t), math.sin(t) * math.sin(t / 2) ** 1.2          # tip at x = 1
        lx, ly = r - (length + r) * (1 + x) / 2, r / 0.7 * y
        pts.append((cx + lx * c - ly * s, cy + lx * s + ly * c))
    return pts


def neck_band(n=40):
    """Tapering S band from inside the chest up to the head: (outline, centre stripe)."""
    centre = bezier((-9.0, 3.0), (-23.0, 15.0), (-11.0, 26.0), (-19.5, 37.0), n)
    left, right = [], []
    for i, (x, y) in enumerate(centre):
        j0, j1 = max(i - 1, 0), min(i + 1, n)
        dx, dy = centre[j1][0] - centre[j0][0], centre[j1][1] - centre[j0][1]
        L = math.hypot(dx, dy)
        w = 5.0 - 2.4 * i / n                                             # half width 5.0 -> 2.6 mm
        left.append((x - dy / L * w, y + dx / L * w))
        right.append((x + dy / L * w, y - dx / L * w))
    return Polygon(left + right[::-1]), LineString(centre[8:-5])


def feather(cx, cy, r, ln, ang):
    out = Polygon(teardrop(cx, cy, r, ln, ang))
    eye = Point(cx, cy)
    return dict(shape=out.buffer(0.8),
                fills=[(GREEN, out.difference(eye.buffer(3.6, 32))), (BLUE, eye.buffer(4.0, 32).difference(eye.buffer(1.5, 32))),
                       (IVORY, eye.buffer(1.9, 32))],
                satins=[(ZARI, eye.buffer(4.0, 32).exterior, 1.5), (ZARI, out.exterior, 1.6)], runs=[])


def motifs():
    """Front to back."""
    out = []
    head = Polygon(ellipse(-21.0, 40.0, 5.2, 4.0, 0.15))
    eye, beak = Point(-23.0, 41.2), LineString([(-25.8, 40.2), (-30.0, 39.2)])
    crest_f, crest_r, hx, hy = [], [], -20.5, 44.2
    for tip in ((-25.0, 50.5), (-20.5, 52.0), (-16.0, 50.0)):
        crest_f.append((IVORY, Point(*tip).buffer(1.5, 24)))
        k = 1 - 1.5 / math.hypot(tip[0] - hx, tip[1] - hy)               # stalk stops at the tip's edge
        crest_r.append((ZARI, LineString([(hx, hy), (hx + (tip[0] - hx) * k, hy + (tip[1] - hy) * k)])))
    out.append(dict(shape=head.buffer(0.8).union(beak.buffer(0.8)),
                    fills=[(BLUE, head.difference(eye.buffer(1.2, 24))), (IVORY, eye.buffer(1.6, 24))] + crest_f,
                    satins=[(ZARI, head.exterior, 1.5), (ZARI, beak, 1.6)], runs=crest_r))

    body = Polygon(ellipse(0.0, 0.0, 22.0, 14.5, -0.3))
    wing = Polygon(ellipse(5.0, 0.0, 13.0, 8.5, -0.3))
    chest = Polygon(ellipse(-16.0, 6.0, 10.0, 12.0, 0.5)).intersection(body)
    clear = Polygon(ellipse(5.0, 0.0, 11.2, 6.7, -0.3))                  # scales stay 1.8 mm inside the wing edge
    c, s = math.cos(-0.3), math.sin(-0.3)
    scales = []
    for row in range(-4, 5):
        pts = [(5.0 + u * c - v * s, u * s + v * c) for u, v in
               ((i * 0.25, row * 2.6 + 1.0 * abs(math.sin(math.pi * i * 0.25 / 3.5))) for i in range(-60, 61))]
        scales.append((ZARI, LineString(pts).intersection(clear)))     # 3.5 mm scallops on bare fabric
    out.append(dict(shape=body.buffer(0.9),
                    fills=[(BLUE, chest.difference(wing)), (IVORY, body.difference(chest).difference(wing.buffer(-0.75)))],
                    satins=[(ZARI, body.exterior, 1.8), (ZARI, wing.exterior, 1.5),
                            (ZARI, chest.exterior.intersection(body.buffer(-0.9)), 1.5)],
                    runs=scales))

    neck, stripe = neck_band()
    out.append(dict(shape=neck.buffer(0.75), fills=[(BLUE, neck)],
                    satins=[(GREEN, stripe, 1.8), (ZARI, neck.exterior, 1.5)], runs=[]))

    base = (11.0, -3.0)                                                   # tail fans from under the rump
    rows = ((24.0, (-12, -42, -72, -102), 5.6, 12.0), (40.0, (3, -24, -51, -78, -105), 6.6, 15.0),
            (56.0, (13, -10, -33, -56, -79, -102), 7.6, 18.0))
    for radius, angles, r, ln in rows:
        for a in angles:
            ang = math.radians(a)
            out.append(feather(base[0] + radius * math.cos(ang), base[1] + radius * math.sin(ang), r, ln, ang))
    return out


def design():
    els, front = [], Polygon()
    for m in motifs():
        els += [(c, g.difference(front), None) for c, g in m["fills"]]
        els += [(c, g.difference(front.buffer(w / 2 + 0.3)), w) for c, g, w in m["satins"]]
        els += [(c, g.difference(front.buffer(0.8)), 0.4) for c, g in m["runs"]]
        front = front.union(m["shape"])
    return els


def parts(g, kind):
    geoms = getattr(g, "geoms", [g])
    if kind == "fill":
        return [p for p in geoms if p.geom_type == "Polygon" and p.area > 3.0]
    return [l for l in geoms if l.geom_type in ("LineString", "LinearRing") and l.length > 2.5]


def to_svg(els):
    d = lambda coords, close: "M " + " L ".join(f"{x:.2f},{-y:.2f}" for x, y in coords) + (" Z" if close else "")
    out, boxes = [], []
    for colour in ORDER:
        mine = []
        for c, g, w in els:
            if c != colour or g.is_empty:
                continue
            for p in parts(g, "fill" if w is None else "line"):
                boxes.append(p.bounds)
                if w is None:
                    path = " ".join(d(r.coords, True) for r in [p.exterior, *p.interiors])
                    mine.append((p.bounds[0], f'<path d="{path}" style="fill:{c};stroke:none;fill-rule:evenodd"/>'))
                else:
                    closed = p.is_ring
                    coords = list(p.coords)[:-1] if closed else list(p.coords)
                    mine.append((p.bounds[0], f'<path d="{d(coords, closed)}" style="fill:none;stroke:{c};stroke-width:{w}"/>'))
        out += [e for _, e in sorted(mine)]
    m = 4.0
    x0, y0 = min(b[0] for b in boxes) - m, min(b[1] for b in boxes) - m
    x1, y1 = max(b[2] for b in boxes) + m, max(b[3] for b in boxes) + m
    W, H = x1 - x0, y1 - y0
    return (f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- P-05 peacock (segment 1 of reference 1), drawn by toolkit/peacock_segment.py. '
            f'Canvas centre = DST origin. -->\n<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}mm" height="{H:.1f}mm" '
            f'viewBox="{x0:.2f} {-y1:.2f} {W:.2f} {H:.2f}">\n' + "\n".join("  " + e for e in out) + "\n</svg>\n"), W, H


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    svg, W, H = to_svg(design())
    open(a.out, "w").write(svg)
    print(f"peacock {W - 8:.0f} x {H - 8:.0f} mm")


if __name__ == "__main__":
    main()
