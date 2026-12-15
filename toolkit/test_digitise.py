"""Tests for toolkit/digitise.py. Run: python -m pytest toolkit -q
The last test runs Ink/Stitch and is skipped when its binary is not installed."""
import math
import os
import xml.etree.ElementTree as ET

import pyembroidery as pe
import pytest

import digitise as d

ART = """<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkstitch="http://inkstitch.org/namespace"
 width="100mm" height="100mm" viewBox="0 0 100 100">
 <rect id="fill" x="10" y="10" width="30" height="30" style="fill:#c00"/>
 <path id="thin" d="M 0 50 L 50 50" style="fill:none;stroke:#000;stroke-width:0.5"/>
 <path id="bean" d="M 0 55 L 50 55" style="fill:none;stroke:#000;stroke-width:1"/>
 <path id="narrow" d="M 0 60 L 50 60" style="fill:none;stroke:#000;stroke-width:1.8"/>
 <path id="mid" d="M 0 65 L 50 65" style="fill:none;stroke:#000;stroke-width:3"/>
 <g style="stroke:#000;fill:none"><path id="wide" d="M 0 75 L 50 75" stroke-width="5"/></g>
 <circle id="both" cx="80" cy="80" r="10" style="fill:#0c0;stroke:#000;stroke-width:2"/>
 <path id="done" d="M 0 90 L 50 90" style="fill:none;stroke:#000;stroke-width:3" inkstitch:satin_column="True"/>
</svg>"""


def params(tree, el_id):
    el = tree.getroot().find(f".//*[@id='{el_id}']")
    return {k[len(d.IS):]: v for k, v in el.attrib.items() if k.startswith(d.IS)}


@pytest.fixture
def tree():
    t = ET.ElementTree(ET.fromstring(ART))
    d.apply_profile(t, "jersey")
    return t


def test_fill_gets_profile_and_fabric_pull_comp(tree):
    p = params(tree, "fill")
    assert p["row_spacing_mm"] == "0.22" and p["fill_underlay_inset_mm"] == "0.5"
    assert p["pull_compensation_mm"] == "0.35"  # jersey


def test_stroke_width_picks_stitch_type_and_underlay(tree):
    assert params(tree, "thin")["bean_stitch_repeats"] == "0"
    assert params(tree, "bean")["bean_stitch_repeats"] == "1"
    narrow, mid, wide = params(tree, "narrow"), params(tree, "mid"), params(tree, "wide")
    assert narrow["satin_column"] == "True" and "center_walk_underlay" in narrow and "contour_underlay" not in narrow
    assert "contour_underlay" in mid and "zigzag_underlay" not in mid
    assert "contour_underlay" in wide and "zigzag_underlay" in wide  # stroke-width inherited from group style
    assert wide["max_stitch_length_mm"] == "7"


def test_fill_plus_stroke_is_split_and_digitised_shapes_are_left_alone(tree):
    circles = tree.getroot().findall(d.SVG + "circle")
    assert len(circles) == 2
    assert "row_spacing_mm" in params(tree, "both") and "stroke:none" in circles[0].get("style")
    assert circles[1].get(d.IS + "satin_column") == "True"
    assert params(tree, "done") == {"satin_column": "True"}


def test_zari_colours_get_zari_settings_and_fills_are_flagged():
    t = ET.ElementTree(ET.fromstring(ART.replace("stroke:#000", "stroke:#D4AF37").replace("fill:#c00", "fill:#d4af37")))
    notes = d.apply_profile(t, "cotton", ["#d4af37"])
    assert params(t, "thin")["running_stitch_length_mm"] == "2.0" and params(t, "thin")["ties"] == "0"
    assert params(t, "thin")["lock_start_scale_mm"] == "1.2"
    assert params(t, "mid")["zigzag_spacing_mm"] == "0.3" and params(t, "mid")["ties"] == "0" and params(t, "mid")["trim_after"] == "True"
    assert params(t, "fill")["ties"] == "0" and any("'fill'" in n and "open net" in n for n in notes)
    assert "ties" not in params(t, "both")  # #0c0 fill is not zari; its #D4AF37 stroke twin is
    twin = t.getroot().findall(d.SVG + "circle")[1]
    assert twin.get(d.IS + "ties") == "0" and twin.get(d.IS + "lock_end_scale_mm") == "1.2"


def test_document_metadata(tree):
    meta = tree.getroot().find(d.SVG + "metadata")
    assert meta.find(d.IS + "min_stitch_len_mm").text == "0.6"
    assert meta.find(d.IS + "min_satin_stroke_width_mm").text == "1.45"


def pattern(cmds):
    p = pe.EmbPattern()
    for i, c in enumerate(cmds):
        p.add_stitch_absolute(c, i * 20, 0)
    return p


def test_add_trims_only_where_missing():
    S, J, T = pe.STITCH, pe.JUMP, pe.TRIM
    fixed, added = d.add_trims(pattern([S, S, J, J, S, S, T, J, S, pe.END]))
    cmds = [s[2] & pe.COMMAND_MASK for s in fixed.stitches]
    assert added == 1 and cmds == [S, S, T, J, J, S, S, T, J, S, pe.END]


def test_check_flags_short_stitches_and_hoop():
    p = pe.EmbPattern()
    for x in [*range(0, 220, 20), 203, *range(223, 383, 20), 1363]:  # 0.3 mm stitch mid-run, then a 98 mm one
        p.add_stitch_absolute(pe.STITCH, x, 0)
    p.add_stitch_absolute(pe.TRIM, 1363, 0)
    p.add_stitch_absolute(pe.STITCH, 1366, 0)  # 0.3 mm tie stitch next to a trim: covered by machine locks
    facts, problems = d.check(p, hoop="90x90")
    assert facts["longest_stitch_mm"] == 100.0 and facts["short_tie_stitches"] == 0
    assert any("inside sewing runs" in m for m in problems) and any("does not fit" in m for m in problems)


@pytest.mark.skipif(not os.path.exists(d.INKSTITCH), reason="Ink/Stitch binary not installed")
def test_text_end_to_end(tmp_path):
    d.main(["text", "AB", "--height", "10", "-o", str(tmp_path / "ab")])
    body = (tmp_path / "ab.dst").read_bytes()[512:]
    runs, n, sewing = [], 0, False
    for i in range(0, len(body), 3):
        is_jump = (body[i + 2] & 0xC0) == 0x80
        sewing = sewing or (body[i + 2] & 0xC0) == 0 and body[i:i + 2] != b"\0\0"
        if not sewing:
            continue  # the move from the origin to the first stitch is not a trim
        if is_jump:
            n += 1
        elif n:
            runs.append(n)
            n = 0
    assert runs and min(runs) >= d.PROFILE["machine"]["c01_trim_jumps"]  # every move is a trim
    facts, problems = d.check(pe.read(str(tmp_path / "ab.dst")))
    assert problems == [] and abs(float(facts["size_mm"].split(" x ")[1]) - 10) < 0.5


def test_backneck_border_fits_frame_and_rejects_shallow_necks(tmp_path):
    import re
    import backneck
    out = tmp_path / "bn.svg"
    backneck.main(["--width", "170", "--depth", "140", "-o", str(out)])
    nums = [float(v) for v in re.findall(r"(-?\d+\.\d+),(-?\d+\.\d+)", out.read_text()) for v in v]
    xs, ys = nums[0::2], nums[1::2]
    assert max(xs) - min(xs) < 250 and max(ys) - min(ys) < 170  # inside the 270 x 170 stitch field of the 300 x 200 frame
    assert abs(max(xs) + min(xs)) < 0.5                          # left and right halves mirror each other
    assert min(ys) >= 9.9                                        # stays clear of the shoulder seam
    with pytest.raises(SystemExit):
        backneck.main(["--width", "170", "--depth", "80", "-o", str(out)])


def test_trim_after_mark_keeps_profile():
    tree = ET.ElementTree(ET.fromstring(
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkstitch="http://inkstitch.org/namespace" width="20mm" height="20mm" viewBox="0 0 20 20">'
        '<path d="M 2 10 L 18 10" style="fill:none;stroke:#d4af37;stroke-width:2" inkstitch:trim_after="True"/></svg>'))
    d.apply_profile(tree, "cotton", ["#d4af37"])
    el = tree.getroot()[0]
    assert el.get(d.IS + "trim_after") == "True" and el.get(d.IS + "satin_column") == "True" and el.get(d.IS + "ties") == "0"


def test_trace_art_blue_disc_with_gold_ring(tmp_path):
    """trace_art: a gold-ringed blue disc becomes one blue fill and one closed zari line around it."""
    import cv2
    import numpy as np
    import trace_art
    img = np.full((400, 400, 3), 255, np.uint8)
    cv2.circle(img, (200, 200), 120, (163, 94, 34), -1)   # blue (BGR)
    cv2.circle(img, (200, 200), 120, (65, 175, 213), 6)   # thin gold ring
    p = tmp_path / "disc.png"
    cv2.imwrite(str(p), img)
    fills, zari, W, H = trace_art.trace(str(p), 50)
    assert [n for n, polys in fills.items() if polys] == ["blue"]
    (ring, width), = zari
    assert ring.is_closed and 120 < ring.length < 170 and width == trace_art.ZARI_W  # 1.2 mm ring: raised to the minimum
    fills, zari, W, H = trace_art.trace(str(p), 50, [(0, 0, 60, 60)])                 # marked as a solid gold part
    assert zari == [] and fills["goldfill"]


def test_one_line_zari_at_satin_minimum_sews_as_satin(tmp_path):
    """P-06: a 1.5 mm traced polyline sewed as running stitch; at the satin minimum it must sew as satin."""
    pts = " L ".join(f"{x},{10 + 3 * math.sin(x / 4):.2f}" for x in range(2, 39))
    (tmp_path / "z.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40mm" height="20mm" viewBox="0 0 40 20">'
                                    f'<path d="M {pts}" style="fill:none;stroke:#d4af37;stroke-width:1.5"/></svg>')
    d.main(["svg", str(tmp_path / "z.svg"), "--fabric", "cotton", "--zari", "#d4af37", "-o", str(tmp_path / "z")])
    stitches = [s for s in pe.read(str(tmp_path / "z.dst")).stitches if s[2] == pe.STITCH]
    assert len(stitches) > 150  # running stitch at 2 mm would be about 20
    assert (tmp_path / "z.png").stat().st_size > 0


def test_fit_check_measures_lines_dots_and_gaps(tmp_path):
    import cv2
    import numpy as np
    import fit_check as fc
    img = np.full((1000, 1000, 3), 255, np.uint8)                  # RGB, art 100..899 px tall -> 0.1 mm/px at 80 mm
    img[100:900, 194:206] = (60, 42, 17)                            # gold line 0.8 mm with 0.2 mm dark edges
    img[100:900, 196:204] = (213, 175, 65)
    for x, r in ((500, 14), (534, 14), (700, 8)):                   # two 2.8 mm dots 0.6 mm apart, one 1.6 mm dot
        cv2.circle(img, (x, 500), r, (60, 42, 17), -1)
        cv2.circle(img, (x, 500), r - 4, (241, 230, 204), -1)
    r = fc.measure(img, 80.0)
    rep = fc.report(r, 80.0)
    assert abs(rep["mm_per_px"] - 0.1) < 0.001
    assert abs(rep["gold_line_core_mm_p10_p50_p90"][1] - 0.8) < 0.15
    assert abs(rep["gold_line_seen_mm_p10_p50_p90"][1] - 1.2) < 0.15
    assert rep["gold_line_length_mm"]["bolder"] > 70                # 1.2 mm as seen: a 1.6 mm satin is bolder
    sizes = sorted(d["d_sewn"] for d in r["dots"])
    assert len(sizes) == 3 and abs(sizes[0] - 1.6) < 0.3 and all(abs(s - 2.8) < 0.3 for s in sizes[1:])
    assert rep["dots"]["under_min"] == 1 and rep["dots"]["gap_under_min"] == 2


def test_redraw_outline_fits_smooth_curves_with_corners_only_at_corners():
    import cv2
    import numpy as np
    import redraw as rd
    img = np.full((800, 800, 3), 255, np.uint8)                    # 0.1 mm/px at 60 mm (art 100..699)
    for draw in (lambda c, t: cv2.circle(img, (250, 400), 150 - t, c, -1, cv2.LINE_AA),
                 lambda c, t: cv2.rectangle(img, (450 + t, 100 + t), (699 - t, 699 - t), c, -1)):
        draw((60, 42, 17), 0)                                       # dark edge, gold band, dark edge, blue inside
        draw((213, 175, 65), 3)
        draw((60, 42, 17), 13)
        draw((34, 94, 163), 16)
    r = rd.outline_layer(img, 60.0)
    rd.rails(r)
    chk = rd.checks(r)
    assert chk["pass"] and abs(r["W"] - 1.6) <= 0.15                # band = 16 px = 1.6 mm
    corners = sorted(p["corners"] for p in chk["paths"])
    assert corners == [0, 4]                                       # circle: none; square: its 4 corners
    assert all(p["dev_max_mm"] < 0.1 and p["kinks"] == 0 for p in chk["paths"])


def test_redraw_parts_follow_lines_and_join_t_junction():
    import cv2
    import numpy as np
    import redraw as rd
    img = np.full((600, 600, 3), 255, np.uint8)                    # 0.1 mm/px at 40 mm (art 100..499)
    img[100:500, 100:500] = (34, 94, 163)                           # blue panel
    tee = (((120, 300), (480, 300)), ((300, 120), (300, 300)))      # a T: horizontal, and a line ending on it
    for colour, width in (((60, 42, 17), 16), ((213, 175, 65), 10)):   # 1.6 mm seen: dark edges, then gold on top
        for a, b in tee:
            cv2.line(img, a, b, colour, width)
    none = np.zeros(img.shape[:2], bool)
    parts = {"bar": {"type": "line", "lines": [[[125, 300], [475, 300]]]},
             "stem": {"type": "line", "lines": [[[300, 125], [300, 280]]]}}
    res = rd.parts_layer(img, 40.0, parts, none, none.astype(np.uint8), 1.6)
    chk = rd.parts_checks(res)
    assert chk["pass"]
    stem = chk["parts"]["stem"]["paths"][0]
    assert stem["ends"][1] == "joined" and stem["dev_max_mm"] < 0.15
    end = res["parts"]["stem"]["paths"][0]["pts"][-1]
    assert 300 <= end[1] <= 300 + 0.3 / 0.1 + 1                     # reaches the bar's centre, 0.3 mm past it


def test_redraw_main_guard_is_last():
    # functions appended after the guard are missing when the tool runs from the command line
    from pathlib import Path
    src = (Path(__file__).parent / "redraw.py").read_text().rstrip()
    assert src.endswith('if __name__ == "__main__":\n    main()')


def test_redraw_pearls_are_even_true_circles():
    import numpy as np
    import redraw as rd
    mm = 0.1
    pts = [[100 + 30 * i, 200 + 0.002 * (30 * i - 150) ** 2] for i in range(11)]  # a gentle arc (25 mm radius)
    cs, curve = rd.pearl_row(pts, 2.5, mm)
    gaps = np.hypot(*np.diff(cs, axis=0).T) * mm - 2.5
    assert gaps.min() >= rd.DOT_GAP_MM - 0.01 and np.ptp(gaps) < 0.1      # even spacing, not touching
    assert np.allclose(cs[0], pts[0], atol=2) and np.allclose(cs[-1], pts[-1], atol=2)   # end pearls kept
    ring = rd.sample_segs(rd.circle_segs(cs[3], 12.5))
    r = np.hypot(*(ring - cs[3]).T)
    assert np.abs(r - 12.5).max() < 0.05                              # a true circle (Bezier error < 0.005 mm)


def test_redraw_ellipse_ring_fits_within_tolerance():
    import numpy as np
    import redraw as rd
    mm = 0.1
    c = np.array([300.0, 300.0])
    q = rd.ellipse_pts(c, 50, 38, 30)
    dense = rd.sample_segs(rd.closed_fit(q, mm))
    q = rd.ellipse_pts(c, 50, 38, 30, 5000)                           # the true ellipse, finely
    from scipy.spatial import cKDTree
    assert cKDTree(q).query(dense)[0].max() * mm < 0.05 and cKDTree(dense).query(q)[0].max() * mm < 0.05


def test_colour_picture_splits_two_colours_at_a_dark_line():
    import cv2
    import numpy as np
    import redraw as rd
    img = np.full((600, 600, 3), 255, np.uint8)
    cv2.rectangle(img, (100, 100), (500, 500), (60, 42, 17), -1)          # dark edge, gold band, dark edge
    cv2.rectangle(img, (103, 103), (497, 497), (213, 175, 65), -1)
    cv2.rectangle(img, (116, 116), (484, 484), (60, 42, 17), -1)
    cv2.rectangle(img, (119, 119), (298, 481), (120, 19, 38), -1)         # maroon | dark line | blue
    cv2.rectangle(img, (304, 119), (481, 481), (34, 94, 163), -1)
    r = rd.outline_layer(img, 60.0)
    band, _ = rd.rails(r)
    res = rd.parts_layer(img, 60.0, {}, band, rd.outline_centre(r, r["band_all"]), r["W"])
    pic, rep, small = rd.colour_picture(img, r, res)
    assert rep["fills"]["maroon"] == 1 and rep["fills"]["blue"] == 1 and rep["too_small"] == 0
    left, right = pic[600, 400], pic[600, 800]                             # S = 2
    assert left[2] > left[0] and right[0] > right[2]                       # magenta-ish left, blue right (BGR)


def test_stitch_part_splits_sharp_corners_and_makes_satin_dots():
    import numpy as np
    import stitch_part as sp
    mm = 0.1
    ell = np.r_[np.c_[np.linspace(0, 100, 101), np.zeros(101)], np.c_[np.full(100, 100), np.linspace(1, 100, 100)]]
    assert len(sp.split_sharp(ell, mm)) == 2                          # a right angle: two satins
    arc = np.c_[np.cos(np.linspace(0, 1.5, 200)), np.sin(np.linspace(0, 1.5, 200))] * 300
    assert len(sp.split_sharp(arc, mm)) == 1                          # a smooth curve stays one
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    d = sp.solid_satin(np.c_[50 + 15 * np.cos(t), 50 + 15 * np.sin(t)], 8)
    subpaths = d.count("M ")
    assert subpaths >= 4                                              # two rails + rungs
