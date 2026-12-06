"""Print a DST file's stats and save a preview PNG next to it.

Usage: python tools/dst_inspect.py path/to/design.DST
Needs: pip install pyembroidery
"""
import sys
from collections import Counter

import pyembroidery as pe

NAMES = {pe.STITCH: "stitch", pe.JUMP: "jump", pe.TRIM: "trim", pe.STOP: "stop",
         pe.END: "end", pe.COLOR_CHANGE: "color_change",
         pe.SEQUIN_MODE: "sequin_mode", pe.SEQUIN_EJECT: "sequin_eject"}

path = sys.argv[1]
d = pe.read(path)
x0, y0, x1, y1 = d.bounds()
counts = Counter(NAMES.get(s[2] & pe.COMMAND_MASK, str(s[2])) for s in d.stitches)
print(f"file:     {path}")
print(f"colours:  {d.count_color_changes() + 1}")
print(f"size:     {(x1 - x0) / 10:.1f} x {(y1 - y0) / 10:.1f} mm")
print(f"commands: {dict(counts)}")
out = path.rsplit(".", 1)[0] + ".png"
pe.write_png(d, out)
print(f"preview:  {out}")
