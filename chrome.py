#!/usr/bin/env python3
"""Astra 3D Chrome. Verify the local tools, create a project, render a test."""

import argparse
import importlib.util
import json
from fractions import Fraction
import math
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
KIT = HERE / "kit"
DEFAULT = HERE / "styles" / "blue-hour.json"
QUALITY = {
    "draft": (420, 8, 960, 1.35),
    "proof": (700, 20, 1560, 0.94),
    "print": (1400, 48, 2840, 0.655),
}


def binary(name):
    candidate = os.environ.get("CXX" if name == "c++" else name.upper(), name)
    resolved = shutil.which(candidate)
    if not resolved and name == "blender" and platform.system() == "Darwin":
        resolved = shutil.which("/Applications/Blender.app/Contents/MacOS/Blender")
    return resolved


def doctor(_args):
    todo = []
    print("Python", sys.version.split()[0])
    if sys.version_info < (3, 11):
        todo.append("Use Python 3.11 or newer")
    for module in ("numpy", "scipy", "PIL", "OpenEXR"):
        found = importlib.util.find_spec(module) is not None
        print(f"{module:<10}", "available" if found else "missing")
        if not found:
            todo.append("Install Python packages from requirements.txt")
    for name, optional in (
        ("blender", False),
        ("c++", True),
        ("ffmpeg", True),
        ("ffprobe", True),
    ):
        tool = binary(name)
        if tool:
            print(f"{name:<10}", tool)
        elif optional:
            print(f"{name:<10} optional, missing")
        else:
            todo.append("Point BLENDER to a Blender 5.x executable")
    if todo:
        raise SystemExit("\n".join(dict.fromkeys(todo)))
    print("Use --plain-sky if a C++17 compiler is unavailable.")


def slug(value):
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,55}", value):
        raise argparse.ArgumentTypeError(
            "Use a short name with lowercase letters, numbers, _ or -"
        )
    return value


def sequence(value):
    """Zero-based, half-open ranges. Never silently repeat an exposure."""
    try:
        out = []
        for field in value.split(","):
            if not re.fullmatch(r"\d+(?::\d+){0,2}", field):
                raise ValueError
            numbers = [int(i) for i in field.split(":")]
            if max(numbers) > 240:
                raise ValueError
            if len(numbers) > 1:
                if numbers[0] >= numbers[1]:
                    raise ValueError
                out.extend(range(*numbers))
            else:
                out.extend(numbers)
        if not out or max(out) > 239 or sorted(set(out)) != out:
            raise ValueError
        return out
    except (ValueError, OverflowError) as e:
        raise argparse.ArgumentTypeError(
            "Choose increasing frames 0–239, e.g. 0,120,239 or 0:24"
        ) from e


def new(args):
    root = HERE / "work" / args.slug
    if root.exists():
        raise SystemExit(f"{root} exists. Use another slug to keep that work intact.")
    root.mkdir(parents=True)
    module = args.slug.replace("-", "_")
    if module[0].isdigit():
        module = "subject_" + module
    cfg = json.loads(DEFAULT.read_text())
    cfg.update(name=args.slug, subject=module, description=args.brief)
    cfg["scene"].update(
        eye=[0, -3.5, 0.99], at=[0, 0, 0], lens=62, shift=[0, 0], bank=0, roll=0
    )
    cfg["lens"]["marks"] = []
    (root / "look.json").write_text(json.dumps(cfg, indent=2) + "\n")
    shutil.copyfile(HERE / "examples" / "orbit.py", root / "model.py")
    for filename, body in {
        "BRIEF.md": "# "
        + args.slug
        + "\n\n"
        + args.brief
        + "\n\n## Approved constraints\n\n## Proposed camera and action\n",
        "REFERENCES.md": "# Observations\n\nRecord URL, detail actually inspected, modelling decision and test frame.\n",
        "REVIEW.md": "# Review\n\n## Geometry\n\n## Surface and surroundings\n\n## Motion and sound\n\n## Measurements and limits\n",
    }.items():
        (root / filename).write_text(body)
    print("New local project", root)
    print(
        "The loop in model.py is a lighting test. Replace its geometry for the brief."
    )
    print("Next: python chrome.py render --project", args.slug, "--quality draft")


def compile_sky(build):
    compiler = binary("c++")
    if not compiler:
        raise SystemExit("Set CXX to a C++17 compiler or use --plain-sky.")
    suffix = ".exe" if os.name == "nt" else ""
    output = build / ("atmosphere" + suffix)
    cmd = [
        compiler,
        "-O3",
        "-std=c++17",
        "-pthread",
        str(KIT / "sky.cpp"),
        "-o",
        str(output),
    ]
    subprocess.run(cmd, check=True)
    return str(output)


def encode(job):
    encoder, probe = binary("ffmpeg"), binary("ffprobe")
    if not encoder or not probe:
        raise SystemExit("Install FFmpeg and ffprobe for --movie")
    folder = Path(job["output"])
    fps = job["style"]["fps"]
    frames = job["frames"]
    target = folder / "preview.mp4"
    subprocess.run(
        [
            encoder,
            "-v",
            "error",
            "-n",
            "-framerate",
            str(fps),
            "-start_number",
            str(frames[0]),
            "-i",
            str(folder / "%03d.png"),
            "-frames:v",
            str(len(frames)),
            "-c:v",
            "libx264",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,setsar=1,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_trc",
            "bt709",
            "-color_primaries",
            "bt709",
            "-crf",
            "14",
            "-movflags",
            "+faststart",
            str(target),
        ],
        check=True,
    )
    raw = subprocess.check_output(
        [
            probe,
            "-v",
            "error",
            "-count_frames",
            "-show_streams",
            "-of",
            "json",
            str(target),
        ]
    )
    stream = json.loads(raw)["streams"][0]
    validate_movie(stream, job)
    (folder / "probe.json").write_bytes(raw)
    print("Verified", target)


def validate_style(style):
    """Check inputs shared by the lens, timeline and Blender before rendering."""
    try:
        if (style["fps"], style["frames"], style["reference_frame"]) != (24, 240, 120):
            raise ValueError(
                "The preset uses a 24 fps, 240-frame shot with frame 120 as reference."
            )
        scene, lens = style["scene"], style["lens"]
        for key, size in (
            ("eye", 3),
            ("at", 3),
            ("key", 3),
            ("colour", 3),
            ("shift", 2),
            ("weather", 4),
        ):
            if len(scene[key]) != size or not all(math.isfinite(x) for x in scene[key]):
                raise ValueError(f"scene.{key} needs {size} finite numbers")
        if (
            scene["eye"][:2] == scene["at"][:2]
            or not any(scene["key"])
            or scene["lens"] <= 0
        ):
            raise ValueError(
                "Choose a nonvertical camera, a sun direction and a positive focal length."
            )
        for mark in lens["marks"]:
            u, v, size, strength = mark
            if not (
                0 <= u <= 1 and 0 <= v <= 1 and 0 < size <= 2 and 0 <= strength <= 20
            ):
                raise ValueError("Check lens.marks entries [u, v, size, strength].")
        if len(lens["bias"]) != 3 or lens["grain"] < 0 or lens["contrast"] <= 0:
            raise ValueError("Check lens bias, grain and contrast.")
        json.dumps(style, allow_nan=False)
    except (TypeError, KeyError, ValueError, OverflowError) as error:
        raise ValueError(f"Invalid look file. {error}") from error


def validate_movie(stream, job):
    width = job["width"]
    if (
        stream["codec_name"] != "h264"
        or stream["pix_fmt"] != "yuv420p"
        or int(stream["nb_read_frames"]) != len(job["frames"])
        or Fraction(stream["avg_frame_rate"]) != job["style"]["fps"]
        or (stream["width"], stream["height"]) != (width, width * 99 // 70)
    ):
        raise ValueError("Unexpected movie format, timing or dimensions")


def render(args):
    blender = binary("blender")
    if not blender:
        raise SystemExit("Blender is missing. Run python chrome.py doctor")
    project = HERE / "work" / args.project if args.project else None
    source = project / "look.json" if project else DEFAULT
    if not source.is_file():
        raise SystemExit(f"No look file at {source}")
    style = json.loads(source.read_text())
    validate_style(style)
    if args.movie and args.view not in ("portrait", "all"):
        raise SystemExit("--movie needs --view portrait or --view all")
    frames = args.frames
    if args.movie and (
        len(frames) < 2 or any(b - a != 1 for a, b in zip(frames, frames[1:]))
    ):
        raise SystemExit("--movie needs consecutive frames such as --frames 108:132")
    if args.movie and not (binary("ffmpeg") and binary("ffprobe")):
        raise SystemExit("--movie requires FFmpeg and ffprobe")
    from kit.develop import develop

    build = HERE / "renders" / args.take
    if build.exists():
        raise SystemExit(f"Take already exists. Use --take with a fresh name.")
    width, samples, sky_width, step = QUALITY[args.quality]
    build.mkdir(parents=True)
    modes = ("portrait", "clay", "wire") if args.view == "all" else (args.view,)
    sky = compile_sky(build) if "portrait" in modes and not args.plain_sky else None
    for mode in modes:
        folder = build / mode
        folder.mkdir()
        job = dict(
            style=style,
            width=width,
            samples=samples if mode == "portrait" else min(8, samples),
            frames=frames,
            device=args.device.upper(),
            threads=args.threads,
            sky_width=sky_width,
            step=step,
            sky_binary=sky,
            output=str(folder),
            model=str(project / "model.py") if project else None,
        )
        job["pass"] = mode
        job_file = folder / "job.json"
        job_file.write_text(json.dumps(job, indent=2))
        print(f"Exposing {mode}, {len(frames)} frame(s)", flush=True)
        subprocess.run(
            [
                blender,
                "-b",
                "--factory-startup",
                "-t",
                str(args.threads),
                "--python-exit-code",
                "13",
                "-P",
                str(KIT / "studio.py"),
                "--",
                str(job_file),
            ],
            check=True,
        )
        stats = develop(job)
        print(
            "Peak clipped area",
            f"{100 * max(row['white_fraction'] for row in stats):.3f}%",
        )
        if args.movie and mode == "portrait":
            encode(job)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("doctor", help="check local dependencies").set_defaults(
        handler=doctor
    )
    fresh = commands.add_parser(
        "new", help="create a local model and a blank review sheet"
    )
    fresh.add_argument("slug", type=slug)
    fresh.add_argument("brief")
    fresh.set_defaults(handler=new)
    r = commands.add_parser("render", help="render the jet or a local project")
    r.add_argument("--project", type=slug)
    r.add_argument("--quality", choices=QUALITY, default="draft")
    r.add_argument("--take", type=slug, default="first-light")
    r.add_argument("--frames", type=sequence, default=[120])
    r.add_argument(
        "--view", choices=["portrait", "clay", "wire", "all"], default="portrait"
    )
    r.add_argument("--movie", action="store_true")
    r.add_argument(
        "--plain-sky",
        action="store_true",
        help="quick analytic lighting, no volumetric integration",
    )
    r.add_argument(
        "--device",
        choices=["auto", "metal", "optix", "cuda", "hip", "oneapi", "cpu"],
        default="auto",
    )
    r.add_argument(
        "--threads",
        type=int,
        choices=range(1, 65),
        metavar="1..64",
        default=min(6, os.cpu_count() or 1),
    )
    r.set_defaults(handler=render)
    args = parser.parse_args()
    args.handler(args)


if __name__ == "__main__":
    main()
