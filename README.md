# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

172 attempts logged, 103 failed. Recovered inline: 225 calls; job re-runs: 45; real failures: 45. Retried runs: 32, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 398 | 167 | 129 | 38 |
| elevation.nationalmap.gov | 1793 | 81 | 81 | 0 |
| libdrive.ethz.ch | 253 | 56 | 1 | 55 |
| overpass.private.coffee | 18 | 18 | 1 | 17 |
| tnmaccess.nationalmap.gov | 121 | 17 | 7 | 10 |
| download.geofabrik.de | 121 | 15 | 0 | 15 |
| lz4.overpass-api.de | 17 | 13 | 2 | 11 |
| planetarycomputer.microsoft.com | 913 | 4 | 4 | 126 |
| web.archive.org | 121 | 2 | 0 | 2 |

**By host**

| host | failures |
|---|---|
| (none) | 103 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 58 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| probe / data hosts | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

