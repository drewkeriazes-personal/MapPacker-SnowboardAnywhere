# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

137 attempts logged, 72 failed. Recovered inline: 157 calls; job re-runs: 20; real failures: 45. Retried runs: 13, of them passed in the end: 1 (7%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 327 | 138 | 103 | 35 |
| elevation.nationalmap.gov | 1460 | 43 | 43 | 0 |
| libdrive.ethz.ch | 214 | 17 | 1 | 16 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 96 | 12 | 0 | 12 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| tnmaccess.nationalmap.gov | 96 | 10 | 4 | 6 |
| planetarycomputer.microsoft.com | 730 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 72 |

**By reason**

| reason | failures |
|---|---|
| unknown (real) | 28 |
| log-unreadable (transient) | 27 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / fetch | 21 |
| build / build | 21 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 8 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

