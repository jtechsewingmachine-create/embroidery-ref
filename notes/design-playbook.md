# Design playbook: customer picture to sellable DST

This is what the P-07 peacock taught us (A-075 to A-088), written as a method for every new design.
Every rule cites the test or Audit Log row it came from. The step-by-step history of the peacock is in
`notes/p07-redraw-log.md`.

## 0. Can we do this picture? (decide before quoting a customer)

Sort every element of the customer's picture into one of three groups and tell the customer before taking money:

| Group | Examples | What we do |
| --- | --- | --- |
| Machine can do it | flat motifs with outlines (peacock, lotus, mango/paisley, elephant, vines, borders), colour fills, satin lines, zari lines, dots and pearls >= 2.5 mm | our method below |
| Machine can only imitate it | aari/zardozi hand work, French knots, bead and stone rows, cutdana, mirror work | a flat stitched version (pearls as satin dots, stones as satin shapes with a zari ring); show the customer the colour picture first and say it is a machine version |
| Out of scope for now | photo-like shading, faces, text under 5 mm, sequins (no device, A-049), sheer fabric, garments other than blouses (A-047) | say no, or outsource |

Also ask: blouse part (back neck, front, sleeve), size, fabric (cotton is calibrated; silk and polyester are not yet,
B-02/B-03), cloth colour (maroon vanishes on red: use magenta), thread colours (shop cones are fine).

## 1. The method (any design)

Each step: do it, show the owner, wait for his OK. Never skip a step to save time; the owner wants accuracy, not
speed (A-075).

| Step | What | Tool | Owner sees |
| --- | --- | --- | --- |
| 0 | Customer photo + description -> questions -> a flat picture (ChatGPT/Gemini) of one motif, with clean colour areas, gold lines and dark edges. Put size rules in the prompt (lines >= 1.5 mm, dots >= 2.5 mm, gaps >= 1 mm at the final size). | Workflow tab; image tool | the flat picture |
| 1 | Size and fit: choose the final size, then mark every line, dot or gap too fine to sew, with a fix for each. | `fit_check.py` | marked picture + fixes |
| 2a | Outer outline as smooth Beziers. | `redraw.py outline` | overlay + zooms |
| 2b | Main parts (body, wing, tail, branch...): lines through clicked points, one width per line type, joined on purpose. | `redraw.py parts` + parts JSON | overlay per layer |
| 2c | Inner lines (bands, scales, feathers): found automatically inside a region. | `"strokes"` parts | overlay |
| 2d | Small details: pearls, drops, eyes, rings, drawn once and copied. | `"pearls"`, `"drops"`, `"eyes"`, `"ring"`, `"head_eye"` | overlay |
| 3 | Clean colour picture of the whole redraw. | `redraw.py parts --colour` | the picture, for approval |
| 4 | Stitch file for one small part first (the head), then the whole motif. | `stitch_part.py` + part JSON | thread preview at zoom, then a sew-out |
| 5 | Sew-out photos front and back -> fixes -> new file. Repeat until the owner passes it. | `tools/dst_inspect.py` + the per-needle check below | photos, new DST |

Automatic checks after every layer (A-077, A-080): every line within 0.3 mm of the picture's centre line, no open
joint, no kink, no line under 1.5 mm, no dot under 2.5 mm. A check that fails is either fixed or shown to the owner
as a known miss (P-07 kept 4 pearls 0.31-0.37 mm off, accepted).

## 2. Drawing rules (step 2)

- Redraw, never trace pixels into stitches. P-06 (pixel tracing) was rejected for broken crossings, wobbly curves
  and uneven dots (A-075).
- Smooth curves fitted to the picture, then cleaned; corners only at real tips (A-077).
- One width per line type. Gold line 1.6 mm (picture median), wing outline 2.4 (as drawn) (A-077, A-078).
- Lines that meet are joined on purpose with 0.3 mm overlap, or tapered where the picture tapers. Taper no thinner
  than 1.5 mm; a thin line is bolded, not tapered (A-078, A-080).
- Repeated items are drawn once and copied: pearls as true circles evenly spaced on their row's curve, drops from one
  teardrop template, feather eyes from one eye shape scaled to each picture eye (A-081, A-082).
- Fewer, bigger repeats beat many small ones: 47 pearls became 33; 15 feather eyes became 12 (A-081, A-082).
- After the main layers, run a leftover check: gold in the picture that no part drew. Pieces under 1 mm2 may be
  left out (A-082).
- Solid gold shapes (beak, feet) are shapes in a clip loop; their dark inner lines stay as gaps (A-079, A-083).

## 3. Stitch rules (step 4)

From the P07 sew-out (A-088) and earlier tests:

| Rule | Why | Source |
| --- | --- | --- |
| Satin solids up to 5 mm wide; split stitches at 4.5 mm, random phase | 4-5 mm blend satins broke needles 1 and 3 at speed | A-088 |
| Satins over 7 mm become fills | profile | Segment 3 calibration (`profile.json`) |
| Satin spacing 0.30 mm (blend and zari) | clears cross lines | T-02, A-065 |
| Never sew a thin line more than once (no bean stitch) on gold blend or for a tack | 21% of needle 5's stitches went back into a used hole; needle 5 broke | A-088 |
| Dark edge lines: bean 1.0 mm, sewn last, nearest-first, trim only if the next start is > 1 mm away | match the picture's dark lines; fewer trims | A-085, A-086 |
| Gold edges as a single run 0.1 mm off the gold, not bean beside it | bean beside gold made every line about 1.4 mm wider | A-086 |
| Do not split a running line at corners | splitting only added trims and tails (353 pieces -> 108) | A-088 |
| Details (eyes, pearls, drops) sewn after all fills | a fill sewn after a detail covered it | A-086 |
| Fills stop 0.3 mm inside the details on top | nothing sewn twice | A-084 |
| Satin lines split at turns over 60 deg; cut ends extended by half the width | fanning at bends; cloth showing at tips | A-084, A-086 |
| Drop satin stubs shorter than their width | a 0.7 mm stub crashed Ink/Stitch | A-086 |
| Two-rail satins always have rungs that cross the rails | rungless satins fanned out | P-06 lessons |
| Trim after every dot and every zari shape | no thread dragged across the cloth | A-069, A-084 |
| No zari fills; solid gold = gold blend fill | zari fills fail | A-051 |
| A one-line stroke must be wider than 1.45 mm to sew as satin | a 1.5 mm stroke sewed as running | A-074 |
| Magenta instead of maroon | maroon disappears on red cloth | P-06 lessons |
| Tiny accent (eye shine): only where the picture really has it, at most 3 passes | 14 five-pass tacks broke needle 12 | A-088 |

## 4. Check the DST, not only the preview

The preview can look perfect while the file breaks thread. Before sending any DST, read it back and print per colour
block: stitches, sewn pieces (starts), stitches over 4.6 mm, and stitches that land within 0.05 mm of the stitch two
back (same-hole repeats). Targets from A-088: under 1% of a blend block over 4.6 mm; same-hole repeats only in
bean-stitch dark lines. The code for this check is in the A-088 session; put it in `tools/dst_inspect.py` if it is
needed again.

## 5. Sewing (machine side)

- Needles as set by the owner: 1 magenta, 2 zari, 3 lime green, 4 light blue, 5 mustard gold (gold blend),
  11 dark brown, 12 pale pink (stands in for ivory). Use the cones in the shop; exact colours are not needed.
- Speed 720 is fine for blend; slow the zari block to about 450-500 and keep zari tension light (A-088).
- If a needle breaks, note the stitch number on the screen: it shows the exact spot in the file.
- Back tails are clipped by hand; the blouse lining covers the back (A-067). About 500 trims for a full 150 mm
  peacock is expected.

## 5b. Testing from a distance (the person at the machine is not the person making the file)

Send with every DST: the preview PNG, the needle list (colour step -> needle), the size and placement (where the
centre of the design sits on the blouse piece), the speed advice (zari block slower) and this request for results:

1. Photo of the whole front, straight on, in daylight, and the same of the back.
2. Close-ups of anything that looks wrong (gaps, puckering, loops, frayed thread).
3. For every thread break: the needle number and the stitch number shown on the screen.
4. Fabric, stabiliser, speed used, and anything changed on the machine.

The file maker compares the photos with the preview, finds each fault's cause in the file (stitch number -> the
part), fixes it, logs it in the Audit Log, and sends a new version. A design is passed only on a sew-out photo,
never on a preview (A-075, A-088).

## 6. Owner preferences (keep for every design)

- Shapes, lines, dots and widths must match the picture; colours may change (A-075).
- Dark outlines like the picture, on the whole design (A-085).
- Small white highlights (eye shine) wanted (A-085).
- Drops: ivory inside, thin gold ring (A-087).
- Gold weight at 150 mm was accepted on the sew-out (A-088).

## 7. Designs with many motifs (not built yet)

A customer photo with many elements (peacocks, lotus, vines, bands, pearl strings) is split into motifs. Each motif
goes through steps 0 to 5 on its own, like the peacock. Repeats of the same motif are not redrawn: they are copied,
mirrored or turned. Then a compose step places the approved motifs on the blouse shape (for example along a back-neck
U, `backneck.py`), joins them with borders and vines, and builds one DST with one colour order and the stitch field
limit (270 x 170 mm per hooping).

To build before the first multi-motif order:

1. **Compose tool.** Place approved motif stitch files on a layout (move, mirror, rotate, repeat along a path),
   then merge them by colour so each needle runs once per hooping. Check the field size and trims.
2. **Palette from the picture.** `trace_art.PALETTE` is fixed to this peacock's colours (gold, dark, ivory, maroon,
   blue, green). A design with orange, purple or two greens needs the palette read from the picture and matched to
   the shop's cones.
3. **Part types.** The detail types (`eyes`, `head_eye`, `pearls`, `drops`, `ring`) came from the peacock. A lotus,
   mango (paisley), elephant or text needs new types or a general "repeat this drawn shape" type.
4. **Clicked points.** Layer (b) lines go through points that the AI picks on the picture and writes into a parts
   JSON. This works, but it takes the AI several rounds per motif. Expect about one working day of AI time per new
   motif plus owner reviews, less for repeats of known motifs.

## 8. Taking orders (owner decision, 15 Dec 2026, A-091)

We take real orders now, on these terms: we make the elements of a customer's picture that the machine can do well
(section 0), each by the method above, and tell the customer what is included before they pay. Known risks, checked
on the first orders:

1. The thread-break fixes (A-088) have not been sewn yet: watch needles 1, 2, 5 and 12 on the first order and ask
   for stitch numbers at any break.
2. Only one motif (the peacock) has been made by this method. A new kind of motif may need a new part type in
   `redraw.py`: add it, test it, and write it into this playbook.
3. Several motifs in one design: the tool that puts them together is not built (section 7); build it with the
   first order that needs it.
4. Silk and polyester: one test (B-02/B-03) before the first order on that fabric.
5. Time per design: note the AI hours and test rounds on each order in the Audit Log, to set prices.
