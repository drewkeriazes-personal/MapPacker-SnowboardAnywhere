# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

186 attempts logged, 115 failed. Recovered inline: 228 calls; job re-runs: 57; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 412 | 175 | 132 | 43 |
| elevation.nationalmap.gov | 1807 | 81 | 81 | 0 |
| libdrive.ethz.ch | 267 | 70 | 1 | 69 |
| overpass.private.coffee | 23 | 23 | 1 | 22 |
| download.geofabrik.de | 135 | 20 | 0 | 20 |
| tnmaccess.nationalmap.gov | 135 | 17 | 7 | 10 |
| lz4.overpass-api.de | 22 | 17 | 2 | 15 |
| planetarycomputer.microsoft.com | 954 | 4 | 4 | 126 |
| web.archive.org | 135 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 115 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 70 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 38 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

