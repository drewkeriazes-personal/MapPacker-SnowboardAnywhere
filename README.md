# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

193 attempts logged, 122 failed. Recovered inline: 231 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 419 | 180 | 134 | 46 |
| elevation.nationalmap.gov | 1814 | 81 | 81 | 0 |
| libdrive.ethz.ch | 274 | 77 | 1 | 76 |
| overpass.private.coffee | 26 | 26 | 1 | 25 |
| download.geofabrik.de | 142 | 21 | 0 | 21 |
| lz4.overpass-api.de | 25 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 142 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 974 | 4 | 4 | 126 |
| web.archive.org | 142 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 122 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 77 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 45 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

