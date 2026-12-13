"""Turn artwork (SVG) or text into a DST for our BECS-A15 machine, using Ink/Stitch and profile.json.

  python toolkit/digitise.py text "ABC 123" --font "Geneva Simple Sans" --height 12 -o out/abc
  python toolkit/digitise.py svg art.svg --fabric jersey -o out/logo [--hoop 150x150]

Writes <out>.svg (artwork with Ink/Stitch params), <out>.dst and <out>.png, and prints a machine check.
Needs pyembroidery and the Ink/Stitch v3.3.0 binary (tools/install_inkstitch.sh); override its path with $INKSTITCH.
"""
import argparse
import copy
import json
import lzma
import math
import os
import re
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

import pyembroidery as pe

PROFILE = json.loads((Path(__file__).parent / "profile.json").read_text())
INKSTITCH = os.environ.get("INKSTITCH", str(Path.home() / ".local/inkstitch/bin/inkstitch"))

NS = {"svg": "http://www.w3.org/2000/svg",
      "inkscape": "http://www.inkscape.org/namespaces/inkscape",
      "sodipodi": "http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd",
      "inkstitch": "http://inkstitch.org/namespace",
      "xlink": "http://www.w3.org/1999/xlink"}
for _p, _u in NS.items():
    ET.register_namespace("" if _p == "svg" else _p, _u)
SVG, IS = "{%s}" % NS["svg"], "{%s}" % NS["inkstitch"]
SHAPES = {SVG + t for t in ("path", "rect", "circle", "ellipse", "line", "polyline", "polygon")}
SKIP = {SVG + t for t in ("defs", "metadata", "clipPath", "mask", "symbol", "marker", "title", "desc")}
ARTIST = {IS + "trim_after", IS + "stop_after"}  # sequencing marks an artwork may carry; the shape still gets the profile
UNIT_MM = {"mm": 1.0, "cm": 10.0, "in": 25.4, "pt": 25.4 / 72, "pc": 25.4 / 6, "px": 25.4 / 96, "": 25.4 / 96}


# ---------- profile -> Ink/Stitch params ----------

def mm_per_unit(root):
    """mm per SVG user unit, from the root width and viewBox."""
    m = re.fullmatch(r"\s*([\d.]+)\s*([a-z]*)\s*", root.get("width", ""))
    width_mm = float(m.group(1)) * UNIT_MM.get(m.group(2), UNIT_MM["px"]) if m else None
    vb = root.get("viewBox")
    if width_mm and vb:
        return width_mm / float(vb.replace(",", " ").split()[2])
    return width_mm / float(m.group(1)) if width_mm else UNIT_MM["px"]


def style_of(el, inherited):
    s = dict(inherited)
    for k in ("fill", "stroke", "stroke-width", "display"):
        if el.get(k) is not None:
            s[k] = el.get(k)
    for part in el.get("style", "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            s[k.strip()] = v.strip()
    return s


def set_style(el, **kv):
    s = {k.strip(): v.strip() for k, v in (p.split(":", 1) for p in el.get("style", "").split(";") if ":" in p)}
    s.update({k.replace("_", "-"): v for k, v in kv.items()})
    el.set("style", ";".join(f"{k}:{v}" for k, v in s.items()))
    for k in kv:
        el.attrib.pop(k.replace("_", "-"), None)


def length_mm(value, scale):
    m = re.fullmatch(r"\s*([\d.]+)\s*([a-z]*)\s*", value or "1")
    if not m:
        return scale
    unit = m.group(2)
    return float(m.group(1)) * (UNIT_MM[unit] if unit and unit != "px" else scale)


def fill_params(fabric):
    f = PROFILE["fill"]
    return {"row_spacing_mm": f["row_spacing_mm"], "max_stitch_length_mm": f["max_stitch_mm"],
            "fill_underlay": "True", "fill_underlay_inset_mm": f["underlay_inset_mm"],
            "pull_compensation_mm": PROFILE["fabrics"][fabric]["pull_comp_mm"]}


def stroke_params(width_mm, fabric, notes):
    s, r = PROFILE["satin"], PROFILE["running"]
    if width_mm < s["min_width_mm"]:
        return {"running_stitch_length_mm": r["length_mm"],
                "bean_stitch_repeats": 1 if width_mm >= r["bean_from_width_mm"] else 0}
    if width_mm > s["max_width_mm"]:
        notes.append(f"stroke {width_mm:.1f} mm is wider than {s['max_width_mm']} mm satin limit: redraw as a fill")
    p = {"satin_column": "True", "zigzag_spacing_mm": s["spacing_mm"], "max_stitch_length_mm": s["split_mm"],
         "pull_compensation_mm": PROFILE["fabrics"][fabric]["pull_comp_mm"]}
    if width_mm < s["center_walk_below_mm"]:
        p["center_walk_underlay"] = "True"
    else:
        p["contour_underlay"] = "True"
        if width_mm >= s["contour_below_mm"]:
            p["zigzag_underlay"] = "True"
            p["zigzag_underlay_max_stitch_length_mm"] = s["split_mm"]
    return p


def lock_params():
    lk = PROFILE["locks"]
    return {"lock_start": lk["type"], "lock_end": lk["type"],
            "lock_start_scale_mm": lk["scale_mm"], "lock_end_scale_mm": lk["scale_mm"]}


def apply_profile(tree, fabric, zari=()):
    """Give every shape without Ink/Stitch params the profile's params. Returns notes for the operator.
    zari: hex colours (e.g. "#d4af37") sewn in zari; they get the profile's zari settings (P-01: tacked, so zari lines hold their first stitches)."""
    root, notes = tree.getroot(), []
    zari, z = {c.lower() for c in zari}, PROFILE["zari"]
    scale = mm_per_unit(root)

    def walk(parent, inherited):
        for el in list(parent):
            if el.tag in SKIP:
                continue
            st = style_of(el, inherited)
            if st.get("display") == "none":
                continue
            if el.tag not in SHAPES:
                walk(el, st)
                continue
            if any(k.startswith(IS) and k not in ARTIST for k in el.attrib):
                continue  # already digitised (lettering glyph, swatch): leave its params, locks included, as designed
            has_fill = el.tag != SVG + "line" and st.get("fill", "black") != "none"
            has_stroke = st.get("stroke", "none") != "none"
            stroke = stroke_params(length_mm(st.get("stroke-width"), scale), fabric, notes) if has_stroke else {}
            if has_fill and has_stroke:  # split so fill and stroke params cannot clash
                twin = copy.deepcopy(el)
                twin.attrib.pop("id", None)
                set_style(twin, fill="none")
                set_style(el, stroke="none")
                parent.insert(list(parent).index(el) + 1, twin)
                for k, v in stroke.items():
                    twin.set(IS + k, str(v))
            for k, v in (fill_params(fabric) if has_fill else stroke).items():
                el.set(IS + k, str(v))
            for shape in (el, twin) if has_fill and has_stroke else (el,):
                for k, v in lock_params().items():
                    shape.set(IS + k, str(v))
                is_fill = shape is el and has_fill
                if style_of(shape, inherited).get("fill" if is_fill else "stroke", "").lower() not in zari:
                    continue
                shape.set(IS + "ties", z["ties"])
                if z.get("trim_after") and shape.get(IS + "trim_after") is None:
                    shape.set(IS + "trim_after", "True")  # no short zari hop sewn across the fabric to the next shape
                for k in ("lock_start_scale_mm", "lock_end_scale_mm"):
                    shape.set(IS + k, str(z["lock_scale_mm"]))
                if is_fill and not z["allow_fill"]:
                    notes.append(f"zari fill '{shape.get('id', shape.tag)}' sews as an open net (A-051): redraw as satin or outline")
                elif shape.get(IS + "satin_column") == "True":
                    shape.set(IS + "zigzag_spacing_mm", str(z["satin_spacing_mm"]))
                elif shape.get(IS + "running_stitch_length_mm"):
                    shape.set(IS + "running_stitch_length_mm", str(z["running_length_mm"]))

    walk(root, {})
    meta = root.find(SVG + "metadata")
    if meta is None:
        meta = ET.SubElement(root, SVG + "metadata")
    # inkstitch_svg_version 4 = Ink/Stitch 3.x params; without it Ink/Stitch opens a GUI "update document?" prompt.
    # shortcut: input SVGs carrying pre-3.x Ink/Stitch params are not upgraded; open them in Inkscape first if that ever happens.
    # Ink/Stitch makes a one-line stroke satin only above this width: a 1.5 mm traced line sewed as running stitch (P-06)
    for k, v in {**PROFILE["document"], "min_satin_stroke_width_mm": PROFILE["satin"]["min_width_mm"] - 0.05,
                 "inkstitch_svg_version": 4}.items():
        item = meta.find(IS + k)
        if item is None:
            item = ET.SubElement(meta, IS + k)
        item.text = json.dumps(v)
    return notes


# ---------- Ink/Stitch ----------

def inkstitch(args, svg_path):
    """Run an Ink/Stitch extension; it writes a zip to stdout. Returns {name: bytes}."""
    run = subprocess.run([INKSTITCH, *args, str(svg_path)], capture_output=True, timeout=600)
    if run.returncode != 0 or not run.stdout.startswith(b"PK"):
        sys.exit(f"Ink/Stitch failed ({run.returncode}): {run.stderr.decode(errors='replace')[-2000:]}")
    with zipfile.ZipFile(__import__("io").BytesIO(run.stdout)) as z:
        return {n: z.read(n) for n in z.namelist()}


def export_dst(svg_path, workdir):
    """Ink/Stitch -> DST. Returns (pattern, thread list text, colour hex codes in sewing order)."""
    files = inkstitch(["--extension=zip", "--format-dst=True", "--format-threadlist=True"], svg_path)
    out = Path(workdir) / "inkstitch.dst"
    out.write_bytes(next(v for k, v in files.items() if k.lower().endswith(".dst")))
    threads = next((v.decode() for k, v in files.items() if k.endswith(".txt")), "")
    order = threads.split("Thread Order")[-1].split("Thread Used")[0]
    return pe.read(str(out)), threads, re.findall(r"\(#([0-9a-fA-F]{6})\)", order)


def font_scale_range(font):
    """(min, max) scale in % from the font's font.json in the Ink/Stitch install; (100, 100) if not found."""
    for f in (Path(INKSTITCH).parent.parent / "fonts/src").glob("*/font.json.xz"):
        meta = json.loads(lzma.open(f).read())
        if meta.get("name", "").strip() == font.strip():
            return float(meta["min_scale"]) * 100, float(meta["max_scale"]) * 100
    return 100.0, 100.0


def lettering_at_height(text, font, height, workdir):
    """Lettering SVG whose line is `height` mm tall, within the font's scale range. Returns (svg, height, note)."""
    lo, hi = font_scale_range(font)
    mid = round((lo + hi) / 2)  # measure inside the range: Ink/Stitch clamps scales outside it
    _, h_mid = lettering_svg(text, font, mid, workdir)
    scale = min(max(round(mid * height / h_mid), math.ceil(lo)), math.floor(hi))
    svg, h = lettering_svg(text, font, scale, workdir)
    note = f"{font} scale range limits the height to {h:.1f} mm (asked {height} mm)" \
        if abs(h - height) > 0.05 * height else None
    return svg, h, note


def lettering_svg(text, font, scale, workdir):
    blank = Path(workdir) / "blank.svg"
    blank.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="300mm" height="200mm" viewBox="0 0 300 200"/>')
    files = inkstitch(["--extension=batch_lettering", f"--text={text}", f"--font={font}", f"--scale={scale}",
                       "--trim=glyph", "--file-formats=svg,dst"], blank)
    svg = next(v for k, v in files.items() if k.endswith(".svg"))
    dst = Path(workdir) / "letters.dst"
    dst.write_bytes(next(v for k, v in files.items() if k.lower().endswith(".dst")))
    x0, y0, x1, y1 = pe.read(str(dst)).bounds()
    return svg, (y1 - y0) / 10


# ---------- machine rules ----------

def add_trims(pattern):
    """Insert a TRIM before every jump run that has none: our controller only trims on C01 jumps in a row (p.119)."""
    out, cmds = pe.EmbPattern(), [s[2] & pe.COMMAND_MASK for s in pattern.stitches]
    out.threadlist = pattern.threadlist
    added = 0
    for i, (x, y, c) in enumerate(pattern.stitches):
        cmd = cmds[i]
        if cmd == pe.JUMP and (i == 0 or cmds[i - 1] not in (pe.JUMP, pe.TRIM, pe.COLOR_CHANGE)):
            j = i
            while j < len(cmds) and cmds[j] == pe.JUMP:
                j += 1
            if i > 0 and j < len(cmds) and cmds[j] == pe.STITCH:  # a real move between stitched parts
                out.add_stitch_absolute(pe.TRIM, pattern.stitches[i - 1][0], pattern.stitches[i - 1][1])
                added += 1
        out.add_stitch_absolute(cmd, x, y)
    return out, added


def check(pattern, hoop=None):
    """Machine check against profile.json. Returns (facts, problems)."""
    m, s = PROFILE["machine"], PROFILE["satin"]
    x0, y0, x1, y1 = pattern.bounds()
    w, h = (x1 - x0) / 10, (y1 - y0) / 10
    cmds = [st[2] & pe.COMMAND_MASK for st in pattern.stitches]
    st = pattern.stitches
    lengths = {i: math.dist(st[i - 1][:2], st[i][:2]) / 10
               for i in range(1, len(st)) if cmds[i - 1] == cmds[i] == pe.STITCH}
    facts = {"size_mm": f"{w:.1f} x {h:.1f}", "stitches": len(lengths) + 1, "colours": cmds.count(pe.COLOR_CHANGE) + 1,
             "trims": cmds.count(pe.TRIM), "longest_stitch_mm": round(max(lengths.values(), default=0), 2)}
    problems = []
    short = [i for i, v in lengths.items() if v < m["c78_min_stitch_mm"]]
    # within 6 records of a trim, jump, colour change or end = a tie stitch; the controller's own locks cover it (C20)
    near_cut = [i for i in short if any(c != pe.STITCH for c in cmds[max(0, i - 6):i + 7]) or i <= 6]
    facts["short_tie_stitches"] = len(near_cut)
    if len(short) > len(near_cut):
        problems.append(f"{len(short) - len(near_cut)} stitch(es) under {m['c78_min_stitch_mm']} mm inside sewing runs "
                        f"will be dropped by the controller (C78)")
    lengths = lengths.values()
    long_ = sum(1 for v in lengths if v > s["split_mm"])
    if long_:
        problems.append(f"{long_} stitch(es) longer than {s['split_mm']} mm (satin split length)")
    if facts["colours"] > m["needles"]:
        problems.append(f"{facts['colours']} colour blocks: more than {m['needles']} needles, some needles must repeat")
    if hoop:
        hw, hh = (float(v) for v in hoop.lower().split("x"))
        if w > hw or h > hh:
            problems.append(f"design {w:.1f} x {h:.1f} mm does not fit the {hoop} mm stitch field")
    return facts, problems


def build(svg_tree, svg_path):
    """Save the profiled SVG, stitch it with Ink/Stitch and enforce trims. Returns (pattern, threads, colours, added)."""
    svg_tree.write(svg_path, xml_declaration=True, encoding="utf-8")
    with tempfile.TemporaryDirectory() as tmp:
        raw, threads, colours = export_dst(svg_path, tmp)
    pattern, added = add_trims(raw)
    return pattern, threads, colours, added


def finish(svg_tree, out, hoop, notes):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    return write(*build(svg_tree, out.with_suffix(".svg")), out=out, hoop=hoop, notes=notes)


def preview(pattern, colours, path, px_per_mm=10, thread_mm=0.4):
    """PNG of the stitches drawn as real-width thread (pyembroidery's 1-pixel lines made fills look hairy)."""
    import cairocffi as cairo
    x0, y0, x1, y1 = pattern.bounds()
    k, pad = px_per_mm / 10, 2 * px_per_mm  # DST units are 0.1 mm
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int((x1 - x0) * k + 2 * pad), int((y1 - y0) * k + 2 * pad))
    ctx = cairo.Context(surf)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)  # cairo's default mitre join drew a 2 mm spike at every satin turn
    for i, (block, _) in enumerate(pattern.get_as_colorblocks()):
        rgb = [int(colours[i % len(colours)][j:j + 2], 16) / 255 for j in (0, 2, 4)] if colours else (0, 0, 0)
        for width, shade in ((thread_mm, 0.75), (thread_mm * 0.45, 1.0)):  # dark edge + lit centre reads as twisted thread
            ctx.set_source_rgb(*(c * shade for c in rgb))
            ctx.set_line_width(width * px_per_mm)
            pen = False
            for x, y, cmd in block:
                xy = ((x - x0) * k + pad, (y - y0) * k + pad)
                if cmd == pe.STITCH and pen:
                    ctx.line_to(*xy)
                else:
                    ctx.move_to(*xy)
                pen = cmd == pe.STITCH
            ctx.stroke()
    surf.write_to_png(str(path))


def write(pattern, threads, colours, added=0, *, out, hoop=None, notes=()):
    """Write <out>.dst, .png and _colours.txt for a finished pattern and print the machine check."""
    out = Path(out)
    pattern.extras["name"] = out.stem[:8].upper()
    pe.write_dst(pattern, str(out.with_suffix(".dst")), {"trim_at": PROFILE["machine"]["c01_trim_jumps"]})
    pattern.threadlist = [pe.EmbThread("#" + c) for c in colours]  # DST has no colours; preview uses the artwork's
    preview(pattern, colours, out.with_suffix(".png"))
    colours_txt = out.with_name(out.stem + "_colours.txt")
    colours_txt.write_text(threads)  # the operator sets needle bars in this order (manual p.33-35)
    facts, problems = check(pe.read(str(out.with_suffix(".dst"))), hoop)
    if len(out.stem) > 8 or "$" in out.stem:
        problems.append(f"file name '{out.stem}' is not DOS 8.3 safe: the controller shows names as 8.3 and rejects '$' (p.129)")
    print(json.dumps({"files": [str(out.with_suffix(e)) for e in (".svg", ".dst", ".png")] + [str(colours_txt)], **facts,
                      "trims_added_by_toolkit": added, "notes": notes, "problems": problems}, indent=2))
    return facts, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="mode", required=True)
    t = sub.add_parser("text", help="lettering from an Ink/Stitch font")
    t.add_argument("text")
    t.add_argument("--font", default="Geneva Simple Sans")
    t.add_argument("--height", type=float, required=True, help="height of the text line in mm")
    a = sub.add_parser("svg", help="vector artwork")
    a.add_argument("svg")
    for p in (t, a):
        p.add_argument("--fabric", default="woven", choices=sorted(PROFILE["fabrics"]))
        p.add_argument("--hoop", help="stitch field WxH in mm, e.g. 150x150")
        p.add_argument("--zari", default="", help="comma-separated hex colours sewn in zari, e.g. #d4af37")
        p.add_argument("-o", "--out", required=True, help="output path without extension")
    args = ap.parse_args(argv)

    if args.mode == "svg":
        tree = ET.parse(args.svg)
        notes = apply_profile(tree, args.fabric, [c for c in args.zari.split(",") if c])
    else:
        with tempfile.TemporaryDirectory() as tmp:
            svg, h, note = lettering_at_height(args.text, args.font, args.height, tmp)
        tree = ET.ElementTree(ET.fromstring(svg))
        notes = apply_profile(tree, args.fabric, [c for c in args.zari.split(",") if c])
        notes.append("lettering keeps the font's own stitch params (pull comp, underlay); profile sets document limits")
        if note:
            notes.append(note)
    finish(tree, args.out, args.hoop, notes)


if __name__ == "__main__":
    main()
