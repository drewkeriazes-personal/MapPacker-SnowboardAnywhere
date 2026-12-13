# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

184 attempts logged, 113 failed. Recovered inline: 228 calls; job re-runs: 55; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 410 | 174 | 132 | 42 |
| elevation.nationalmap.gov | 1805 | 81 | 81 | 0 |
| libdrive.ethz.ch | 265 | 68 | 1 | 67 |
| overpass.private.coffee | 22 | 22 | 1 | 21 |
| download.geofabrik.de | 133 | 19 | 0 | 19 |
| tnmaccess.nationalmap.gov | 133 | 17 | 7 | 10 |
| lz4.overpass-api.de | 21 | 17 | 2 | 15 |
| planetarycomputer.microsoft.com | 948 | 4 | 4 | 126 |
| web.archive.org | 133 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 113 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 68 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 36 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

