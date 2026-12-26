![Astra 3D Chrome. A polished helicopter above a snow ridge.](studies/cover.jpg)

# Astra 3D Chrome

A Blender and Python studio for portrait films in mirror metal. Start with a working aircraft, fly a tracking camera through a procedural sky, then bring your own geometry. The same camera produces the finished photograph, a clay study and a wireframe.

**[Watch the ten-second flight](https://raw.githubusercontent.com/0xCodez/Astra-3D-chrome/main/studies/flight.mp4)** · [First render](START_HERE.md) · [Lighting and lens](docs/STYLE.md) · [Model interface](docs/MODELLING.md) · [История и запуск на русском](docs/RU.md)

<p align="center">
  <img src="studies/car.jpg" width="19%" alt="A silver sports car in snow">
  <img src="studies/jet.jpg" width="19%" alt="Jet in a turn">
  <img src="studies/heli.jpg" width="19%" alt="Mountain helicopter">
  <img src="studies/castle.jpg" width="19%" alt="Silver castle above a valley">
  <img src="studies/riva.jpg" width="19%" alt="Runabout on a lake">
</p>

## First exposure

Use Python 3.11 or newer, Blender 5.x with Cycles and a C++17 compiler. The simple lighting mode works without a compiler. FFmpeg with libx264 and ffprobe are needed for movies. Tested with Blender 5.3.1 on macOS.

```sh
git clone https://github.com/0xCodez/Astra-3D-chrome.git
cd Astra-3D-chrome
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python chrome.py doctor
python chrome.py render --take altitude --view all
```

Open `renders/altitude/portrait/120.png`. Compare it with `clay/120.png` and `wire/120.png` under the same take. The images below are the production studies. A draft uses fewer samples and a lower sky resolution.

| Metal | Clay | Wire |
|:---:|:---:|:---:|
| [![Jet, colour](studies/jet.jpg)](studies/jet.jpg) | [![Jet, form](studies/jet-clay.jpg)](studies/jet-clay.jpg) | [![Jet, topology](studies/jet-wire.jpg)](studies/jet-wire.jpg) |

## Make another subject

```sh
python chrome.py new orbit "A polished ring catches the last light above the clouds"
python chrome.py render --project orbit --take silhouette --view clay
python chrome.py render --project orbit --take movement --frames 108:132 --movie
```

The first command creates `work/orbit/` with a written brief, an editable Python model, camera and lens settings, and observation sheets. A twisted ring and a small sphere give you a surface for lighting tests. Replace them in `model.py`. The brief is a production note. The mesh and animation come entirely from code.

## What shapes the image

- **Reflections.** A sky integrated in C++ surrounds the camera and appears in the surface. The aircraft changes bank and heading with time.
- **Materials.** Polished faces, bright edges, satin joints, smoked glass and dark seals each have their own response.
- **Optics.** An object mask limits the search for glints. The lens tracks local radiance peaks as the subject moves. A soft shoulder preserves bright edges. Film grain is seeded per exposure.
- **Inspection.** Keep the linear OpenEXR, camera transform, glint coordinates and coverage measurements beside each finished PNG. A movie is decoded by ffprobe and checked for frame count, dimensions, format and rate.

## Scope

The kit includes the jet source, a starter model, rendering tools and five selected studies. The other four subjects are gallery examples. The flight demo includes original synthesised effects. The CLI exports silent picture for a separate mix. The workflow runs locally. Study files are optional and never enter a shader.

[Start here](START_HERE.md) · [Code guide for assistants](AGENTS.md) · [Sources and credits](docs/SOURCES.md) · [Flight MP4 in this repository](studies/flight.mp4)
