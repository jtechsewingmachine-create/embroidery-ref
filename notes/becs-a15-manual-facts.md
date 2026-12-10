# BECS-A15 manual: facts that affect digitising

Source: Dahao BECS-A15 owner's manual, General Part, version 2020-04. Page numbers are the printed
page numbers (PDF page = printed page + 8). Parameter codes are the controller's own; our machine's
current values may differ from these factory defaults, so check the controller before relying on one.

| Fact | Value | Page |
| --- | --- | --- |
| Stitch range | 0.1 to 12.7 mm; smallest controllable step 0.1 mm | 6 |
| Pattern limits | 2 million stitches, 1,000 automatic colour changes per pattern | 3 |
| Memory | 800 patterns, 100 million stitches | 6 |
| Formats read / written | Reads DST, DSB, DSZ ("binary, ternary, Z-nary"); writes DSB only | 22, 4 |
| USB | FAT16/FAT32; DOS 8.3 names shown; 400 files per folder; no "$" in names | 129, 4 |
| C01 Jump & Trim | Default 3 jumps (no trim, 1 to 7): trims after this many consecutive jumps | 119 |
| C77 / C78 Filter short stitch | On; 0.5 mm (0.1 to 0.6). "Fit for high-speed machine using Dahao servo driver" | 116 |
| C80 Auto Jump Stitch Len | 6 mm (6 to 12). Meaning not explained in the manual: open question | 116 |
| C07 Max speed | 1,100 rpm (250 to 1,200) | 118 |
| C08 Shift stitch length | 3 mm: machine slows for longer stitches | 118 |
| C10 Jump stitch speed | 600 rpm | 118 |
| C20 Lock when trim | Yes | 120 |
| D49 / D48 Lock stitches before trim | 2 stitches, 0.7 mm | 120 |
| C19 / C21 Lock stitches after trim | 2 stitches, 0.6 mm | 119 |
| C11 / D04 After trim | 3 slow stitches at 80 rpm | 119 |
| C18 Trim length | 3 (1 to 8; 1 shortest, 8 longest). Our machine was found at 6 and set back to 3 (T-03, 10 Dec 2026) | 120 |
| C05 Value for thick cloth | 0 (0 to 3) | 119 |
| A02 / A03 On-machine rotate / scale | 0 to 89 deg; 50 to 200 % (does not recalculate density) | 116 |
| Satin stitch adjustment | X / Y adjust values on a stored pattern | 55 |
| Colour-change order | Needle bar per colour lump set on the controller and saved with the pattern | 33-35, 4 |
| Auto trim | At end of embroidery or at colour change | 6 |
| Frames | 550x375 (430x260), 290x290 (230x230), 200 (150), 150 (100), 120 (90), 90 (40) | 135 |

Other useful pages: basic procedure p.15, frame origin p.63-65, position limits p.130,
quick guide p.136-137, brake adjustment p.40 (must do on a new machine), parameter list p.116-128.
