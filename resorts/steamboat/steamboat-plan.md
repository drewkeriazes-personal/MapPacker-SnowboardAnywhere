# Steamboat: data plan

Planned 2026-12-20 by `pipeline/resort.py plan steamboat`. EPSG:26913 (13N), origin 349900, 4479850. Ski area 8.2 km across, buffer 1000 m, box 8.0 x 7.9 km, elevation 2055 to 3222 m (Mapterhorn z12).

**Tier: silver** (held there by: trees)

| Layer | Source | Year | Resolution | Items | Size | Tier |
|---|---|---|---|---|---|---|
| Terrain, resort | 3DEP ImageServer; 1 m tiles: CO_CONMGaps_D24, CO_NorthwestCO_2020_D20 (100% of the box) |  | 1 m | 36 | 267 MB | gold |
| Terrain, mid ring | 3DEP ImageServer |  | 10 m | 4 | 65 MB |  |
| Terrain, far ring | Mapterhorn |  | z11 | 196 | 21 MB |  |
| Lidar | EPT CO_NWCO_2_2020 (70% of the box, QL 2, 6.8 pts/m2) | 2020-06 to 2021-08, mixed | depth 10: 2.2 m | 679, 29 M points | 255 MB | silver |
| Lidar, far tree ring | same, 5000 m round the box | | depth 9: 4.3 m | 803 | 265 MB | |
| Imagery | Planetary Computer naip 2023 30cm | 2023 | 1 m | 12 | 159 MB | gold |
| Land cover, far terrain | ESA WorldCover 2021 + ETH canopy height 2020 (3 degree tiles) | 2021, 2020 | 10 m | 2 | 373 MB |  |
| Vegetation type | LANDFIRE EVT, EVC, EVH (`fetch_landfire.mjs`) | | 30 m | | 2 MB | |
| Runs, lifts, buildings | OSM via Overpass (Geofabrik extract: us/colorado) |  |  | 5 | 19 MB |  |
| Place names | USGS GNIS summits (CO, WY), Census towns |  |  | 4 | 11 MB |  |
| Grooming | none | | | | | |

Total about **1,437 MB**.

Lidar size is points x 8.8 bytes (LAZ), raster sizes are pixels x bytes per pixel, both measured on Vail's raw data.

## Notes

- CO_NWCO_2_2020 was flown 2020-06 to 2021-08, across seasons: deciduous crowns may read low where it was flown leaf-off
- no archived Vail Resorts terrain status page: groomed runs come from OSM tags only

## Next

- `start_run` is empty: it is picked after the build.
- `python pipeline/gen_manifest.py steamboat`, then `pipeline/fetch.ps1 -Slug steamboat -RawDir <dir>` on Drew's PC.
