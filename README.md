# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

207 attempts logged, 136 failed. Recovered inline: 236 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 433 | 187 | 139 | 48 |
| libdrive.ethz.ch | 288 | 91 | 1 | 90 |
| elevation.nationalmap.gov | 1828 | 81 | 81 | 0 |
| overpass.private.coffee | 28 | 28 | 1 | 27 |
| download.geofabrik.de | 156 | 23 | 0 | 23 |
| lz4.overpass-api.de | 27 | 19 | 3 | 16 |
| tnmaccess.nationalmap.gov | 156 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 1014 | 4 | 4 | 126 |
| web.archive.org | 156 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 136 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 91 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 59 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

