# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

203 attempts logged, 132 failed. Recovered inline: 234 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 429 | 184 | 137 | 47 |
| libdrive.ethz.ch | 284 | 87 | 1 | 86 |
| elevation.nationalmap.gov | 1824 | 81 | 81 | 0 |
| overpass.private.coffee | 27 | 27 | 1 | 26 |
| download.geofabrik.de | 152 | 22 | 0 | 22 |
| lz4.overpass-api.de | 26 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 152 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 1003 | 4 | 4 | 126 |
| web.archive.org | 152 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 132 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 87 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 55 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

