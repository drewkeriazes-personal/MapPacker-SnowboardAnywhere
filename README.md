# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

196 attempts logged, 125 failed. Recovered inline: 233 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 422 | 182 | 136 | 46 |
| elevation.nationalmap.gov | 1817 | 81 | 81 | 0 |
| libdrive.ethz.ch | 277 | 80 | 1 | 79 |
| overpass.private.coffee | 26 | 26 | 1 | 25 |
| download.geofabrik.de | 145 | 21 | 0 | 21 |
| lz4.overpass-api.de | 25 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 145 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 982 | 4 | 4 | 126 |
| web.archive.org | 145 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 125 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 80 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 48 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

