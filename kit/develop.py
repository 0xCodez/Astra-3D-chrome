"""Read the linear image and object index. Each output uses the same camera."""

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms
from . import lens, prism


def pixels(raw, matte, job, frame, tracks):
    """Use the same emulsion geometry in all photographs. Seed per frame."""
    if job["pass"] != "portrait":
        alpha = raw[:, :, 3:]
        rgb = np.maximum(0.0, raw[:, :, :3])
        # Cycles stores premultiplied colour. Recover a clean silhouette.
        rgb = rgb / np.maximum(0.00001, alpha)
        paper = np.array(
            [0.029, 0.054, 0.098] if job["pass"] == "wire" else [0.88, 0.88, 0.88], "f"
        )
        return lens.clamp(
            (rgb / (0.434 + rgb)) ** 0.51 * alpha + paper * (1.0 - alpha)
        ), []
    profile = dict(job["style"]["lens"], exposure_id=frame)
    if tracks is not None:
        profile["tracked"] = tracks
    result, _, used = lens.process(raw, matte, profile)
    return result, used


def develop(job):
    folder = Path(job["output"])
    numbers = job["frames"]
    style = job["style"]
    multiframe = len(numbers) > 1
    has_marks = style["lens"].get("marks")
    stars = [None] * len(numbers)
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    if job["pass"] == "portrait" and multiframe:
        records = []
        for i in numbers:
            stem = folder / f"{i:03d}"
            metadata = json.loads(stem.with_suffix(".json").read_text())
            raw, mask = lens.read(stem.with_suffix(".exr"))
            if not has_marks:
                # A first camera test on an unknown subject has no tracked
                # regions. Keep real reflections and skip the star filter.
                metadata["marks"] = []
            probes = prism.samples(raw, mask, metadata["marks"], style["lens"])
            records.append({"frame": i, "probes": probes})
        stars = prism.combine(style["subject"], records, job["width"])
    measured = []
    for frame, track in zip(numbers, stars):
        out = folder / f"{frame:03d}"
        raw, mask = lens.read(out.with_suffix(".exr"))
        if not np.isfinite(raw).all() or not mask.any():
            raise ValueError(f"No visible subject or invalid pixels at {frame}")
        rgb, events = pixels(raw, mask, job, frame, track)
        image = Image.fromarray(np.uint8(rgb * 255 + 0.5))
        image.save(out.with_suffix(".png"), icc_profile=srgb, compress_level=3)
        measured.append(
            {
                "frame": frame,
                "coverage": float(mask.mean()),
                "white_fraction": float((rgb.min(2) > 0.98).mean()),
                "glints": events,
            }
        )
    (folder / "measurements.json").write_text(json.dumps(measured, indent=2))
    print("Developed", len(numbers), "frames in", folder)
    return measured
