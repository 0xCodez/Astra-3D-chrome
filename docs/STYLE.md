# Photographing polished metal

The key visual test is a moving horizon. At phone size, the metal should still describe a landscape, and the shape should still be legible when the reflections disappear. Start with the [Blue Hour preset](../styles/blue-hour.json).

## Set the reflection before the exposure

1. Give the object a continuous outer skin. Watch for normal discontinuities at seams and long, thin triangles on curved faces. Use real thickness at lips and openings.
2. Make a clay pass at frames 0, 120 and 239. Look through the gap under the wing and between each nacelle and the fuselage. Adjust the camera until the parts separate.
3. Restore the material. Put a light upper sky, a darker band near the horizon and something identifiable behind the camera. Large chrome faces often point away from the visible background. Look for the source of the reflection in 3D.
4. Adjust the surface normals and light direction while the star filter is off. Let polished edges cross a bright source for a few frames. Then bring back grain and diffraction.

## Material palette

| Name from `pack()` | Roughness | Role |
| --- | ---: | --- |
| `chrome` | 0.046 | Main polished skin |
| `bright` | 0.025 | Thin machined lips and chamfers |
| `satin` | 0.165 | Brushed joints and secondary metal |
| `dark` | 0.196 | Anodised details |
| `seal` | 0.52 | Recesses, rubber and window seals |
| `glass` | 0.06 | Reflective smoked glazing, with its own base and coat |

Keep cavities, glass and tyres distinct. Reserve the brightest silver for surfaces narrow enough to show a travelling highlight. Check a dark opening and a broad face in the same crop.

## Camera and sky

Edit `work/<name>/look.json` for one project. All transforms use metres, Z up. `scene.eye` and `scene.at` set the view. `lens` is the focal length in millimetres on a 36 mm horizontal sensor. `shift` uses Blender camera shift units. `roll` rotates the frame in degrees. `bank` sets the initial Y rotation of the subject. A rig can subsequently animate that angle. `stop` controls depth of field, with zero disabling it.

The `key` vector points toward the sun. `colour` and `sun` set the lamp, `sky` scales the environment, and `weather` holds the sky mode, two cloud offsets and a coverage parameter. The quality preset selects the sampling interval and sky resolution. For final reflection tests, leave `--plain-sky` off.

## Lens and grain

| Control under `lens` | How to read it |
| --- | --- |
| `gain` and `bias` | Exposure in stops, then three channel multipliers |
| `ink` | Blue density in the shadows |
| `sat` and `contrast` | Colour separation and slope of the display response |
| `angle` and `split` | Aperture orientation in degrees and spectral separation |
| `strength` | Scales the added diffraction response. Set zero to inspect the raw highlights |
| `grain` | Random emulsion amplitude. Zero also disables the screen |
| `screen` | Fine rotated print pattern. Zero leaves only random grain |
| `marks` | Search locations for the star filter |

A mark is `[u, v, width, power]`. The origin is the upper left, with u and v normalised by frame width and height. Width is relative to image width. Start with a single mark on an exposed edge in the reference pose. A suggested starting value for the third and fourth fields is `0.18, 1.2`.

The camera casts a ray near each mark before animation. The resulting search centre is attached to the subject root. For moving pieces, keep its displacement within the local search radius. The detector checks the object pass, luminance and local contrast. For a sequence it follows nearby peaks, smooths their energy and handles missing frames as separate runs. A single image with empty marks uses automatic candidates. A sequence with empty marks keeps only the natural highlights and bloom.

The seed is `2701 + frame`. A single test frame can differ from its place in a longer run because the optical tracker uses neighbouring samples. Different Cycles devices and denoisers can also vary slightly.

## Review the result

Inspect the first and last frames at a phone width, then the rim of an opening, the largest reflection and the sky at 1:1. Step across each major flash. A cloud should move behind the aircraft and through the silver. A bright core should keep an edge. Compare the same region with `strength`, `screen` and `grain` individually set to zero to identify the source of an artefact.
