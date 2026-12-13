# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

175 attempts logged, 105 failed. Recovered inline: 225 calls; job re-runs: 47; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 401 | 168 | 129 | 39 |
| elevation.nationalmap.gov | 1796 | 81 | 81 | 0 |
| libdrive.ethz.ch | 256 | 59 | 1 | 58 |
| overpass.private.coffee | 19 | 19 | 1 | 18 |
| tnmaccess.nationalmap.gov | 124 | 17 | 7 | 10 |
| download.geofabrik.de | 124 | 16 | 0 | 16 |
| lz4.overpass-api.de | 18 | 14 | 2 | 12 |
| planetarycomputer.microsoft.com | 922 | 4 | 4 | 126 |
| web.archive.org | 124 | 3 | 0 | 3 |

**By host**

| host | failures |
|---|---|
| (none) | 105 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 60 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| probe / data hosts | 28 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

