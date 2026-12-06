# AI Embroidery Digitising Project: start here

Any AI session working on this project reads this file first.

## What we are building

A written, tested setup that lets an AI turn a customer's idea (photo, sketch, or a few answers)
into a machine-ready DST file for our Champion 12-needle embroidery machine, at a quality we can sell.

## Where everything lives

| Part | Where |
| --- | --- |
| Plan, Knowledge Base, Audit Log, Test Log, Workflow | Claude Doc "AI Embroidery Digitising Project": https://claude.ai/artifact/WWhdw3YCaXvJMezGKJbqpf |
| Toolkit code, sample files, this handoff | This repo |
| Machine manual | Not stored here. Official download: https://www.dahaobj.com/content/details89_509.html (BECS-A15 owner's manual, General Part, version 2020-04). Ask the owner to attach the PDF if you need it. |

## Session start routine

1. Read this file.
2. Open the Claude Doc: read the Plan tab, the latest Audit Log rows, and the latest Test Log rows.
3. State which segment we are in and the next step before doing anything.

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
1. Research: Knowledge Base v1 with sources, Audit Log started  <- NEXT
2. Toolkit v1: artwork in, DST and preview out, built on open-source engines (Ink/Stitch, pyembroidery)
3. Calibration: density and underlay swatches stitched on our usual fabrics
4. Pilot designs: text, logo, border, then sketch and photo inputs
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

Useful manual pages: basic embroidery procedure p.15, colour-change order p.33-35,
frame selection and origin p.63-65, automatic position limits p.130, quick guide p.136-137,
brake adjustment (must do on a new machine) p.40.

Open questions: which hoops the owner has (inside sizes in mm); whether the machine has a sequin device;
the 3 to 5 fabrics customers bring most often.

## Decisions so far (copy into the Audit Log tab when Segment 1 starts)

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
- `samples/reference/`: real DST files from outside digitisers, kept for study
