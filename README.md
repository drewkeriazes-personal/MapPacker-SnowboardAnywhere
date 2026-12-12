# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

126 attempts logged, 70 failed. Recovered inline: 131 calls; job re-runs: 18; real failures: 45. Retried runs: 11, of them passed in the end: 1 (9%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 299 | 118 | 88 | 30 |
| elevation.nationalmap.gov | 1409 | 36 | 36 | 0 |
| overpass.private.coffee | 15 | 15 | 1 | 14 |
| lz4.overpass-api.de | 14 | 12 | 2 | 10 |
| download.geofabrik.de | 85 | 11 | 0 | 11 |
| libdrive.ethz.ch | 199 | 2 | 1 | 1 |
| planetarycomputer.microsoft.com | 671 | 2 | 2 | 126 |
| tnmaccess.nationalmap.gov | 85 | 2 | 1 | 1 |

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

