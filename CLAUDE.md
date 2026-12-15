# AI Embroidery Digitising Project: start here

Any AI session working on this project reads this file first.

## What we are building

A written, tested setup that lets an AI turn a customer's idea (photo, sketch, or a few answers)
into a machine-ready DST file for our Champion 12-needle embroidery machine, at a quality we can sell.

Scope (owner, 8 Dec 2026, Audit Log A-047): blouses only (saree blouses). Fabrics: cotton, silk (incl. art silk)
and polyester, plus blends of these. Caps, T-shirts, polos, fleece and other garments are out of scope.

## Where everything lives

| Part | Where |
| --- | --- |
| Plan, Knowledge Base, Audit Log, Test Log, Workflow (order steps, customer questions, limits) | Claude Doc "AI Embroidery Digitising Project": https://claude.ai/artifact/WWhdw3YCaXvJMezGKJbqpf |
| Toolkit code, sample files, this handoff | This repo |
| Machine photo, parts and specs | `notes/machine.md` |
| Machine manual | Not stored here (the repo is public; add it under `manual/` once the repo is private). Official download: https://www.dahaobj.com/content/details89_509.html (BECS-A15 owner's manual, General Part, version 2020-04). Ask the owner to attach the PDF if you need it. |

## Session start routine

1. Read this file.
2. Open the Claude Doc: read the Plan tab, the latest Audit Log rows, and the latest Test Log rows.
3. State which segment we are in and the next step before doing anything.
4. If PR #13 (branch `p04-peacock-sample`) is not merged yet, work on that branch: it holds P-04 to P-06, trace_art.py,
   the thread-width preview and the satin-minimum fix. `main` does not.

## Next session: start here (12 Dec 2026)

The owner rejected P-06 (A-075): lines broken at crossings, wobbly curves, uneven or missing dots, cut borders, wrong
line widths. Cause: `trace_art.py` traces pixels; professional digitisers redraw each part by hand over the picture.
The task now is to redo the owner's ChatGPT peacock (`samples/reference/p06_chatgpt_peacock.png`) so the shapes, lines
and fine texture match the picture closely. Colours may change; shape accuracy may not. The owner wants slow,
step-by-step work with checks, many rounds if needed, not a fast result.

Redraw workflow (A-075). Do one step, show the owner, wait for his OK, then go on:

1. Size and fit. Ask the owner for the final size first (suggested about 150 mm tall; stitch field 270 x 170 mm).
   At that size, mark on the picture every place too fine to sew: lines under 1.5 mm (zari satin minimum; the
   picture's gold lines are about 1 mm at 160 mm tall), dots under about 2.5 mm, gaps under about 1 mm. Send the marked
   picture with the proposed fix for each (bolder line, fewer pearls, merged detail) or propose regenerating the
   ChatGPT picture with size rules in the prompt.
2. Redraw as clean vector objects, in layers: (a) outer outline, (b) main parts: head, neck, body, wing, tail, branch,
   (c) inner parts: chest bands, wing scales, wing feathers, tail feathers, (d) small details: pearls, drops, eye,
   flowers. Rules: smooth Bezier curves (fit curves to the picture's lines, then clean them; never use raw pixel
   skeletons as stitch paths); one width per line type; gold lines as two-rail satin columns with rungs, or one-line
   strokes over 1.5 mm; lines that meet are joined on purpose with a small overlap; repeated items (pearls, scales,
   feather eyes) drawn once and copied so size and spacing are even; dots as true circles on a path.
   After each layer: render the redraw over the picture and send the overlay; check automatically that lines stay
   within about 0.3 mm of the picture, no joint is open, no curve has a kink, no line is under the allowed width, no dot
   is too small.
3. The owner approves a clean colour picture of the full redraw before any stitch file.
4. Stitch planning per part (order, satin direction, joins, trims), checked in the thread-width preview at zoom; then
   the owner sews one part (head and neck) first, sends photos, then the full design.

Progress: step 1 sent 13 Dec 2026 at 150 mm tall (the suggested size; the owner left the size to us), A-076:
`samples/redraw/p07_step1_150mm_*`; owner said "continue" (fixes taken as agreed). Step 2(a) outer outline sent 13 Dec
(A-077): `toolkit/redraw.py outline`, `samples/redraw/p07_layer_a_outline*`: silhouette as Beziers within 0.065 mm,
94 corners, outline satin 1.6 mm (picture's median), solid-gold edges (crest stems, beak, feet, branch, scrolls) left
for layer (b); fix 9 dropped (the belly-branch slit stays 1.4-2.1 mm). Owner said "continue".
Step 2(b1) peacock main parts sent 13 Dec (A-078): `redraw.py parts --parts samples/redraw/p07_parts_b1.json`,
`samples/redraw/p07_layer_b1_main*`: lines are traced through clicked points (the parts JSON), one width per part
(wing outline 2.4 as drawn, wing lower edge 1.8, others 1.6), ends joined to the nearest line with 0.3 mm overlap or
tapered where the picture tapers; the beak is a shape (fenced by a clip loop). The layer (a) outline now runs the full
ring; layer (b) parts are drawn over it where they take over. Owner said "yes continue".
Step 2(b2) branch sent 13 Dec (A-079): `--parts p07_parts_b1.json --parts p07_parts_b2.json` (earlier files are context),
`samples/redraw/p07_layer_b2_branch*`: feet + branch base = one shape in a clip loop, dark toe lines kept as gaps
(the beak now keeps its mouth line and nostril the same way); other stems and scroll curls found automatically
(`auto_strokes`: good continuation at junctions; rings and junction hooks dropped) with two clicked overrides; strokes
keep the picture's width (min 1.6) and taper where it tapers; clicked lines trace the uncut skeleton. Owner: "yes continue".
Step 2(c) inner parts sent 13 Dec (A-080): `--parts b1 --parts b2 --parts p07_parts_c.json`, `samples/redraw/p07_layer_c_inner*`:
chest bands, wing scales + feathers, tail feathers as "inner" parts (auto strokes, one width 1.6); the tail's feather eyes
fenced off (`skip_around` ivory+blue grown 2.2 mm) so eye rings wait for (d); tapers capped at 3 mm (a thin line is bolded,
not tapered). Deviation is now measured against every gold centre line, and auto strokes use the uncut skeleton (the cut
one shifted centres up to 0.66 mm); b2 regenerated (one stem re-added by click). One tail point at 0.308 mm (tight bend).
Owner: "yes continue". Step 2(d1) chest pearls and drops sent 13 Dec (A-081): `p07_parts_d1.json` (types "pearls", "drops"),
`samples/redraw/p07_layer_d1_pearls_drops*`: 6 rows + 1 single = 33 pearls (was 47), true circles on each row's curve,
ends kept, even spacing, gap >= 1.03 mm, sizes 2.5/2.8/3.0; single rows centred between lines, the lower double row
staggered (bricks) on its own curves; drops = one gold teardrop template per set (band 6, lower 3) copied and turned,
shape within 0.13 mm of each picture drop. Open: 4 pearls run 0.31-0.37 mm under a band line (limit 0.3; neck row has
1.73 mm of room). Owner: "yes continue" (the 4 pearls accepted as they are).
Step 2(d2) details sent 13 Dec (A-082): `p07_parts_d2.json` (types "eyes", "head_eye", "ring"), `samples/redraw/p07_layer_d2_details*`:
12 feather eyes (not 15): one eye shape (median ring ratio, blue place and size) copied onto each eye and scaled to that
eye's picture size (8.75 to 11.52 mm long; the picture grows them toward the tail tip; one fixed size missed by 0.6 mm),
size within 0.06 mm, axis turned toward the blue so all copies agree; outer ring gold line 1.6, blue disc >= 2.7 seen
(min 2.91), zari running ring 0.25 mm round the blue. Head eye: almond = filled outline (within 0.06 mm), iris 3.0 mm,
lid one running line. Flower centres: gold ring + ivory dot 2.82 / maroon dot 2.5 (was 2.36). Paisley cream ring.
Wing top at 2.4 mm like the wing outline (new `"width"` on a line part). Gold still undrawn after (c) found by a
leftover check and drawn: 6 short wing-scale arcs (clicked), cheek and thigh crescents (shapes). Left undrawn on purpose:
pieces under 1 mm² (petal-joint wedges round the left flower, two branch junction specks). Layer checks pass; earlier
layers keep their known misses (4 pearls, one tail point 0.308 mm). Next: step 3, a clean colour picture of the whole
redraw for the owner's approval. Owner: "yes continue" (eyes scaled to each picture eye accepted).
Step 3 colour picture sent 13 Dec (A-083): `redraw.py parts ... --colour [--edge feet]`, `samples/redraw/p07_step3_*`:
every part drawn as vectors (cairo, 2x) in thread colours; fills = the areas the lines close, coloured by the picture's
main colour there (details and the chest pearls left out of the count; two colours that meet at a dark line only, e.g.
belly maroon / thigh blue, two-tone leaf, are split at that line's middle); maroon shown as magenta (thread rule).
The picture showed two weak spots in approved layers, now redrawn: feet (b2) were one blob -> `"pieces": true` shape =
the picture's gold cut by its dark lines (each foot with toes, each claw, branch bits; no outline ring over them; clicked
toe strokes were tried and merged); left flower lost its petals -> six gold wedges (d2 `flower_left_petals`), the flower
ring kept out of the branch's auto strokes (`drop`). Feet options for the owner: A gaps show the cloth, B dark brown
edge like the picture (`--edge feet`). 101 fills (ivory 14, maroon 25, blue 9, green 53); 3 too small to sew as fill
(gap between lower toes 2.2 mm2, two tail slivers 0.3 mm2) to merge in step 4. Owner: "yes continue" (no answer on
A/B or maroon/magenta: B and magenta kept as shown; ask again before the body/feet part).
Step 4 head and neck sent 13 Dec (A-084): `toolkit/stitch_part.py` (part JSON `samples/redraw/p07_part_headneck.json`
= clip polygon) -> `samples/output/P07HEAD.dst` (34.2 x 58.4 mm, 4,386 stitches, 6 colours: blue, ivory, magenta,
dark brown, gold blend, zari; 26 trims). Rules in stitch_part's docstring: fills from step 3's fill_regions (cut 0.3 mm
inside details on top); solids up to 5 mm wide (dots, pearls, iris, eye white, crescents, beak halves) as satin columns
split at their two farthest points; holes under 2 mm2 closed (nostril); a slit hole (mouth) opened to the edge by the
shortest cuts; satin lines split at turns over 60 deg (the crest base fanned) and stopped 0.4 mm inside the line they
meet; the outline sewn last, off solid parts (beak) as in the step 3 picture; trims after every dot. Ink/Stitch v3.3.0
now installed here (all 21 tests pass). digitise.preview had cairo's mitre joins: every sharp satin turn drew a false
2 mm spike (also in the P-06 previews); now round joins. Known differences from the picture: crest blue centres 1.9 mm
(picture 2.4), beak mouth line faint, neck pearls partly under the chest line.
Owner (13 Dec, on the stitch preview): "small error in the beak but fine overall; still much work on the head: outline,
eyes". Answers: dark lines "same as shown in image, whole body; head only for now is fine"; eye shine "yes".
A-085: part JSON `"dark_lines": true` -> dark brown bean stitch (1.2 mm, sewn last, each trimmed): round every gold part
0.35 mm out (holes under 6 mm2 skipped), the picture's dark lines away from gold (eye outlines, iris ring; gold specks
from antialias removed first), thin colour lines inside a detail (eye's maroon liner, magenta), own rims on drawn
pearls (single run), beak holes sewn closed with the nostril loop and mouth centre line on top (beak = one satin),
eye shine = 0.8 mm ivory tack x5. P07HEAD now 34.4 x 58.6 mm, 5,967 stitches, 7 colour blocks (ivory twice), 74 trims.
Open: crest stems at 1.6 mm zari fill the narrow gaps between them (picture stems ~1 mm).
Owner (13 Dec evening): "a bit of imperfection in the eyes, rest is okay... now it's better, continue".
A-086: eye outlines from the redraw's own smooth shapes (detail rims: almond, iris, flower dots, pearls), picture lines
smoothed more; gold edges as single running 0.1 mm off the gold (bean beside the gold made every line ~1.4 mm wider);
dark lines sewn nearest-first, trimmed only when the next starts > 1 mm away; zari lines and then the outline sewn
nearest-first; details sewn after all fills (`_d` groups: a fill after a detail shrank the tail's blue eye centres);
eye zari ring kept with dark lines on; satin pieces cut at a corner run on W/2 (feather tips showed cloth); satin stubs
shorter than their width dropped (a 0.7 mm one broke Ink/Stitch); rungs cross the rails. `samples/redraw/p07_part_full.json`
-> `samples/output/P07FULL.dst`: 122.8 x 150.2 mm, 51,645 stitches (zari 25,9xx), 10 colour blocks (7 threads), 501 trims,
2 satin stitches 7.38 mm (split 7). P07HEAD rebuilt the same way (5,317 stitches, 49 trims). Weak point: the whole design
reads heavier in gold than the picture (every line 1.6 mm zari + dark edge vs the picture's ~1.0 mm gold + 0.37 dark);
options for the owner: 165 mm tall (field is 170), or thinner gold for inner details.
Owner (13 Dec night): "much better"; wants the drops ivory inside (as the picture) and the moon under the belly pearl.
A-087: drops = ivory satin, then a gold blend bean ring 0.3 mm inside the edge (sewn over it), dark edge outside;
picture gold pieces too thin for satin that no part draws (0.8-4 mm2, under 1 mm wide: the moon) = gold blend bean
along the centre line + a dark single-run edge; the moon was a 1.6 mm bar from (c), now left out there (`drop` in
p07_parts_c.json chest_bands). P07FULL 52,074 stitches, 511 trims; P07HEAD unchanged (5,317). Next: owner sews P07HEAD,
decides the gold weight (165 mm or thinner inner lines) before P07FULL is sewn.
A-088 (15 Dec): owner sewed P07FULL: front close to the picture; threads broke on needles 1, 2, 5, 12; back messy.
Causes in the file: blend satins 4-5 mm (needle 1 magenta, needle 3 green), gold blend bean (21% of needle 5's stitches
re-entered a hole), 14 five-pass "eye shine" tacks on light specks (needle 12; only the head eye should have one).
Fixes in stitch_part.py: solids split at 4.5 mm (random phase), gold blend lines single pass, eye shine only inside the
head eye (3 passes), dark gold edges not split at corners (353 -> 108 pieces). P07FULL2.dst: 52,072 stitches, satins
over 4.6 mm on needle 3 204 -> 37, needle 1 91 -> 20, needle 5 120 -> 20; needle 5 same-hole 366 -> 74. Zari (needle 2)
unchanged: its breaks are speed/tension/thread, not stitch shape. Next: owner sews P07FULL2 (zari block slower).

Lessons from P-06 that still hold: a one-line stroke of exactly 1.5 mm sewed as running stitch (fixed in digitise.py,
A-074); always check the DST itself, not only the preview (measure stitch counts per colour; satin lines have many
short zigzag stitches); hand-built two-rail satins without rungs fanned out at every bend; maroon thread disappears
on red cloth (use magenta); zari fills are not allowed (A-051), so solid gold parts are gold blend fill.
Customer reference photos (Instagram screenshots) are not in this repo because the repo is public: ask the owner to
attach them when a segment needs them.

## Working rules

- Every Knowledge Base rule cites its source: a manual page, a documentation link, or a test ID.
- When sources disagree, record both and settle it with a stitch test. Our test results beat outside sources.
- Every decision or finding goes into the Audit Log: date, area, what, why, evidence, status
  (Active / Discarded / Superseded). Rows are never deleted.
- Research continues until a topic is fully covered, not nearly covered. Gather widely, then filter.
  If a source cannot be fetched, ask the owner to download and attach it.
- Do not guess machine facts. Check the manual or ask.

## Segments

0. Setup: done (6 Dec 2026)
1. Research: Knowledge Base v1 with sources, Audit Log started: done 6 Dec 2026 (owner approved)
2. Toolkit v1: artwork in, DST and preview out, built on open-source engines (Ink/Stitch, pyembroidery): done 9 Dec 2026 (G-01, G-02 passed)
3. Calibration: cotton done 9 Dec 2026 (B-01, S05LINE, S-13; values in `toolkit/profile.json`); silk and polyester
   runs (B-02, B-03) deferred until offcuts are available (A-054, A-057)
4. Pilot designs: blouse work (back-neck border, sleeve border, small motif), then a customer-style order:
   reference screenshot + description -> questions -> sample design -> approval -> DST (A-068, Workflow tab)  <- NOW
   (now: redo the ChatGPT peacock with the redraw workflow, A-075; see "Next session: start here")
5. Workflow and live: customer Q&A form, runbook, first real orders

Each segment ends at a gate described in the Plan tab.

## Machine facts (BECS-A15 manual, 2020-04)

| Fact | Value | Manual page |
| --- | --- | --- |
| Machine | Champion single head, 12 needles | machine label |
| Controller | Dahao BECS-A15, touchscreen, set to English | cover, p.82 |
| Files it reads | DST, DSB, DSZ | p.22 |
| Files it writes | DSB | p.22 |
| Stitch length range | 0.1 mm to 12.7 mm | p.6 |
| Memory | 800 designs, 100 million stitches | p.6 |
| Common frame sizes listed | 550x375 mm (range 430x260), 290x290 (230x230), 200 (150), 150 (100), 120 (90), 90 (40) | p.135 |
| Trim trigger (C01) | Trims after 3 consecutive jumps (default); DST trims are jump runs | p.119 |
| Short-stitch filter (C77/C78) | Stitches under 0.5 mm are dropped (default) | p.116 |
| Machine lock stitches (C20 etc.) | 2 x 0.7 mm before and 2 x 0.6 mm after every trim | p.119-120 |

More digitising-relevant parameters with pages: `notes/becs-a15-manual-facts.md`.

Useful manual pages: basic embroidery procedure p.15, colour-change order p.33-35,
frame selection and origin p.63-65, automatic position limits p.130, quick guide p.136-137,
brake adjustment (must do on a new machine) p.40.

Owner's setup (A-048, A-053): cut blouse pieces before tailoring; threads: one silk-polyester blend and zari, on unlabelled cones;
needle 80/12 round point; a rectangular clamp frame, inside 300 x 200 mm (owner, 9 Dec 2026, A-060; use a 270x170 stitch field); no sheer fabrics.
The machine can take a sequin device but the owner does not have one: sequins are deferred to a later segment (A-049).

Open questions: zari weight (no label); what C80 "Auto Jump Stitch Len" does (manual is silent);
whether the controller accepts a DST with the extended header (thread colours).

## Decisions so far (copied into the Audit Log as A-001 to A-005 on 6 Dec 2026; the Audit Log is now the record)

| Date | Decision | Why |
| --- | --- | --- |
| 2026-12-05 | Output DST for our machine | Controller reads DST, DSB, DSZ (p.22); DST is the common exchange format |
| 2026-12-06 | Build on existing open-source engines, not from scratch | Fill, satin, underlay and pull compensation are already solved there |
| 2026-12-06 | Use legal software only (Ink/Stitch free; Wilcom/Hatch concepts from public docs) | Cracked software carries malware and legal risk |
| 2026-12-06 | Out of scope until tests pass: photo-realistic shading, text under about 5 mm, sequins | Hard to get right; outsource these meanwhile |
| 2026-12-06 | Code lives in this repo; writing lives in the Claude Doc | The AI forgets between sessions; files do not |

## Repo map

- `CLAUDE.md`: this handoff
- `tools/dst_inspect.py`: prints a DST file's stats and renders a preview PNG
- `tools/dst_trim_check.py`: self-check that pyembroidery writes a trim as C01 (default 3) consecutive jumps
- `tools/inkstitch_params.py`: lists every Ink/Stitch parameter and default from its source code
- `notes/inkstitch-params-v3.3.0.md`: that list for Ink/Stitch v3.3.0 (same on main, 5 Dec 2026)
- `notes/becs-a15-manual-facts.md`: controller facts and parameters that affect digitising, with manual pages
- `notes/machine.md` + `notes/machine-photo.jpg`: the machine itself: photo, parts, specs with sources, owner's setup
- `samples/reference/`: real DST files from outside digitisers, kept for study (`P_HAND.DST` is a sequin design);
  `p06_chatgpt_peacock.png` is the owner's ChatGPT peacock picture (the current redraw target)
- `toolkit/digitise.py`: text or SVG in, DST + preview PNG + colour list out, with a machine check; `toolkit/profile.json` holds the Knowledge Base starting values
- `toolkit/swatches.py`: builds the stitch-test swatches S-01 to S-12 into `swatches/` (key in `swatches/README.md`);
  `--blouse` builds the Segment 3 blouse pack (BLOUSE.dst: blend thread and zari tests in one hooping; S05LINE.dst; S13ZTEN.dst) into `swatches/blouse/`
- `toolkit/test_digitise.py`: tests (`python -m pytest toolkit -q`)
- `tools/install_inkstitch.sh`: installs the Ink/Stitch v3.3.0 Linux release to ~/.local/inkstitch (checksum-checked)
- `toolkit/backneck.py`: draws the U back-neck border for any neck width and depth (P-02)
- `toolkit/butta.py`: draws the paisley butta small motif, any size with --scale (P-03)
- `toolkit/peacock_neck.py`: P-04, bridal U back-neck border (peacocks, lotus, temple diamonds, pearl string) from a customer-style reference
- `toolkit/peacock_segment.py`: P-05, segment 1 of reference 1: one layered peacock (needs `pip install shapely`; front-to-back occlusion)
- `toolkit/fit_check.py`: redraw step 1 (A-075, A-076): marks every line, dot and gap in a flat artwork picture too fine
  to sew at a given height (marked PNG, 3x zooms, JSON); outputs for the peacock in `samples/redraw/`
- `toolkit/redraw.py`: redraw step 2 (A-075, A-077): `outline` = layer (a), the silhouette as smooth cubic Beziers
  (Schneider fit, corners only at real tips), outline satin rails at one width, overlay/zooms/SVG and checks
  (deviation, open joints, kinks); `parts` = layers (b)/(c): lines traced through clicked points in a parts JSON,
  joined to their neighbours; "strokes" parts found automatically in a region; solid shapes (beak, feet) in a clip loop
- `toolkit/stitch_part.py`: redraw step 4 (A-084): one part of the approved redraw (clip polygon in a part JSON) ->
  stitch SVG (satin lines, satin columns, fills in sewing order) -> DST/preview through digitise.py
- `toolkit/trace_art.py`: P-06, flat artwork PNG (e.g. from ChatGPT, A-072) -> embroidery SVG: colour fills + zari outlines; then run digitise.py.
  Rejected for sellable work (A-075): use it only for a quick first look or to find colours and line positions
- `samples/output/SATTEST1.dst`, `SATTEST2.dst`: satin cross-line test T-01 (copy 1 with B30 on, copy 2 with B30 off)
- `swatches/blouse/SPACING.dst` (`swatches.py --spacing`): T-02, satin cross lines vs spacing 0.30/0.35/0.40, blend and zari
- `samples/artwork/`, `samples/output/`: test artwork and machine files (Segment 2 gate abc/logo, P01SLEEV, P02BNECK; the P-01 SVG was not kept)

## How to run the toolkit

```
pip install pyembroidery pytest shapely cairocffi
sh tools/install_inkstitch.sh
python toolkit/digitise.py text "ABC 123" --height 12 -o samples/output/abc
python toolkit/digitise.py svg samples/artwork/test_logo.svg --fabric twill -o samples/output/logo
python toolkit/digitise.py svg design.svg --fabric cotton --zari "#d4af37" -o out/design   # zari colours get zari settings
python toolkit/swatches.py
python toolkit/backneck.py --width 170 --depth 140 -o samples/artwork/pilot_p02_backneck.svg   # then digitise with --hoop 270x170
```

Gotchas: every SVG needs metadata `inkstitch_svg_version` = 4 or Ink/Stitch hangs on a GUI prompt (the toolkit adds it);
Ink/Stitch's PNG export needs Inkscape, so `digitise.py` draws its own preview: each stitch as 0.4 mm thread (cairo),
in the artwork's colours, close to the stitch-out (A-074). Ink/Stitch makes a one-line stroke satin only when it is wider
than `min_satin_stroke_width_mm` (the toolkit writes 1.45).

## Status (12 Dec 2026)

Segment 2 done: G-01 and G-02 passed on the machine. Segment 3 on cotton done: fill spacing 0.22 mm, pull comp 0.2 mm,
satins over 7 mm become fills, satin spacing 0.3 mm (T-02), zari for running (2 mm) and satin only, tacked at 1.2 mm (P-01), zari fills flagged, shop's zari
tension kept (A-051, A-055, A-056, A-057). Silk and polyester profiles use the cotton values until B-02/B-03.
Satin cross lines fixed by spacing: T-01 ruled out B30 satin adjust (B30 stays ON, as calibrated); T-02 (10 Dec) showed 0.30 mm
satin spacing clears them in blend and zari, so satin and zari satin spacing are now 0.3 (A-065). Controller C18 trim length is now 3 (T-03).
Segment 4: P-01 sleeve border passed on cotton (A-059). P-02 back-neck border (U neck 170 x 140 mm, `toolkit/backneck.py`) passed (A-061, A-062):
zari tacks confirmed; placement = needle on the centre-back line 93 mm below the shoulder line. P-03 butta passed (A-066): all three blouse design types (sleeve border, back-neck border, small motif) now pass on cotton.
T-03 (10 Dec): C18 trim length set back to the factory 3 (was 6); no needle unthreaded, back tails about the same, front clean.
Back tails are clipped by hand as a finishing step (blouse lining covers the back) (A-067). P-04 (customer-style order, A-068): sample P04PEACK sent 10 Dec for stitch-out, own design in the style of the owner's
reference photo; every zari shape now gets trim_after (no zari hops across fabric, A-069).
Complex references are done segment by segment (A-070): P-05 peacock (105 x 120 mm, 23,810 stitches) sent 10 Dec; P-04 is
superseded by it as the capability test. A-071/A-072: code-drawn art looks childish, so the owner makes flat art in ChatGPT and `trace_art.py` turns it into stitches; P-06 (ChatGPT peacock, 130 x 159 mm, 45,761 stitches; beak marked with --gold-fill) re-sent 10 Dec after A-074 (a 1.5 mm one-line satin had sewn as running stitch; previews now draw real thread width).
P-06 Failed: rejected by the owner at the preview on 12 Dec, not sewn (A-075). Next: the redraw workflow above. Next segments of reference 1: gold temple band, neckline scroll vine, stone panel. Artwork may carry
`inkstitch:trim_after` / `stop_after` marks; the profile still applies to those shapes.

Segment 1 (done): Knowledge Base covers stitch types, density, satin widths, underlay,
compensation, fabrics and stabilisers, lettering, sequencing and ties, Ink/Stitch, Wilcom/Hatch, pyembroidery and DST,
all cited. Eleven open questions are listed as stitch tests S-01 to S-12 (S-02 withdrawn) in the Knowledge Base;
Audit Log rows start at A-001 (read the newest at session start). Melco small-lettering and cap guides added 6 Dec 2026. 
