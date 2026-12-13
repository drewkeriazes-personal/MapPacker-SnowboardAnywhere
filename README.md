# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

169 attempts logged, 100 failed. Recovered inline: 225 calls; job re-runs: 42; real failures: 45. Retried runs: 29, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 395 | 165 | 129 | 36 |
| elevation.nationalmap.gov | 1790 | 81 | 81 | 0 |
| libdrive.ethz.ch | 250 | 53 | 1 | 52 |
| tnmaccess.nationalmap.gov | 118 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 118 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 904 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 100 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 55 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| probe / data hosts | 23 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

