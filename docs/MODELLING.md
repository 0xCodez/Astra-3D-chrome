# Model interface

Start with `python chrome.py new instrument "A polished instrument in low sun"`. This copies [the example](../examples/orbit.py) into `work/instrument/model.py`. Blender executes the selected Python file. Review any code you bring in from another source.

## Geometry

`build(materials)` creates the subject. Blender objects added while this function runs receive object index 1. Top-level pieces are parented to a common root. Internal hierarchies stay intact. The function does not need to return anything.

For example, replace the starter's `build` with this bearing. Keep the existing `Rig` class for a turn test.

```python
def build(materials):
    from silver import Z, Y, ring, egg, rod

    ring("Outer race", (0, 0, 0), Y, 0.65, 0.075, materials["chrome"], 120)
    ring("Inside rim", (0, 0, 0), Y, 0.48, 0.012, materials["bright"], 120)
    egg("Hub", (0, 0, 0), (0.16, 0.09, 0.16), materials["satin"], 48)
    rod("Pin", -Z * 0.63, Z * 0.63, 0.022, materials["bright"], 24)
```

[Geometry helpers](../kit/silver.py) include closed grids, swept surfaces, rounded blocks, rods, rings, cable curves and indexed polygon meshes. Use `grid` with a NumPy array of shape `(U, V, 3)`. Set `loop_u` or `loop_v` for a periodic axis and omit its duplicate endpoint. Reverse winding when the outside faces in.

## Surroundings

The optional `environment(cfg)` runs after sky construction on the portrait pass. Put terrain, background, reflected architecture and props there. They remain outside the hero mask and the clay and wire views. Use the vectors `cfg["origin"]`, `cfg["target"]`, `cfg["right"]` and `cfg["forward"]` for camera-relative staging.

## Animation

`Rig(job, cfg, camera, root, parts)` is instantiated once. Store original transforms and vertex positions in the constructor. `pose(frame)` runs before the render and returns a JSON-compatible dictionary of measurements. Derive position from the absolute frame to make sparse renders possible. For a nonmoving test, use this rig.

```python
class Rig:
    def __init__(self, job, cfg, camera, root, parts):
        self.fps = job["style"]["fps"]

    def pose(self, frame):
        return {"seconds": frame / self.fps}
```

The bundled jet has a specialised [formation rig](../kit/flight.py). Its cloud displacement, camera position, fan rotation and wing deflection use the same flight clock. Start from `examples/orbit.py` for a project that does not need those aircraft-specific controls.

## File contract

| File inside `renders/<take>/<pass>/` | Contents |
| --- | --- |
| `job.json` | Resolved preset and local paths. Keep this local |
| `120.exr` | Half-float linear colour with object index |
| `120.json` | Camera, device, elapsed time, projections and custom rig measurements |
| `120.png` | Finished image tagged with an sRGB profile |
| `measurements.json` | Subject coverage, near-white area and active glints |
| `preview.mp4` and `probe.json` | Optional movie and verified video stream metadata |

Look at the image as well as the measurements. A plausible total coverage can hide a clipped wingtip or a broken reflection.
