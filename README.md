# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

146 attempts logged, 77 failed. Recovered inline: 177 calls; job re-runs: 25; real failures: 45. Retried runs: 16, of them passed in the end: 1 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 358 | 149 | 113 | 36 |
| elevation.nationalmap.gov | 1544 | 50 | 50 | 0 |
| libdrive.ethz.ch | 224 | 27 | 1 | 26 |
| tnmaccess.nationalmap.gov | 104 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 104 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 772 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 77 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 32 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 24 |
| build / fetch | 22 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 9 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

