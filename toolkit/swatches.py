"""Build the stitch-test swatch files S-01 to S-11 (Knowledge Base, "To be settled by a stitch test").

  python toolkit/swatches.py [--fabric woven] [-o swatches]

Writes one DST (+ PNG, SVG) per test, each under 100 x 100 mm, and README.md, the key to read the stitch-outs.
Values are taken from profile.json so a regenerated swatch always matches the current profile.
"""
import argparse
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pyembroidery as pe

import digitise as d

INK = "#202020"
heights = []  # actual lettering heights, for the README
S, F = d.PROFILE["satin"], d.PROFILE["fill"]


def doc(body, w=100, h=100):
    return ET.ElementTree(ET.fromstring(
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkstitch="http://inkstitch.org/namespace" '
        f'width="{w}mm" height="{h}mm" viewBox="0 0 {w} {h}">{body}</svg>'))


def attrs(params):
    return " ".join(f'inkstitch:{k}="{v}"' for k, v in params.items())


def satin(x, y, width, length, fabric, ink=INK, **over):
    """Vertical satin column built from two rails, so any width renders as satin (even under the 1.5 mm minimum)."""
    p = {"satin_column": "True", "zigzag_spacing_mm": S["spacing_mm"], "max_stitch_length_mm": S["split_mm"],
         "pull_compensation_mm": d.PROFILE["fabrics"][fabric]["pull_comp_mm"], **d.lock_params()}
    if width < S["center_walk_below_mm"]:
        p["center_walk_underlay"] = "True"
    else:
        p["contour_underlay"] = "True"
        if width >= S["contour_below_mm"]:
            p["zigzag_underlay"] = "True"
    p.update(over)
    if p.get("zigzag_underlay") == "True":
        p["zigzag_underlay_max_stitch_length_mm"] = S["split_mm"]
    a, b = x - width / 2, x + width / 2
    return (f'<path d="M {a:.3f},{y} L {a:.3f},{y + length} M {b:.3f},{y} L {b:.3f},{y + length}" '
            f'style="fill:none;stroke:{ink};stroke-width:0.1" {attrs(p)}/>')


def fill(x, y, size, fabric, ink=INK, **over):
    p = {**d.fill_params(fabric), **d.lock_params(), **over}
    return f'<rect x="{x}" y="{y}" width="{size}" height="{size}" style="fill:{ink};stroke:none" {attrs(p)}/>'


def box(x, y, w, h, ink=INK):
    """Running-stitch outline at the exact drawn size: S-05 is read by eye against it, not with a ruler."""
    return (f'<path d="M {x},{y} H {x + w} V {y + h} H {x} Z" style="fill:none;stroke:{ink};stroke-width:0.1" '
            f'{attrs({"running_stitch_length_mm": 2.0, **d.lock_params()})}/>')


def run(x, y, length, stitch_mm, ink=INK, **over):
    """Horizontal running-stitch line."""
    p = {"running_stitch_length_mm": stitch_mm, **over}
    return f'<path d="M {x},{y} L {x + length},{y}" style="fill:none;stroke:{ink};stroke-width:0.1" {attrs(p)}/>'


def stitch(tree, out, name):
    d.apply_profile(tree, "woven")  # only adds document metadata: every swatch shape already carries its params
    return d.build(tree, out / f"{name}.svg")


def stack(parts, gap_mm=6):
    """Stack finished patterns top to bottom with a trim between them (one hooping for several rows)."""
    out, y = pe.EmbPattern(), 0.0
    for pattern, *_ in parts:
        x0, y0, x1, y1 = pattern.bounds()
        dy = y - y0
        for x, yy, c in pattern.stitches:
            if c & pe.COMMAND_MASK != pe.END:
                out.add_stitch_absolute(c & pe.COMMAND_MASK, x - x0, yy + dy)
        out.add_stitch_absolute(pe.TRIM, out.stitches[-1][0], out.stitches[-1][1])
        y += (y1 - y0) + gap_mm * 10
    out.add_stitch_absolute(pe.END, out.stitches[-1][0], out.stitches[-1][1])
    trimmed, _ = d.add_trims(out)
    return trimmed, parts[0][1], parts[0][2]


def lettering(text, font, height, tmp, edit=None):
    svg, h, _ = d.lettering_at_height(text, font, height, tmp)
    heights.append(round(h, 1))
    tree = ET.ElementTree(ET.fromstring(svg))
    for el in tree.getroot().iter():
        if edit and any(k.startswith(d.IS) for k in el.attrib):
            edit(el)
    return tree


def build_all(fabric, out):
    out.mkdir(parents=True, exist_ok=True)
    pc = d.PROFILE["fabrics"][fabric]["pull_comp_mm"]
    key, results = [], {}

    def save(name, built, test, layout, judge):
        print(f"--- {name}")
        results[name] = d.write(*built, out=out / name, hoop="100x100")
        key.append((name, test, layout, judge))

    # S-01 tatami row spacing
    sp = [0.19, 0.22, 0.25, 0.30]
    save("S01FILL", stitch(doc("".join(fill(2 + i * 25, 10, 20, fabric, row_spacing_mm=v) for i, v in enumerate(sp))), out,
                           "S01FILL"),
         "S-01 tatami row spacing", "20 mm squares, left to right: " + ", ".join(f"{v} mm" for v in sp) +
         " between adjacent rows", "Smallest spacing with no fabric showing through, and not stiff or puckered")

    # S-03 minimum satin width
    ws = [0.8, 1.0, 1.2, 1.5, 2.0]
    save("S03SATW", stitch(doc("".join(satin(10 + i * 10, 10, w, 30, fabric) for i, w in enumerate(ws))), out, "S03SATW"),
         "S-03 minimum satin width", "30 mm columns, left to right: " + ", ".join(f"{w} mm" for w in ws),
         "Narrowest column that is smooth and solid, with no fabric cut or pinched")

    # S-04 underlay breakpoints: rows = underlay, columns = width
    widths, rows = range(2, 9), [("centre walk", {"center_walk_underlay": "True"}),
                                 ("contour", {"contour_underlay": "True"}),
                                 ("contour + zigzag", {"contour_underlay": "True", "zigzag_underlay": "True"})]
    off = {"center_walk_underlay": "False", "contour_underlay": "False", "zigzag_underlay": "False"}
    body, x = "", 4.0
    for w in widths:
        for r, (_, u) in enumerate(rows):
            body += satin(x + w / 2, 4 + r * 32, w, 25, fabric, **{**off, **u})
        x += w + 4
    save("S04UNDR", stitch(doc(body), out, "S04UNDR"), "S-04 satin underlay breakpoints",
         "25 mm columns 2 to 8 mm wide (left to right, 1 mm steps). Rows top to bottom: " +
         ", ".join(n for n, _ in rows), "For each width, the lightest underlay that gives clean edges and no sinking")

    # S-05 pull compensation (and push: compare column length to 20 mm)
    comps = [0.1, 0.2, 0.3, 0.4, 0.5]
    body = "".join(satin(8 + i * 18, 6, 4, 20, fabric, pull_compensation_mm=c) +
                   fill(2 + i * 18, 40, 12, fabric, pull_compensation_mm=c) for i, c in enumerate(comps))
    save("S05COMP", stitch(doc(body), out, "S05COMP"), "S-05 pull and push compensation",
         "Top: 4 mm wide, 20 mm long satin bars; bottom: 12 mm squares. Left to right pull comp: " +
         ", ".join(f"{c} mm" for c in comps), "Measure each stitched bar and square: which comp lands on 4.0 mm and "
         "12.0 mm wide; note how much longer than 20 mm the bars sew (push)")

    # S-06 / S-07 density on pique and fleece
    dens = [0.9, 1.0, 1.1]
    body = "".join(satin(10 + i * 30, 6, 4, 20, fabric, zigzag_spacing_mm=round(S["spacing_mm"] / k, 3)) +
                   fill(2 + i * 30, 36, 15, fabric, row_spacing_mm=round(F["row_spacing_mm"] / k, 3))
                   for i, k in enumerate(dens))
    save("S06DENS", stitch(doc(body), out, "S06DENS"), "S-06 (pique) and S-07 (fleece) density",
         "Left to right density 90 %, 100 %, 110 % (satin spacing " +
         ", ".join(f"{S['spacing_mm'] / k:.3f}" for k in dens) + " mm; fill spacing " +
         ", ".join(f"{F['row_spacing_mm'] / k:.3f}" for k in dens) + " mm). Stitch once on pique, once on fleece",
         "Lowest density that covers without the fabric texture showing through")

    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        # S-08 smallest legible letter height, two small-lettering fonts
        text = "ABEGRS 23"
        def min06(el):  # S-12: lift the font's own 0.2-0.3 mm minimum stitch to the profile's value
            if el.get(d.IS + "min_stitch_length_mm"):
                el.set(d.IS + "min_stitch_length_mm", str(d.PROFILE["document"]["min_stitch_len_mm"]))
        for name, font, edit, test, how in (
                ("S08TXT40", "Caffeine tiny", None, "S-08 smallest legible letter height",
                 "Sew in 40 wt with a 75/11 needle, at the C78 setting chosen in S-12 (font has 0.3 mm stitches)"),
                ("S08TXT60", "Glacial Tiny 60 AGS", None, "S-08 and S-12",
                 "Sew in 60 wt with a 65/9 needle, twice: once with C78 at 0.5 mm, once with C78 at 0.2 mm "
                 "(the font is digitised with 0.2-0.3 mm stitches; set C78 back afterwards)"),
                ("S12MIN06", "Glacial Tiny 60 AGS", min06, "S-12 small-font short stitches vs C78",
                 "Same as S08TXT60 but every stitch kept at 0.6 mm or more; sew in 60 wt, C78 at 0.5 mm")):
            heights.clear()
            rows8 = [stitch(lettering(text, font, h, tmp, edit), out, f"{name}_{h}") for h in (4, 5, 6, 7, 8)]
            save(name, stack(rows8), test,
                 f"'{text}' in {font}, rows top to bottom " + ", ".join(f"{h} mm" for h in heights) +
                 f" tall. {how}", "Smallest row where every letter reads and the holes in A, B, E, G, R stay open")

        # S-09 centre-walk vs no underlay under 5 and 6 mm letters
        def cw(el):
            for k in ("center_walk_underlay", "contour_underlay", "zigzag_underlay", "fill_underlay"):
                el.set(d.IS + k, "True" if k == "center_walk_underlay" else "False")

        def none(el):
            for k in ("center_walk_underlay", "contour_underlay", "zigzag_underlay", "fill_underlay"):
                el.set(d.IS + k, "False")
        heights.clear()
        rows9 = [stitch(lettering(text, "Caffeine tiny", h, tmp, e), out, f"S09ULAY_{h}{n}")
                 for h in (5, 6) for n, e in (("cw", cw), ("no", none))]
        save("S09ULAY", stack(rows9), "S-09 underlay under small letters",
             f"'{text}' in Caffeine tiny, rows top to bottom: {heights[0]} mm centre walk, {heights[1]} mm none, "
             f"{heights[2]} mm centre walk, {heights[3]} mm none. "
             "Sew on the thinnest fabric we take, at the C78 setting chosen in S-12", "Which rows read cleanly without letters sinking or puckering")

    # S-10 lock stitches: Ink/Stitch locks on vs off (controller locks C20 on in both)
    for name, ties in (("S10LOCK", "0"), ("S10NOLK", "3")):
        tree = ET.parse(Path(__file__).parent.parent / "samples/artwork/test_logo.svg")
        d.apply_profile(tree, fabric)
        for el in tree.getroot().iter():
            if el.get(d.IS + "satin_column") or el.get(d.IS + "row_spacing_mm") or el.get(d.IS + "running_stitch_length_mm"):
                el.set(d.IS + "ties", ties)
        save(name, d.build(tree, out / f"{name}.svg"), "S-10 lock stitches",
             "Test logo, 3 colours; " + ("Ink/Stitch tack and lock stitches on" if ties == "0" else "Ink/Stitch locks off"),
             "Sew both; compare the back for knots and the front for bumps; check no stitches unravel when the "
             "trimmed tails are pulled")

    # S-11 trim trigger: built directly so the toolkit does not add trims
    p = pe.EmbPattern()

    def block(x0):
        for row in range(11):
            y = row * 5
            for x in (x0, x0 + 50) if row % 2 == 0 else (x0 + 50, x0):
                p.add_stitch_absolute(pe.STITCH, x, y)
    block(0)
    p.add_stitch_absolute(pe.TRIM, 50, 50)
    for x0, gap in ((150, "marked trim, 10 mm"), (350, "unmarked jump, 15 mm"), (650, "unmarked jump, 25 mm")):
        p.add_stitch_absolute(pe.JUMP, x0, 0)
        block(x0)
    p.add_stitch_absolute(pe.END, 700, 50)
    save("S11TRIM", (p, "", [], 0), "S-11 trim trigger",
         "Four 5 x 5 mm blocks, left to right. Gaps: 1-2 marked trim (10 mm); 2-3 unmarked jump 15 mm "
         "(2 jump records); 3-4 unmarked jump 25 mm (3 jump records)",
         "Expected with C01 = 3: thread cut at gaps 1-2 and 3-4, thread left uncut across gap 2-3")

    lines = ["# Stitch-test swatches", "",
             f"Generated by `toolkit/swatches.py` from `toolkit/profile.json` for fabric profile **{fabric}** "
             f"(pull comp {pc} mm). Each file fits a 100 x 100 mm stitch field. Record every stitch-out in the "
             "Test Log tab with the test ID, fabric, stabiliser, thread, needle and photos (front, back, close-up).", "",
             "| File | Test | Layout | What to judge | Size (mm) | Stitches |", "| --- | --- | --- | --- | --- | --- |"]
    for name, test, layout, judge in key:
        facts = results[name][0]
        lines.append(f"| {name}.dst | {test} | {layout} | {judge} | {facts['size_mm']} | {facts['stitches']} |")
    lines += ["", "S-02 was withdrawn (sources agree). The toolkit checks each file before writing: problems found: " +
              ("none" if not any(r[1] for r in results.values()) else
               "; ".join(f"{n}: {', '.join(r[1])}" for n, r in results.items() if r[1])) + "."]
    (out / "README.md").write_text("\n".join(lines) + "\n")
    for f in out.glob("*_*.svg"):
        f.unlink()  # per-row SVGs of stacked files are build leftovers
    return results


POLY, ZARI, SILK = "#c0306a", "#d4af37", "#2e8b57"  # preview colours only: main thread, zari, contrasting outline thread
ZARI_OFF = {"ties": "3", "min_stitch_length_mm": 2.0}  # no Ink/Stitch tacks and no stitch under 2 mm in zari (KB, S-14)


def build_blouse(out, fabric="woven"):
    """Blouse pack (A-047, A-053): one hooping per fabric. Colour 1 main thread, 2 zari, 3 contrasting outline thread."""
    out.mkdir(parents=True, exist_ok=True)
    sp, ws, comps = [0.19, 0.22, 0.25, 0.30], [0.8, 1.0, 1.2, 1.5, 2.0], [0.1, 0.2, 0.3, 0.4, 0.5]
    zr, zs, zf = [1, 2, 3], [0.4, 0.5, 0.6], [0.3, 0.4, 0.5]
    b = "".join(fill(2 + i * 25, 2, 20, fabric, POLY, row_spacing_mm=v) for i, v in enumerate(sp))       # S-01
    b += "".join(satin(110 + i * 8, 2, w, 20, fabric, POLY) for i, w in enumerate(ws))                    # S-03
    s05 = "".join(satin(8 + i * 18, 30, 4, 20, fabric, POLY, pull_compensation_mm=c) +
                  fill(2 + i * 18, 56, 12, fabric, POLY, pull_compensation_mm=c) for i, c in enumerate(comps))  # S-05
    s05_lines = "".join(box(6 + i * 18, 30, 4, 20, SILK) + box(2 + i * 18, 56, 12, 12, SILK) for i in range(5))
    b += s05
    x = 160.0
    for w in (2, 4, 6, 8):                                                                                # S-04
        for r, u in enumerate(({"center_walk_underlay": "True"}, {"contour_underlay": "True"},
                               {"contour_underlay": "True", "zigzag_underlay": "True"})):
            off = {"center_walk_underlay": "False", "contour_underlay": "False", "zigzag_underlay": "False"}
            b += satin(x + w / 2, 2 + r * 24, w, 20, fabric, POLY, **{**off, **u})
        x += w + 6
    b += "".join(run(2, 80 + i * 6, 40, v, ZARI, ties="3") for i, v in enumerate(zr))  # S-14 lines: no 2 mm floor here
    b += "".join(satin(52 + i * 8, 76, 3, 20, fabric, ZARI, zigzag_spacing_mm=v, **ZARI_OFF) for i, v in enumerate(zs))
    b += "".join(fill(80 + i * 20, 76, 15, fabric, ZARI, row_spacing_mm=v, **ZARI_OFF) for i, v in enumerate(zf))
    b += s05_lines  # sewn last, on top, in a contrasting colour
    blouse = d.write(*stitch(doc(b, 240, 120), out, "BLOUSE"), out=out / "BLOUSE", hoop="300x200")
    lines = d.write(*stitch(doc(s05 + s05_lines, 100, 70), out, "S05LINE"), out=out / "S05LINE", hoop="300x200")

    t = "".join(satin(8 + i * 30, 2, 3, 20, fabric, ink, zigzag_spacing_mm=0.5, **ZARI_OFF) +
                fill(14 + i * 30, 2, 15, fabric, ink, row_spacing_mm=0.4, **ZARI_OFF)
                for i, ink in enumerate(("#d4af37", "#c9a227", "#e0bf4a")))                               # S-13
    tension = d.write(*stitch(doc(t, 100, 30), out, "S13ZTEN"), out=out / "S13ZTEN", hoop="300x200")

    (out / "README.md").write_text(f"""# Blouse test pack (Segment 3)

Generated by `toolkit/swatches.py --blouse` (pull comp {d.PROFILE["fabrics"][fabric]["pull_comp_mm"]} mm, profile
**{fabric}**). Sew **BLOUSE.dst once on each fabric: cotton, silk, polyester** (one hooping each, tear-away backing).
Record each run in the Test Log with fabric, backing, threads, needle, speed and photos (front, back, close-ups).

## BLOUSE.dst ({blouse[0]["size_mm"]} mm, {blouse[0]["stitches"]} stitches, 3 colours)

Needle order: colour 1 = the **silk-polyester blend** thread, colour 2 = **zari**, colour 3 = the blend thread in a
**contrasting colour** (only the S-05 outlines).

| Where | Test | Layout | What to judge |
| --- | --- | --- | --- |
| Top left, 4 squares | S-01 fill spacing | 20 mm squares, left to right {", ".join(map(str, sp))} mm | Smallest spacing with no fabric showing and no pucker |
| Top middle, 5 thin columns | S-03 narrowest satin | 20 mm columns, left to right {", ".join(map(str, ws))} mm wide | Narrowest smooth, solid column |
| Middle left, 5 bars over 5 squares | S-05 pull-in | 4 x 20 mm bars and 12 mm squares, pull comp left to right {", ".join(map(str, comps))} mm; each has a thin outline in the contrasting thread, sewn last at the exact drawn size | Which bar and square edges sit exactly on their outline: pink inside the line = pulled in, pink past it = too much comp |
| Top right, 4 x 3 columns | S-04 underlay | widths 2, 4, 6, 8 mm left to right; rows: centre walk, contour, contour + zigzag | Lightest underlay with clean edges for each width |
| Bottom left, 3 gold lines | S-14 zari stitch length | 40 mm lines at {", ".join(map(str, zr))} mm stitches, top to bottom | Shortest stitch with no shredding or breaks |
| Bottom middle, 3 gold columns | S-14 zari satin density | 3 mm wide, spacing {", ".join(map(str, zs))} mm left to right | Densest column that sews without breaks |
| Bottom middle, 3 gold squares | S-14 zari fill density | 15 mm squares, row spacing {", ".join(map(str, zf))} mm left to right | Densest fill without breaks, looping or stiffness |

Zari blocks have no Ink/Stitch lock stitches and no stitch under 2 mm (Knowledge Base: blouse work). Sew zari at
about 650 on the speed display.

## S05LINE.dst ({lines[0]["size_mm"]} mm, 2 colours): S-05 alone

The S-05 bars, squares and outlines on their own, for a fabric already sewn with an older BLOUSE.dst (cotton, 9 Dec).
Colour 1 the blend thread, colour 2 a contrasting colour for the outlines.

## S13ZTEN.dst ({tension[0]["size_mm"]} mm, 3 colours, all zari): S-13 zari tension

Sew on cotton only. Set **all three colours to the zari needle** and the start mode to **manual start**, so the
machine stops before each patch. Patch 1 at the current tension; before patch 2 turn the zari needle's tension knob a
quarter turn looser; before patch 3 a half turn tighter (a quarter tighter than the start). Judge breaks, loops on top,
and how much zari shows on the back.

Machine check problems: {"none" if not (blouse[1] or tension[1] or lines[1]) else "; ".join(blouse[1] + tension[1] + lines[1])}.
""")
    for f in out.glob("*.svg"):
        f.unlink()
    return blouse, tension


def build_spacing(out, fabric="cotton"):
    """T-02 (after T-01 ruled out B30): satin cross lines vs stitch spacing. Vertical bars, 2.5 and 4 mm wide,
    spacing 0.30 / 0.35 / 0.40 mm (peak-to-peak) left to right in each group; colour 1 blend thread, colour 2 zari."""
    out.mkdir(parents=True, exist_ok=True)
    z = d.PROFILE["zari"]
    zari = {"ties": z["ties"], "lock_start_scale_mm": z["lock_scale_mm"], "lock_end_scale_mm": z["lock_scale_mm"]}
    b = ""
    for row, (ink, extra) in enumerate(((POLY, {}), (ZARI, zari))):
        x = 4.0
        for w in (2.5, 4.0):
            for sp in (0.30, 0.35, 0.40):
                b += satin(x, 2 + row * 40, w, 32, fabric, ink, zigzag_spacing_mm=sp, **extra)
                x += w + 5
            x += 6
    return d.write(*stitch(doc(b, 70, 76), out, "SPACING"), out=out / "SPACING", hoop="270x170")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fabric", default="woven", choices=sorted(d.PROFILE["fabrics"]))
    ap.add_argument("-o", "--out", default=str(Path(__file__).parent.parent / "swatches"))
    ap.add_argument("--blouse", action="store_true", help="build the blouse pack into swatches/blouse instead")
    ap.add_argument("--spacing", action="store_true", help="build the T-02 satin spacing test into swatches/blouse")
    a = ap.parse_args()
    if a.spacing:
        build_spacing(Path(a.out) / "blouse", a.fabric)
    elif a.blouse:
        build_blouse(Path(a.out) / "blouse", a.fabric)
    else:
        build_all(a.fabric, Path(a.out))
