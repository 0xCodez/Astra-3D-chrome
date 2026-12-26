# From a clean checkout to a film

## 1. Prepare the tools

Use a Python 3.11+ virtual environment from the repository root. Blender has its own Python environment. The four libraries below run in the external environment during development of the raw frames.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python chrome.py doctor
python -m unittest discover -s tests -v
```

The examples use a POSIX shell. On Windows, run `.venv\Scripts\Activate.ps1` in PowerShell after creating the environment. The command driver looks up Blender on PATH and then tries the standard application path on macOS. An explicit `BLENDER` value should be the executable, including the binary inside a macOS app bundle. You can set `CXX`, `FFMPEG` and `FFPROBE` in the same way.

| Dependency | Used for |
| --- | --- |
| Blender 5.x, Cycles, OpenImageDenoise | Modelling, lighting, passes and raw exposures |
| NumPy, SciPy, Pillow, OpenEXR | Colour, mask, optical effects, measurements and PNG output |
| C++17 compiler with a Unix-style driver | Compiling the cloud integrator once per take. Use `--plain-sky` to skip it |
| FFmpeg and ffprobe | `--movie`, H.264 encoding and stream checks |

## 2. Establish the camera

```sh
python chrome.py render --take shape --view clay --frames 0,120,239 --device cpu
python chrome.py render --take light --view all --frames 120 --quality proof
```

The first command tests the silhouette without compiling a sky. The second produces a matched set of three images. A named backend must exist. `--device auto` tries the supported GPU backends and falls back to CPU. Use `--threads 3` to leave more CPU time free. Every take uses a new directory. Change the name to preserve a previous result.

| Quality | Width × height | Portrait samples | Use |
| --- | --- | ---: | --- |
| `draft` | 420 × 594 | 8 | Blocking and short movements |
| `proof` | 700 × 990 | 20 | Reflection direction and glints |
| `print` | 1400 × 1980 | 48 | Finished portrait |

## 3. Expose a short run

```sh
python chrome.py render --take glint --frames 100:124 --movie
```

Frames are numbered from 0. The last index of a range is excluded. This command renders frames 100 through 123 and encodes exactly one second. Check `renders/glint/portrait/preview.mp4`, `measurements.json` and `probe.json`. For a full ten seconds, use `--frames 0:240 --movie` and a new take name. Budget disk space for 240 raw frames as well as the film. A single print frame is a useful timing test before a long run.

## 4. Create a subject

```sh
python chrome.py new sundial "A chrome sundial above a dark stone terrace"
python chrome.py render --project sundial --take sundial-light --plain-sky
```

Edit `work/sundial/model.py` and `work/sundial/look.json`. The starter remains a lighting gauge until you replace the model. Write visual observations in `REFERENCES.md`. To review geometry and colour, use the [model interface](docs/MODELLING.md) and [style notes](docs/STYLE.md).

## Common failures

- **Blender exits early.** Check `BLENDER` and try `--device cpu`. The terminal contains the Blender traceback.
- **The sky compiler fails.** Set `CXX` to a C++17 compiler such as `clang++`, or start with `--plain-sky`. This mode uses a static analytic sky, so the jet loses cloud parallax.
- **Empty subject mask.** Check camera direction, units and which objects are added inside `build`. The mask must contain a subject on every requested frame.
- **Existing take.** Use a fresh `--take`. An interrupted take keeps its intermediate files.
- **No movie.** Movies use consecutive portrait frames. `--view all` also works and uses only its portrait pass for the movie. The picture has no audio stream.
