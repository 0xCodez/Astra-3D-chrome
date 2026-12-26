# Working with Astra 3D Chrome

Use [START_HERE.md](START_HERE.md) for commands, [the model interface](docs/MODELLING.md) for geometry and [the style notes](docs/STYLE.md) for the look.

- Keep each new subject under `work/<slug>/`. Start with `python chrome.py new <slug> "<brief>"`. Record requirements and distinguish proposed details in BRIEF.md. Keep existing takes intact.
- Treat the brief as a design instruction. Build the requested subject in code. The default ring is a calibration object. Only leave it in a delivery when the requested subject is the ring.
- Study real proportions and support points first. Record the source, observation, decision and test frame in the local REFERENCES.md. Keep photographs and reference footage outside the scene, textures, generated film and public tree.
- Make the clay view legible at 360 px. Use a real environment and contrasting roughness. Keep black cavities, bright thin edges and a coherent horizon. Avoid bright geometry across an opening. Use `environment` for unmasked surroundings.
- Derive motion from the frame number. Check the first, middle and last poses, then adjacent frames through a glint. Retain a soft shoulder, cool shadows, faint changing grain and the same camera in all passes.
- Run `python -m unittest discover -s tests -v` after code changes. Test an actual local Blender exposure when changing geometry or shaders. Report what you opened, what you measured and what remains unverified in REVIEW.md.
- `work/` and `renders/` are local. Keep reference photos, raw exposures, credentials, logs and project-specific paths out of commits. Run only trusted modelling files. Obtain approval for paid jobs or external publication.
