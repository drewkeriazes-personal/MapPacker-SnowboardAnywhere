# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

153 attempts logged, 84 failed. Recovered inline: 195 calls; job re-runs: 29; real failures: 45. Retried runs: 16, of them passed in the end: 1 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 374 | 153 | 117 | 36 |
| elevation.nationalmap.gov | 1701 | 63 | 63 | 0 |
| libdrive.ethz.ch | 235 | 38 | 1 | 37 |
| tnmaccess.nationalmap.gov | 105 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 105 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 847 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 84 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 39 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 27 |
| build / fetch | 25 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 10 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

