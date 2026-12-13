# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

191 attempts logged, 120 failed. Recovered inline: 230 calls; job re-runs: 62; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 417 | 178 | 133 | 45 |
| elevation.nationalmap.gov | 1812 | 81 | 81 | 0 |
| libdrive.ethz.ch | 272 | 75 | 1 | 74 |
| overpass.private.coffee | 25 | 25 | 1 | 24 |
| download.geofabrik.de | 140 | 21 | 0 | 21 |
| lz4.overpass-api.de | 24 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 140 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 968 | 4 | 4 | 126 |
| web.archive.org | 140 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 120 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 75 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 43 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

