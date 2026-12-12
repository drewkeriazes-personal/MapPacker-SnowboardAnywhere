# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

132 attempts logged, 70 failed. Recovered inline: 141 calls; job re-runs: 18; real failures: 45. Retried runs: 11, of them passed in the end: 1 (9%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 314 | 128 | 97 | 31 |
| elevation.nationalmap.gov | 1415 | 36 | 36 | 0 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| download.geofabrik.de | 91 | 12 | 0 | 12 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| libdrive.ethz.ch | 205 | 8 | 1 | 7 |
| tnmaccess.nationalmap.gov | 91 | 5 | 2 | 3 |
| planetarycomputer.microsoft.com | 689 | 2 | 2 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 70 |

**By reason**

| reason | failures |
|---|---|
| unknown (real) | 28 |
| log-unreadable (transient) | 25 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / fetch | 20 |
| build / build | 20 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 8 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

