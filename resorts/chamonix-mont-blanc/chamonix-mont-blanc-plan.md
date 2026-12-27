# Chamonix Mont-Blanc: data plan

Planned 2026-12-26 by `pipeline/resort.py plan chamonix-mont-blanc`. EPSG:32632 (32N), origin 337200, 5086450. Ski area 19.3 km across, buffer 1000 m, box 12.8 x 18.1 km, elevation 980 to 4806 m (Mapterhorn z12).

**Tier: bronze** (held there by: surface)

| Layer | Source | Year | Resolution | Items | Size | Tier |
|---|---|---|---|---|---|---|
| Terrain, resort | Mapterhorn z16 (finest there z17: MNT LiDAR HD, swissALTI3D, RGE ALTI® 1m Metropolitan France, Modello Digitale del Terreno (DTM), RGE ALTI® 5m Metropolitan France) |  | 0.8 m | 1408 | 148 MB | silver |
| Terrain, mid ring | Mapterhorn z13 |  | 7 m | 182 | 19 MB |  |
| Terrain, far ring | Mapterhorn |  | z11 | 240 | 25 MB |  |
| Trees | stands from the ETH canopy height and WorldCover (no lidar: no crowns, far tree ring generated on them) | 2020, 2021 | 10 m | | (land cover) | silver |
| Surface masks | ESA WorldCover 2021 classes (no NAIP) | 2021 | 10 m | | (land cover) | bronze |
| Land cover, far terrain, masks and stands | ESA WorldCover 2021 + ETH canopy height 2020 (3 degree tiles) | 2021, 2020 | 10 m | 8 | 1,492 MB |  |
| Runs, lifts, buildings | OSM via Overpass (Geofabrik extract: france) |  |  | 5 | 19 MB |  |
| Grooming | none | | | | | |

Total about **1,703 MB**.

Lidar size is points x 8.8 bytes (LAZ), raster sizes are pixels x bytes per pixel, both measured on Vail's raw data.

## Notes

- outside the US: terrain from Mapterhorn z16 (0.8 m; it has z17 here, from MNT LiDAR HD, swissALTI3D, RGE ALTI® 1m Metropolitan France, Modello Digitale del Terreno (DTM), RGE ALTI® 5m Metropolitan France), the mid ring from z13 (7 m)
- no EPT lidar over the box: the trees are stands from the ETH canopy height and WorldCover (Silver trees), no crowns, the far tree ring generated on them
- no NAIP: rock, scree and canopy masks from ESA WorldCover 10 m (Bronze surface)
- outside the US: no LANDFIRE; tree species from elevation and aspect
- no archived Vail Resorts terrain status page: groomed runs come from OSM tags only

## Left out

- Courmayeur: 228 run and lift ways by OSM id
- Téléphérique des Glaciers: 1 run and lift ways by OSM id

## Next

- `start_run` is empty: it is picked after the build.
- `python pipeline/gen_manifest.py chamonix-mont-blanc`, then `pipeline/fetch.ps1 -Slug chamonix-mont-blanc -RawDir <dir>` on Drew's PC.
