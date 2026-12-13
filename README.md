# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

178 attempts logged, 108 failed. Recovered inline: 227 calls; job re-runs: 50; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 404 | 170 | 131 | 39 |
| elevation.nationalmap.gov | 1799 | 81 | 81 | 0 |
| libdrive.ethz.ch | 259 | 62 | 1 | 61 |
| overpass.private.coffee | 19 | 19 | 1 | 18 |
| tnmaccess.nationalmap.gov | 127 | 17 | 7 | 10 |
| download.geofabrik.de | 127 | 16 | 0 | 16 |
| lz4.overpass-api.de | 18 | 14 | 2 | 12 |
| planetarycomputer.microsoft.com | 931 | 4 | 4 | 126 |
| web.archive.org | 127 | 3 | 0 | 3 |

**By host**

| host | failures |
|---|---|
| (none) | 108 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 63 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 31 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

