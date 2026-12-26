"""Headless, deterministic Blender stage. The command line driver hands us one job."""

from pathlib import Path
import importlib
import sys
import json
import math
import time

sys.dont_write_bytecode = True
KIT = Path(__file__).resolve().parent
sys.path[:0] = [str(KIT), str(KIT.parent)]

import bpy
from mathutils import Vector, Quaternion


def device(scene, requested):
    """Choose an available Cycles backend. A named device must actually exist."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    targets = (
        ["OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"]
        if requested == "AUTO"
        else [requested]
    )
    for backend in targets:
        if backend == "CPU":
            break
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
        except (TypeError, RuntimeError, ValueError):
            continue
        if not any(d.type == backend for d in prefs.devices):
            continue
        for d in prefs.devices:
            d.use = d.type == backend
        scene.cycles.device = "GPU"
        return backend
    if requested not in ("AUTO", "CPU"):
        raise RuntimeError(
            f"{requested} unavailable. Try --device auto or --device cpu."
        )
    scene.cycles.device = "CPU"
    return "CPU"


def configure(scene, job):
    render = scene.render
    render.engine = "CYCLES"
    render.resolution_x = job["width"]
    render.resolution_y = job["width"] * 99 // 70
    render.resolution_percentage = 100
    render.fps = job["style"]["fps"]
    render.use_persistent_data = True
    render.film_transparent = job["pass"] != "portrait"
    settings = render.image_settings
    if hasattr(settings, "media_type"):
        settings.media_type = "MULTI_LAYER_IMAGE"
    settings.file_format = "OPEN_EXR_MULTILAYER"
    settings.color_depth = "16"
    settings.exr_codec = "ZIP" if len(job["frames"]) < 5 else "DWAB"
    settings.color_mode = "RGBA"
    scene.view_layers[0].use_pass_object_index = True
    scene.frame_start = 0
    scene.frame_end = job["style"]["frames"] - 1
    c = scene.cycles
    c.samples = job["samples"]
    c.max_bounces = 6
    c.diffuse_bounces = 2
    c.glossy_bounces = c.transmission_bounces = 4
    c.transparent_max_bounces = 16
    c.caustics_reflective = c.caustics_refractive = False
    c.blur_glossy = 0.19
    c.sample_clamp_indirect = 12.0
    c.seed = 2888
    c.use_animated_seed = False
    c.use_denoising = job["pass"] != "wire"
    c.denoiser = "OPENIMAGEDENOISE"
    if hasattr(c, "denoising_use_gpu"):
        c.denoising_use_gpu = False
    c.use_adaptive_sampling = c.samples > 18
    c.adaptive_min_samples = max(c.samples // 5, 4)
    c.adaptive_threshold = 0.032
    return device(scene, job["device"])


def setup_lens(scene, cfg, neutral):
    from silver import obj, Z

    cam = obj("Camera / portrait", bpy.data.cameras.new("70 × 99"))
    origin = Vector(cfg["eye"])
    at = Vector(cfg["at"])
    look = (at - origin).normalized()
    cam.location = origin
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = look.to_track_quat("-Z", "Y") @ Quaternion(
        Z, math.radians(cfg["roll"])
    )
    scene.camera = cam
    d = cam.data
    d.clip_start, d.clip_end = 0.01, 90000.0
    d.sensor_fit, d.sensor_width = "HORIZONTAL", 36.0
    d.lens = cfg["lens"]
    d.shift_x, d.shift_y = cfg["shift"]
    d.dof.use_dof = bool(cfg["stop"]) and not neutral
    d.dof.focus_distance = cfg.get("focus", (at - origin).length)
    d.dof.aperture_fstop = max(0.7, cfg["stop"])
    d.dof.aperture_blades = 6
    d.dof.aperture_rotation = 0.345
    cfg["sun_dir"] = Vector(cfg["key"]).normalized()
    cfg["right"] = look.cross(Z).normalized()
    cfg["forward"] = Z.cross(cfg["right"])
    cfg["origin"], cfg["target"] = origin, at
    lamp = obj("Sun", bpy.data.lights.new("Solar disc", "SUN"))
    lamp.data.color = cfg["colour"]
    lamp.data.energy = cfg["sun"]
    lamp.data.angle = math.radians(cfg.get("sun_angle", 0.74))
    lamp.rotation_euler = (-cfg["sun_dir"]).to_track_quat("-Z", "Y").to_euler()
    return cam


def subject(scene, job, cfg):
    from silver import obj, pack, surf

    M = pack()
    before = set(scene.objects)
    # The demo uses the same entry point as a new subject. Load only a module
    # from the selected local bundle. Treat modelling code as executable.
    if job.get("model"):
        from importlib.util import spec_from_file_location, module_from_spec

        model = Path(job["model"])
        sys.path.insert(0, str(model.parent))
        definition = spec_from_file_location("local_subject", model)
        module = module_from_spec(definition)
        sys.modules[definition.name] = module
        definition.loader.exec_module(module)
    else:
        module = importlib.import_module("subjects.jet")
    module.build(M)
    parts = [x for x in scene.objects if x not in before]
    if not parts:
        raise ValueError("build(M) did not add geometry")
    root = obj("Subject", None)
    for part in parts:
        part.pass_index = 1
        if part.parent is None:
            part.parent = root
    root.rotation_euler = tuple(
        map(math.radians, (cfg.get("pitch", 0.0), cfg["bank"], cfg.get("yaw", 0.0)))
    )
    if job["pass"] != "portrait":
        porcelain = surf("Clay", (0.38, 0.41, 0.46), 0.03, 0.58)
        openings = surf("Voids", (0.044, 0.053, 0.068), 0.03, 0.68)
        for part in parts:
            for slot in part.material_slots:
                slot.material = (
                    openings
                    if slot.material in (M["seal"], M["dark"], M["glass"], M["tire"])
                    else porcelain
                )
    return module, root, parts


def run(job):
    start = time.monotonic()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    # Import only after the reset so no module retains a stale Scene.
    import atmosphere
    import inspection
    import flight

    scene = bpy.context.scene
    backend = configure(scene, job)
    neutral = job["pass"] != "portrait"
    style = job["style"]
    cfg = style["scene"].copy()
    cam = setup_lens(scene, cfg, neutral)
    scene.frame_set(style["reference_frame"])
    module, root, parts = subject(scene, job, cfg)
    bpy.context.view_layer.update()
    points = (
        inspection.initial_points(scene, root, cam, style["lens"]["marks"])
        if style["lens"].get("marks")
        else []
    )
    if neutral:
        scene.world = bpy.data.worlds.new("Inspection light")
        scene.world.color = (0.292, 0.334, 0.416)
    else:
        cfg["initial_eye"] = (
            flight.offset(cfg, job["frames"][0]) if not job.get("model") else (0.0, 0.0)
        )
        atmosphere.build(job, cfg)
        if hasattr(module, "environment"):
            module.environment(cfg)
    if not job.get("model"):
        action = flight.Jet(job, cfg, cam, root, parts)
    else:
        action = module.Rig(job, cfg, cam, root, parts)
    if job["pass"] == "wire":
        inspection.wire(parts, job["width"])
    for frame in job["frames"]:
        scene.frame_set(frame)
        motion = action.pose(frame)
        bpy.context.view_layer.update()
        marks = inspection.project(scene, root, cam, points)
        out = Path(job["output"]) / f"{frame:03d}"
        scene.render.filepath = str(out.with_suffix(".exr"))
        bpy.ops.render.render(write_still=True)
        record = dict(
            frame=frame,
            motion=motion,
            marks=marks,
            backend=backend,
            parts=len(parts),
            elapsed=round(time.monotonic() - start, 3),
            camera=list(cam.location),
            rotation=list(cam.rotation_quaternion),
            resolution=[scene.render.resolution_x, scene.render.resolution_y],
        )
        out.with_suffix(".json").write_text(json.dumps(record, indent=2, default=list))


if __name__ == "__main__":
    job_file = Path(sys.argv[sys.argv.index("--") + 1])
    run(json.loads(job_file.read_text()))
