"""Draw an original paisley butta (P-03 small motif) as an SVG for digitise.py.

  python toolkit/butta.py -o samples/artwork/pilot_p03_butta.svg [--scale 1.0]
  python toolkit/digitise.py svg samples/artwork/pilot_p03_butta.svg --fabric cotton --zari "#d4af37" --hoop 270x170 -o samples/output/P03BUTTA

About 45 x 60 mm at scale 1. Uses the P-02 rules (A-062): hooked paisley with a zari satin outline (no bean, no zari
over fills), fill running 1 mm under the outline (G-02), a flower in a window cut out of the fill (no fill over fill),
leaves 10 mm long in a colour that differs from the body, starting on their stem (A-059).
"""
import argparse
import math

GREEN, MAROON, PINK, ORANGE, ZARI = "#2e8b3a", "#8b1a3a", "#e8579a", "#ff8c1a", "#d4af37"


def paisley(R=12.0, L=40.0, turn=3.5, tip=2.0, n=160):
    """Closed outline: a spine that starts at the body centre heading up and curls (turn radians), offset by a width
    that shrinks from R to tip, with round caps. Curl radius stays larger than the width, so the outline never crosses."""
    k = turn / L ** 2
    spine, x, y, ds = [], 0.0, 0.0, L / n
    for i in range(n + 1):
        s = i * ds
        phi = -math.pi / 2 + k * s * s          # y is down in SVG: start heading up, turn clockwise
        spine.append((x, y, phi, R * (1 - s / L) ** 0.8 + tip))
        x, y = x + ds * math.cos(phi), y + ds * math.sin(phi)
    left = [(x + w * math.cos(p - math.pi / 2), y + w * math.sin(p - math.pi / 2)) for x, y, p, w in spine]
    right = [(x + w * math.cos(p + math.pi / 2), y + w * math.sin(p + math.pi / 2)) for x, y, p, w in spine]
    xe, ye, pe, we = spine[-1]
    tipcap = [(xe + we * math.cos(pe - math.pi / 2 + a), ye + we * math.sin(pe - math.pi / 2 + a))
              for a in (math.pi * j / 12 for j in range(1, 12))]
    body = [((R + tip) * math.cos(a), (R + tip) * math.sin(a)) for a in (math.pi * j / 24 for j in range(1, 24))]  # lower half circle
    return left + tipcap + right[::-1] + body


def circle(cx, cy, r, n=48):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def ellipse(cx, cy, rx, ry, rot, n=36):
    c, s = math.cos(rot), math.sin(rot)
    return [(cx + rx * math.cos(t) * c - ry * math.sin(t) * s, cy + rx * math.cos(t) * s + ry * math.sin(t) * c)
            for t in (2 * math.pi * i / n for i in range(n))]


def leaf(x0, y0, angle, length=10.0, width=4.5):
    pts = [(length * i / 24, width / 2 * math.sin(math.pi * i / 24)) for i in range(25)]
    pts += [(x, -y) for x, y in reversed(pts[1:-1])]
    c, s = math.cos(angle), math.sin(angle)
    return [(x0 + x * c - y * s, y0 + x * s + y * c) for x, y in pts]


def d(pts, close=True):
    return "M " + " L ".join(f"{x:.2f},{y:.2f}" for x, y in pts) + (" Z" if close else "")


def design(scale):
    W = 8.7                                   # flower window radius = centre line of its zari ring
    out = paisley()
    stem = [(0, 12.0), (0, 23.0)]             # starts 2 mm inside the body, under the fill and outline
    leaves = [leaf(0, 20.0, math.radians(a)) for a in (-155, -25)]  # up and out, from the stem
    petals = [ellipse(4.6 * math.cos(a), 4.6 * math.sin(a), 3.6, 2.2, a) for a in (2 * math.pi * i / 6 - math.pi / 2 for i in range(6))]
    els = [
        f'<path d="{d(stem, False)}" style="fill:none;stroke:{GREEN};stroke-width:1.8"/>',
        *[f'<path d="{d(p)}" style="fill:{GREEN};stroke:none"/>' for p in leaves],
        f'<path d="{d(out)} {d(circle(0, 0, W)[::-1])}" style="fill:{MAROON};stroke:none;fill-rule:evenodd"/>',
        *[f'<path d="{d(p)}" style="fill:{PINK};stroke:none"/>' for p in petals],
        f'<path d="{d(circle(0, 0, 2.6))}" style="fill:{ORANGE};stroke:none"/>',
        f'<path d="{d(circle(0, 0, W))}" style="fill:none;stroke:{ZARI};stroke-width:2" inkstitch:trim_after="True"/>',  # no zari hop across the fill
        f'<path d="{d(out)}" style="fill:none;stroke:{ZARI};stroke-width:2"/>',
    ]
    xs = [x for x, _ in out] + [x for p in leaves for x, _ in p]
    ys = [y for _, y in out] + [y for p in leaves for _, y in p] + [23.0]
    return els, (min(xs), min(ys), max(xs), max(ys)), scale


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    els, (x0, y0, x1, y1), s = design(a.scale)
    m = 4
    w, h = (x1 - x0 + 2 * m), (y1 - y0 + 2 * m)
    svg = (f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- P-03 paisley butta, drawn for this project by toolkit/butta.py. Canvas centre = DST origin. -->\n'
           f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkstitch="http://inkstitch.org/namespace" width="{w * s:.1f}mm" height="{h * s:.1f}mm" viewBox="{x0 - m:.2f} {y0 - m:.2f} {w:.2f} {h:.2f}">\n'
           + "\n".join("  " + e for e in els) + "\n</svg>\n")
    open(a.out, "w").write(svg)
    print(f"butta {(x1 - x0) * s:.1f} x {(y1 - y0) * s:.1f} mm")


if __name__ == "__main__":
    main()
