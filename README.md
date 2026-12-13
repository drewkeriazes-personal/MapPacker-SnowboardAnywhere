# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

188 attempts logged, 117 failed. Recovered inline: 228 calls; job re-runs: 59; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 414 | 176 | 132 | 44 |
| elevation.nationalmap.gov | 1809 | 81 | 81 | 0 |
| libdrive.ethz.ch | 269 | 72 | 1 | 71 |
| overpass.private.coffee | 24 | 24 | 1 | 23 |
| download.geofabrik.de | 137 | 21 | 0 | 21 |
| tnmaccess.nationalmap.gov | 137 | 17 | 7 | 10 |
| lz4.overpass-api.de | 23 | 17 | 2 | 15 |
| planetarycomputer.microsoft.com | 960 | 4 | 4 | 126 |
| web.archive.org | 137 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 117 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 72 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 40 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

