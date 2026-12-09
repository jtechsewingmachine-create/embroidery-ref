"""Draw an original U back-neck border (P-02) as an SVG for digitise.py, sized to a customer's neck.

  python toolkit/backneck.py --width 170 --depth 140 -o samples/artwork/pilot_p02_backneck.svg
  python toolkit/digitise.py svg samples/artwork/pilot_p02_backneck.svg --fabric cotton --zari "#d4af37" --hoop 270x170 -o samples/output/P02BNECK

Coordinates in mm, y down. The shoulder seam line is y=0 and the finished U neckline has the given width at the
shoulder line and the given depth on the centre-back line. The border sits outside the neckline:
zari satin edge, a green vine with leaves through alternating paisleys and flowers, a zari wave, a maroon satin edge.
The canvas centre (= DST origin, where the needle starts) is the design's centre, printed on stdout for marking.
Rules used: fills run about 1 mm under their outline (G-02), leaves start on their stem (P-01), satins 1.5-7 mm,
zari only as running and satin (A-051).
"""
import argparse
import math

GAP, BAND, TOP = 6.0, 30.0, 10.0          # neckline to border; border width; border ends this far below the shoulder line
MID = GAP + 13.0                          # motif centre line, midway between the inner satin (to 8.4) and the zari wave (from 29.5)
GREEN, MAROON, PINK, ORANGE, ZARI = "#2e8b3a", "#8b1a3a", "#e8579a", "#ff8c1a", "#d4af37"


class U:
    """U neckline: straight sides from the shoulder line down to a half circle."""
    def __init__(self, width, depth):
        self.a = width / 2
        self.cy = depth - self.a          # half-circle centre
        if self.cy < TOP:
            raise SystemExit(f"depth {depth} must be at least half the width + {TOP} mm")

    def length(self, off):                # one side, bottom centre to the top end, at offset off
        return (self.a + off) * math.pi / 2 + self.cy - TOP

    def frame(self, s, off):
        """Point, tangent (towards the right top end) and outward normal at arc length s (right side) on offset off."""
        r, side = self.a + off, 1 if s >= 0 else -1
        s = abs(s)
        if s <= r * math.pi / 2:
            t = s / r
            p, tan, nor = (r * math.sin(t), self.cy + r * math.cos(t)), (math.cos(t), -math.sin(t)), (math.sin(t), math.cos(t))
        else:
            p, tan, nor = (r, self.cy - (s - r * math.pi / 2)), (0.0, -1.0), (1.0, 0.0)
        m = lambda v: (side * v[0], v[1])  # left side is the mirror image
        return m(p), m(tan), m(nor)

    def at(self, s, off, lx=0.0, ly=0.0):
        """Global point for local (lx along the tangent, ly along the normal) at s on the motif line + off."""
        (px, py), (tx, ty), (nx, ny) = self.frame(s, off)
        return px + lx * tx + ly * nx, py + lx * ty + ly * ny


def d(points, close=False):
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in points) + (" Z" if close else "")


def path(points, colour, width=None, close=False):
    style = f"fill:{colour};stroke:none" if width is None else f"fill:none;stroke:{colour};stroke-width:{width}"
    return f'  <path d="{d(points, close)}" style="{style}"/>'


def place(u, s, local):
    """Map local motif points (x along the band, y outward) to the design at motif-line arc length s."""
    return [u.at(s, MID, x, y) for x, y in local]  # frame() mirrors the left side, so both halves match


def paisley(scale=1.0):
    # teardrop with its tip along +x, curled outward (+y): about 17 x 12 mm; scale shrinks it about the body centre
    pts = []
    for i in range(96):
        t = 2 * math.pi * i / 96
        x = math.cos(t)
        y = math.sin(t) * math.sin(t / 2) ** 0.7
        px, py = 8.5 * x, 6.0 * y + 3.5 * (x + 1) ** 3 / 8 - 1.5
        pts.append((-2.5 + scale * (px + 2.5), scale * py))
    return pts


def ellipse(cx, cy, rx, ry, rot, n=36):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + rx * math.cos(2 * math.pi * i / n) * c - ry * math.sin(2 * math.pi * i / n) * s,
             cy + rx * math.cos(2 * math.pi * i / n) * s + ry * math.sin(2 * math.pi * i / n) * c) for i in range(n)]


def leaf(angle, length=5.5, width=2.8):
    # almond from (0,0) on the vine, pointing at angle (radians, 0 = along the band, pi/2 = outward)
    pts = [(length * (i / 20), width / 2 * math.sin(math.pi * i / 20)) for i in range(21)]
    pts += [(x, -y) for x, y in reversed(pts[1:-1])]
    c, s = math.cos(angle), math.sin(angle)
    return [(x * c - y * s, x * s + y * c) for x, y in pts]


def design(width, depth):
    u = U(width, depth)
    L = u.length(MID)
    pitch = (L - 12) / 7                  # flower at the centre, then paisley/flower alternating, 7 per side
    motifs = [k * pitch for k in range(-7, 8)]
    vine_amp = 2.5
    vine = lambda s: vine_amp * math.sin(math.pi * abs(s) / pitch)  # abs: mirror-symmetric; the kink at 0 is under the centre flower

    groups = {c: [] for c in ("vine", "leaf", "pfill", "outer", "petal", "centre", "poutline", "zari")}
    end = L - 2
    groups["vine"].append(path([u.at(s, MID, 0, vine(s)) for s in frange(-end, end, 0.5)], GREEN, 1.6))
    for k in range(-7, 7):
        sm = (k + 0.5) * pitch
        side = 1 if vine(sm) > 0 else -1
        for ang in (side * math.radians(55), side * math.radians(55) + math.pi):  # one leaf each side, a V across the vine
            pts = [(x, y + vine(sm)) for x, y in leaf(ang)]
            groups["leaf"].append(path(place(u, sm, pts), GREEN, close=True))
    for k, s in zip(range(-7, 8), motifs):
        if abs(k) % 2:                    # centre and even places: flower; odd: paisley
            body = place(u, s, paisley())
            groups["pfill"].append(path(body, MAROON, close=True))
            groups["poutline"].append(path(body, GREEN, 1.0, close=True))
            groups["zari"].append(path(place(u, s, paisley(0.55)[10:86]), ZARI, 0.4))
        else:
            for i in range(5):
                a = math.pi / 2 + 2 * math.pi * i / 5
                groups["petal"].append(path(place(u, s, ellipse(4.8 * math.cos(a), 4.8 * math.sin(a), 3.6, 2.4, a)), PINK, close=True))
            groups["centre"].append(path(place(u, s, ellipse(0, 0, 2.6, 2.6, 0)), ORANGE, close=True))
            groups["zari"].append(path(place(u, s, ellipse(0, 0, 2.9, 2.9, 0)) + place(u, s, [(2.9, 0)]), ZARI, 0.4))
    # edges: zari satin inside, maroon satin outside, zari wave between motifs and the outer edge
    edge = lambda off, w: path([u.frame(s, off)[0] for s in frange(-u.length(off), u.length(off), 0.5)], *w)
    groups["zari"].insert(0, edge(GAP + 1.2, (ZARI, 2.4)))
    Lw = u.length(GAP + 24.5)
    wave = [u.frame(s, GAP + 24.5 + 1.0 * math.sin(2 * math.pi * s / 12))[0] for s in frange(-Lw - 2, Lw + 2, 0.5)]
    groups["zari"].append(path([p for p in wave if p[1] >= TOP], ZARI, 0.4))  # cut at the same line as the edges
    groups["outer"].append(edge(GAP + BAND - 1.25, (MAROON, 2.5)))

    # sewing order: vine and leaves, paisley fills and outer edge, petals, centres, paisley outlines, zari
    order = ["vine", "leaf", "pfill", "outer", "petal", "centre", "poutline", "zari"]
    body = "\n".join(e for g in order for e in sorted(groups[g], key=first_x))
    W, H = 2 * (u.a + GAP + BAND) + 28, 170.0
    cy = (TOP + u.cy + u.a + GAP + BAND) / 2
    return body, W, H, cy


def frange(a, b, step):
    n = max(1, round((b - a) / step))
    return [a + (b - a) * i / n for i in range(n + 1)]


def first_x(el):
    return float(el.split('d="M ')[1].split(",")[0])


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=float, default=170, help="finished neckline width at the shoulder line, mm")
    ap.add_argument("--depth", type=float, default=140, help="finished back-neck depth on the centre line, mm")
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    body, W, H, cy = design(a.width, a.depth)
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n'
           f'<!-- P-02 back-neck border, drawn for this project by toolkit/backneck.py: U neck {a.width:g} wide x {a.depth:g} deep (mm). '
           f'Shoulder line y=0; canvas centre = design centre = DST origin. -->\n'
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}mm" height="{H:.1f}mm" viewBox="{-W/2:.2f} {cy-H/2:.2f} {W:.2f} {H:.2f}">\n'
           f"{body}\n</svg>\n")
    open(a.out, "w").write(svg)
    print(f"design centre (needle start): on the centre-back line, {cy:.1f} mm below the shoulder line "
          f"({a.depth - cy:.1f} mm above the neckline's lowest point)")


if __name__ == "__main__":
    main()
