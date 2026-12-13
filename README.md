# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

173 attempts logged, 104 failed. Recovered inline: 225 calls; job re-runs: 46; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 399 | 168 | 129 | 39 |
| elevation.nationalmap.gov | 1794 | 81 | 81 | 0 |
| libdrive.ethz.ch | 254 | 57 | 1 | 56 |
| overpass.private.coffee | 19 | 19 | 1 | 18 |
| tnmaccess.nationalmap.gov | 122 | 17 | 7 | 10 |
| download.geofabrik.de | 122 | 16 | 0 | 16 |
| lz4.overpass-api.de | 18 | 14 | 2 | 12 |
| planetarycomputer.microsoft.com | 916 | 4 | 4 | 126 |
| web.archive.org | 122 | 3 | 0 | 3 |

**By host**

| host | failures |
|---|---|
| (none) | 104 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 59 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| probe / data hosts | 27 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

