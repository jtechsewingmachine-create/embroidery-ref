"""Self-check: pyembroidery writes a TRIM as a run of jumps our controller reads as a trim.

The BECS-A15 trims after C01 consecutive jump codes (default 3, manual p.119).
DST has no trim code, so this must match pyembroidery's `trim_at` setting.
Usage: python tools/dst_trim_check.py [C01 value, default 3]
"""
import io
import sys

import pyembroidery as pe

c01 = int(sys.argv[1]) if len(sys.argv) > 1 else 3

p = pe.EmbPattern()
for x in (0, 20, 40):
    p.add_stitch_absolute(pe.STITCH, x, 0)
p.add_stitch_absolute(pe.TRIM, 40, 0)
for x in (40, 60, 80):
    p.add_stitch_absolute(pe.STITCH, x, 0)
p.add_stitch_absolute(pe.END, 80, 0)

buf = io.BytesIO()
pe.write_dst(p, buf, {"trim_at": c01})
body = buf.getvalue()[512:]
is_jump = [(body[i + 2] & 0xC0) == 0x80 for i in range(0, len(body), 3)]

runs, n = [], 0
for j in is_jump + [False]:
    if j:
        n += 1
    elif n:
        runs.append(n)
        n = 0

assert runs == [c01], f"expected one run of {c01} jumps for the trim, got {runs}"
print(f"OK: trim written as {c01} consecutive jumps (controller C01 = {c01})")
