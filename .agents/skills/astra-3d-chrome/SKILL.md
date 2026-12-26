---
name: astra-3d-chrome
description: Build and verify a procedural Blender portrait or short tracking shot using the Astra 3D Chrome kit, its mirror materials, sky and tracked lens effects.
---

Work from the repository root. Read `AGENTS.md`, `START_HERE.md` and `docs/STYLE.md`. Run `python chrome.py doctor`. If the compiler is missing, start with `--plain-sky` and explain the static sky limitation.

1. Record subject, camera, motion, finish and output in `work/<slug>/BRIEF.md` using `python chrome.py new <slug> "<brief>"` for a new project. Preserve existing work. Inspect proportion and material references locally.
2. Read `docs/MODELLING.md`. Build the object in `model.py`, give the rig an absolute-time pose, and place surroundings outside the subject mask. Start with the shape in clay at frames 0, 120 and 239.
3. Set lighting and framing in `look.json`. Look for a sky break in the broadest polished surface. Confirm that joints, cavities and ground contact read in a phone-size preview.
4. Expose a short consecutive range before a long movie. Add a mark only at an actual hot reflection. Compare two adjacent frames, then view the movement at speed. Film output from the kit is silent.
5. Save a matched colour, clay and wire study. Check measurements and the video probe where applicable. Summarise original files, outputs, tested frames and limitations. Keep raw files local.
