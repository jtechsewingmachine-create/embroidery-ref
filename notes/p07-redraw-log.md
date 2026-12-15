# P-07 peacock redraw: session log (12-15 Dec 2026)

Moved here from CLAUDE.md on 15 Dec 2026. The lessons are in `notes/design-playbook.md`.

## The log, as it was written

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

