"""Print a DST file's stats, a thread-break health check per colour block, and save a preview PNG next to it.

Usage: python tools/dst_inspect.py path/to/design.DST [--needles 4,3,1,12,...]
Needs: pip install pyembroidery numpy

Health check per colour block (A-088, playbook section 4):
  pieces     sewn runs (each one starts and usually ends with a trim: tails on the back)
  long       stitches over 4.6 mm (long blend satins broke needles 1 and 3)
  same_hole  stitches within 0.05 mm of the stitch two back (bean / tack passes; broke needles 5 and 12)
Targets: long under 1% of a blend block; same_hole only in bean-stitch dark-line blocks.
"""
import sys
from collections import Counter

import numpy as np
import pyembroidery as pe

NAMES = {pe.STITCH: "stitch", pe.JUMP: "jump", pe.TRIM: "trim", pe.STOP: "stop",
         pe.END: "end", pe.COLOR_CHANGE: "color_change",
         pe.SEQUIN_MODE: "sequin_mode", pe.SEQUIN_EJECT: "sequin_eject"}
LONG_MM, SAME_MM = 4.6, 0.05


def block_health(blk):
    """(stitches, pieces, long, same_hole) of one colour block; DST units are 0.1 mm."""
    a = np.array([(x, y, c & pe.COMMAND_MASK) for x, y, c in blk], float).reshape(-1, 3)
    stitches = pieces = long_ = same = 0
    for run in np.split(a, np.nonzero(a[:, 2] != pe.STITCH)[0]):
        q = run[run[:, 2] == pe.STITCH, :2] / 10
        stitches += len(q)
        if len(q) < 2:
            continue
        pieces += 1
        long_ += int((np.hypot(*np.diff(q, axis=0).T) > LONG_MM).sum())
        if len(q) > 2:
            same += int((np.hypot(*(q[2:] - q[:-2]).T) < SAME_MM).sum())
    return stitches, pieces, long_, same


def main(argv):
    path = argv[0]
    needles = argv[argv.index("--needles") + 1].split(",") if "--needles" in argv else None
    d = pe.read(path)
    x0, y0, x1, y1 = d.bounds()
    counts = Counter(NAMES.get(s[2] & pe.COMMAND_MASK, str(s[2])) for s in d.stitches)
    print(f"file:     {path}")
    print(f"colours:  {d.count_color_changes() + 1}")
    print(f"size:     {(x1 - x0) / 10:.1f} x {(y1 - y0) / 10:.1f} mm")
    print(f"commands: {dict(counts)}")
    print("block needle stitches pieces  long same_hole")
    for i, (blk, _) in enumerate(d.get_as_colorblocks()):
        n = needles[i] if needles and i < len(needles) else "-"
        print("%5d %6s %8d %6d %5d %9d" % (i + 1, n, *block_health(blk)))
    out = path.rsplit(".", 1)[0] + ".png"
    pe.write_png(d, out)
    print(f"preview:  {out}")


if __name__ == "__main__":
    # self-check: a 5 mm stitch is long, a there-and-back stitch lands in the same hole
    assert block_health([(0, 0, pe.STITCH), (50, 0, pe.STITCH), (0, 0, pe.STITCH)]) == (3, 1, 2, 1)
    main(sys.argv[1:])
