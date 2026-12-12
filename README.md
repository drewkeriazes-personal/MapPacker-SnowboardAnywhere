# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

149 attempts logged, 80 failed. Recovered inline: 179 calls; job re-runs: 27; real failures: 45. Retried runs: 16, of them passed in the end: 1 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 364 | 151 | 115 | 36 |
| elevation.nationalmap.gov | 1585 | 50 | 50 | 0 |
| libdrive.ethz.ch | 229 | 32 | 1 | 31 |
| tnmaccess.nationalmap.gov | 105 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 105 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 801 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 80 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 35 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 25 |
| build / fetch | 23 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 10 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

