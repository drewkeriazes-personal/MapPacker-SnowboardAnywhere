# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

195 attempts logged, 124 failed. Recovered inline: 233 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 421 | 182 | 136 | 46 |
| elevation.nationalmap.gov | 1816 | 81 | 81 | 0 |
| libdrive.ethz.ch | 276 | 79 | 1 | 78 |
| overpass.private.coffee | 26 | 26 | 1 | 25 |
| download.geofabrik.de | 144 | 21 | 0 | 21 |
| lz4.overpass-api.de | 25 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 144 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 979 | 4 | 4 | 126 |
| web.archive.org | 144 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 124 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 79 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 47 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

