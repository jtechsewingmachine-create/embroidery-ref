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
| Machine manual | `BECS-A15 Owner Manual 2020-04.pdf` in the repo root (the owner put it there and keeps it there; official download: https://www.dahaobj.com/content/details89_509.html). **Never remove, move or rename it**: only the owner decides that (owner, 15 Dec 2026). |

## Session start routine

1. Read this file.
2. Open the Claude Doc: read the Plan tab, the latest Audit Log rows, and the latest Test Log rows.
3. State which segment we are in and the next step before doing anything.
4. Read `notes/design-playbook.md` before any design work.

## Next session: start here (15 Dec 2026)

Read `notes/design-playbook.md` before any design work: it is the method (customer picture -> flat picture ->
fit check -> redraw in layers -> colour picture -> stitch part -> sew-out -> fixes) and every stitch rule learned so far,
with its source. The peacock's step-by-step history is in `notes/p07-redraw-log.md`.

Where we are (owner, 15 Dec 2026, A-091): Segment 4 is closed. P-07 passed on the owner's call: the front matched
the picture; the thread-break fixes (P07FULL2, A-088) were not sewn, so the first real order checks them.
Segment 5 is now: real orders. For each order:
1. Run the "can we do this picture?" check (playbook section 0) and tell the customer what we can make.
2. Make each element by the playbook method; deliver the parts we can make well, not the whole picture at any cost.
3. Test by sew-out photos (playbook section 5b); fix; log.
Open tests to run when there is time are listed in `notes/pending-tests.md`.
Build missing tools only when an order needs them (playbook section 7: putting motifs together, colours read
from the picture, new part types). Before the first order on silk or polyester, run one test (B-02/B-03).

Owner's next own task (15 Dec): learning the machine's controls from the manual (`BECS-A15 Owner Manual 2020-04.pdf`).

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
- Never delete or move the owner's files (the manual PDF, reference pictures, sew-out photos) unless he asks for it.
- Work in a Claude chat that has a code workspace and this repo (how P-07 was made; Claude Code works the same): it
  runs the toolkit, pushes to GitHub and opens the Claude Doc. To start: "Read CLAUDE.md and start a new order". Other coding agents start from `AGENTS.md`, which
  points here; a plain chat without a code workspace cannot build DST files. Keep this file the single handoff.

## Segments

0. Setup: done (6 Dec 2026)
1. Research: Knowledge Base v1 with sources, Audit Log started: done 6 Dec 2026 (owner approved)
2. Toolkit v1: artwork in, DST and preview out, built on open-source engines (Ink/Stitch, pyembroidery): done 9 Dec 2026 (G-01, G-02 passed)
3. Calibration: cotton done 9 Dec 2026 (B-01, S05LINE, S-13; values in `toolkit/profile.json`); silk and polyester
   runs (B-02, B-03) deferred until offcuts are available (A-054, A-057)
4. Pilot designs: blouse work (back-neck border, sleeve border, small motif), then a customer-style order:
   reference screenshot + description -> questions -> sample design -> approval -> DST (A-068, Workflow tab):
   done 15 Dec 2026 (P-07 passed on the owner's call, A-091)
5. Workflow and live: customer Q&A form, runbook, first real orders  <- NOW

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
- `notes/design-playbook.md`: the method for any design and every stitch rule learned, with sources (read first)
- `notes/p07-redraw-log.md`: the P-07 peacock's step-by-step log (A-076 to A-088)
- `notes/pending-tests.md`: tests and questions not yet proven on the machine
- `tools/dst_inspect.py`: prints a DST file's stats, a thread-break check per colour block (`--needles`), and a preview PNG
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
- `samples/redraw/`: P-07 redraw layers (overlays, zooms, parts JSONs, part JSONs for stitch_part)
- `samples/output/P07HEAD.*`, `P07FULL.*` (sewn 15 Dec, threads broke), `P07FULL2.*` (A-088 fixes, to sew)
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

## Status (15 Dec 2026, Segment 4 closed)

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
P-06 Failed: rejected by the owner at the preview on 12 Dec, not sewn (A-075). P-07 (same picture, redrawn by the
playbook method, A-076 to A-088): sewn 15 Dec, front close to the picture; passed on the owner's call (A-091);
thread-break fixes in P07FULL2 not yet sewn. Next segments of reference 1: gold temple band, neckline scroll vine, stone panel. Artwork may carry
`inkstitch:trim_after` / `stop_after` marks; the profile still applies to those shapes.

Segment 1 (done): Knowledge Base covers stitch types, density, satin widths, underlay,
compensation, fabrics and stabilisers, lettering, sequencing and ties, Ink/Stitch, Wilcom/Hatch, pyembroidery and DST,
all cited. Eleven open questions are listed as stitch tests S-01 to S-12 (S-02 withdrawn) in the Knowledge Base;
Audit Log rows start at A-001 (read the newest at session start). Melco small-lettering and cap guides added 6 Dec 2026. 
