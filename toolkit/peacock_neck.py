"""P-04: an original bridal U back-neck border in the style of a customer reference (peacocks, temple band, pearls),
in flat thread and zari only (A-068): pearls become an ivory satin bead string, stones become ivory dots in zari rings.

  python toolkit/peacock_neck.py --width 170 --depth 140 -o samples/artwork/pilot_p04_peacock.svg
  python toolkit/digitise.py svg samples/artwork/pilot_p04_peacock.svg --fabric cotton --zari "#d4af37" --hoop 270x170 -o samples/output/P04PEACK

Layout outward from the neckline: zari satin edge, ivory pearl string, main band (two peacocks facing a lotus at the
centre back, feather-eye tails along the band, then a chain of zari diamonds set with stones), zari satin outer edge.
Rules: fills run under their satin outline (G-02), no zari running over fills and no fill over fill (A-062),
satin 0.3 mm spacing from the profile (A-065), stitches over 0.5 mm (C78).
"""
import argparse
import math

from backneck import TOP, U, d, ellipse, first_x, frange

IVORY, BLUE, GREEN, GOLD, ZARI = "#f3ead2", "#1f5fa8", "#2e8b3a", "#b8860b", "#d4af37"
EDGE_IN, PEARL, MID, EDGE_OUT = 7.2, 10.5, 23.0, 34.75   # offsets out from the neckline, mm
ORDER = (IVORY, BLUE, GREEN, GOLD, ZARI)                 # fills before their outlines; zari last, on top


def fill(pts, c):
    return c, pts, None, True


def stroke(pts, c, w, close=False):
    return c, pts, w, close


def svg(c, pts, w, close):
    style = f"fill:{c};stroke:none" if w is None else f"fill:none;stroke:{c};stroke-width:{w}"
    return f'<path d="{d(pts, close)}" style="{style}"/>'


def circle(cx, cy, r, n=40):
    return ellipse(cx, cy, r, r, 0, n)


def teardrop(cx, cy, r, length, n=48):
    """Round end centred (cx, cy), tip `length` away towards -x: a feather eye pointing at the body."""
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = math.cos(t), math.sin(t) * math.sin(t / 2) ** 1.2      # tip at x = 1, round end at x = -1
        pts.append((cx + r - (length + r) * (1 + x) / 2, cy + r / 0.7 * y))
    return pts


def rhombus(cx, cy, a, b, p=1.25, n=48):
    """Diamond with rounded corners (superellipse): satin can follow it without a sharp turn."""
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        out.append((cx + a * math.copysign(abs(c) ** (2 / p), c), cy + b * math.copysign(abs(s) ** (2 / p), s)))
    return out


def up(els):
    return [(c, [(x, -y) for x, y in pts], w, cl) for c, pts, w, cl in els]  # drawn with y up = towards the neckline


def peacock():
    """Local body, neck and head, facing -x (towards the centre back); fits |y| <= 9.5."""
    body = ellipse(3.5, -4.6, 6.2, 3.9, math.radians(18))
    neck = [(-0.6, -2.8), (-2.6, -0.6), (-3.4, 1.8), (-3.4, 4.0), (-4.2, 5.9)]     # starts inside the body
    return up([fill(body, IVORY), fill(ellipse(-5.0, 6.8, 2.2, 1.9, 0), BLUE), stroke(neck, GREEN, 2.6),
               stroke(body, ZARI, 1.6, True), stroke([(-7.0, 6.9), (-9.0, 6.4)], ZARI, 1.5)])  # zari beak


def feather(cy, ln):
    """One tail eye at local x = 0, its tip pointing at the body (-x)."""
    return up([fill(circle(0, cy, 2.2), BLUE), stroke(circle(0, cy, 2.95), GREEN, 1.6, True),
               stroke(teardrop(0, cy, 4.6, ln), ZARI, 1.5, True)])


def lotus():
    els = [fill(ellipse(4.6 * math.cos(a), 4.6 * math.sin(a), 3.9, 1.9, a), IVORY)
           for a in (2 * math.pi * i / 8 for i in range(8))]
    return els + [fill(circle(0, 0, 2.6), GOLD), stroke(circle(0, 0, 2.6), ZARI, 1.5, True)]


def stone(cx, cy):
    return [fill(circle(cx, cy, 2.9), IVORY), stroke(circle(cx, cy, 2.9), ZARI, 1.5, True)]


def pearl_string(u):
    """One satin column whose width swells and narrows every 4 mm: a string of beads with no jumps between them."""
    L = u.length(PEARL)
    ss = frange(-L, L, 0.25)
    w = [0.9 + 2.0 * math.sin(math.pi * s / 4) ** 2 for s in ss]   # 0.9 mm waist (+ pull comp) keeps stitches over C78's 0.5 mm
    rail = lambda sign: [u.frame(s * (u.a + PEARL + sign * wi / 2) / (u.a + PEARL), PEARL + sign * wi / 2)[0]
                         for s, wi in zip(ss, w)]
    return f'<path d="{d(rail(-1))} {d(rail(1))}" style="fill:none;stroke:{IVORY};stroke-width:2"/>'  # two rails = satin column


def design(width, depth):
    u = U(width, depth)
    place = lambda s, pts: [u.at(s, MID, x, y) for x, y in pts]
    edge = lambda off, w: svg(ZARI, [u.frame(s, off)[0] for s in frange(-u.length(off), u.length(off), 0.5)], w, False)
    out = [(ZARI, edge(EDGE_IN, 2.4)), (ZARI, edge(EDGE_OUT, 2.5)), (IVORY, pearl_string(u))]
    motifs = [(0.0, lotus())] + [(side * 19.0, peacock()) for side in (-1, 1)]
    motifs += [(side * (19.0 + dx), feather(cy, ln)) for side in (-1, 1)          # each eye on its own spot: the tail
               for dx, cy, ln in ((17.0, -2.0, 8.0), (31.0, -0.5, 9.0), (45.5, -2.0, 9.5))]  # follows the curve
    n = int((u.length(MID) - 8 - 80) // 16) + 1                 # diamonds from the tail ends to 8 mm short of the top
    motifs += [(side * (80 + 16 * k), [stroke(rhombus(0, 0, 6.6, 8.6), ZARI, 1.6, True)] + stone(0, 0))
               for side in (-1, 1) for k in range(n)]
    out += [(c, svg(c, place(s, pts), w, close)) for s, els in motifs for c, pts, w, close in els]
    body = "\n".join("  " + e for c in ORDER for e in sorted((e for cc, e in out if cc == c), key=first_x))
    H = 170.0
    W = 2 * (u.a + EDGE_OUT + 1.25) + 28
    cy = (TOP + u.cy + u.a + EDGE_OUT + 1.25) / 2
    return body, W, H, cy


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--width", type=float, default=170)
    ap.add_argument("--depth", type=float, default=140)
    ap.add_argument("-o", "--out", required=True)
    a = ap.parse_args(argv)
    body, W, H, cy = design(a.width, a.depth)
    open(a.out, "w").write(
        f'<?xml version="1.0" encoding="UTF-8"?>\n<!-- P-04 bridal peacock back-neck border, drawn by toolkit/peacock_neck.py '
        f'(own design in the style of a customer reference): U neck {a.width:g} x {a.depth:g} mm. Canvas centre = DST origin. -->\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W:.1f}mm" height="{H:.1f}mm" viewBox="{-W/2:.2f} {cy-H/2:.2f} {W:.2f} {H:.2f}">\n'
        f"{body}\n</svg>\n")
    print(f"design centre (needle start): on the centre-back line, {cy:.1f} mm below the shoulder line")


if __name__ == "__main__":
    main()
