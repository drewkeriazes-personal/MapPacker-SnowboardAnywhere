# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

182 attempts logged, 111 failed. Recovered inline: 228 calls; job re-runs: 53; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 408 | 172 | 132 | 40 |
| elevation.nationalmap.gov | 1803 | 81 | 81 | 0 |
| libdrive.ethz.ch | 263 | 66 | 1 | 65 |
| overpass.private.coffee | 20 | 20 | 1 | 19 |
| download.geofabrik.de | 131 | 17 | 0 | 17 |
| tnmaccess.nationalmap.gov | 131 | 17 | 7 | 10 |
| lz4.overpass-api.de | 19 | 15 | 2 | 13 |
| planetarycomputer.microsoft.com | 942 | 4 | 4 | 126 |
| web.archive.org | 131 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 111 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 66 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 34 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

