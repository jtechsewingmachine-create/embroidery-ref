# Pending tests and open questions

Things not yet proven on the machine. Run them when there is time or when an order needs them; record each
result in the Audit Log (and the Test Log) and update this list. Last updated 15 Dec 2026 (A-092).

| ID | What to test | Why it is open | How | Passes when |
| --- | --- | --- | --- | --- |
| PT-1 | Thread-break fixes (P07FULL2, A-088) | P-07 passed on the owner's call without sewing them (A-091) | Sew P07FULL2, or watch the first real order: zari block at 450-500, note needle + stitch number at any break | no break on needles 1, 3, 5, 12; zari breaks only from tension or speed |
| PT-2 | A fresh AI session can follow the playbook | the playbook was written by the session that made P-07 | Start a new design in a new chat with only "Read CLAUDE.md and start a new order" + the photo | it follows the steps without being told; gaps it hits are added to the playbook |
| PT-3 | A second kind of motif (lotus, temple band, neck vine) | only the peacock has been made by this method | first order with that motif | passes the sew-out in at most two rounds |
| PT-4 | Several motifs in one design | the compose tool is not built (playbook section 7) | first order with several motifs: build it then | one DST, each needle once per hooping, fits 270 x 170 mm, sews clean |
| PT-5 | Colours other than the peacock's | colours are fixed in `trace_art.PALETTE` | first design with orange, purple, two greens, etc. | colours read from the picture and matched to the shop's cones |
| PT-6 | Silk / art silk (B-02) | only cotton is calibrated (A-054, A-057) | the B-02 swatch on an offcut before the first silk order | no puckering, satins and fills cover |
| PT-7 | Polyester (B-03) | as PT-6 | the B-03 swatch | as PT-6 |
| PT-8 | Price per design | time per design is not known | log AI hours, rounds and machine time on each order | a price list per design size and weight |

Open questions about the machine (from CLAUDE.md): zari weight (no label); what C80 "Auto Jump Stitch Len" does
(the manual is silent); whether the controller accepts a DST with the extended header (thread colours).
