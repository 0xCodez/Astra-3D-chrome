# Sources and credits

The public code builds its geometry, sky, lighting and optical response procedurally. Gallery JPEGs and the demo are exported illustrations. The renderer does not load them.

- The [airframe sheet](https://www.aerocontact.com/public/img/aviaexpo/produits/catalogues/85/G650SpecSheet.pdf) informed the wing span, taper, cabin proportions and spacing of the oval windows. The jet is an artistic model.
- [Cloud Gate seen from the east](https://en.wikipedia.org/wiki/File:Cloud_Gate_(The_Bean)_from_east%27.jpg) illustrates the narrow separation between reflected sky and dark ground on a convex surface.
- A [star filter study](https://commons.wikimedia.org/wiki/File:Pictures_With_Star_filter_03.jpg) informed the common orientation of rays around the brightest highlights.
- The [boat study](https://images.sandemanyachtcompany.co.uk/uploads/pdf/ZOOM%20-%20Sandeman.pdf) informed the raked stem, curved windscreen and deck hardware in the fifth gallery image.

## Terrain in the gallery

Some mountain relief in the gallery was built from numeric Skadi elevation grids and altered in scale, position and height. See [AWS Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) and [Tilezen attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md). Europe terrain data produced using Copernicus data and information funded by the European Union, EU-DEM layers. SRTM data courtesy of the U.S. Geological Survey. The gallery depicts imagined settings. No elevation tile is required by the jet or starter model.

## Production

Blender and Cycles for geometry, shading and raw exposures. C++ for sky integration. OpenEXR, NumPy, SciPy and Pillow for development and export. FFmpeg for the preview encode. The demo's air and turbine sound was synthesised for the film. It contains no music or sampled recordings.

The external links document visual research. No source photographs, stock footage, downloaded models or reference audio are included.
