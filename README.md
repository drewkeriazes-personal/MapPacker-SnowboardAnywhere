# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

189 attempts logged, 118 failed. Recovered inline: 229 calls; job re-runs: 60; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 415 | 177 | 132 | 45 |
| elevation.nationalmap.gov | 1810 | 81 | 81 | 0 |
| libdrive.ethz.ch | 270 | 73 | 1 | 72 |
| overpass.private.coffee | 25 | 25 | 1 | 24 |
| download.geofabrik.de | 138 | 21 | 0 | 21 |
| lz4.overpass-api.de | 24 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 138 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 962 | 4 | 4 | 126 |
| web.archive.org | 138 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 118 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 73 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 41 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

