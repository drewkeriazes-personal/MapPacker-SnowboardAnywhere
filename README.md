# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

192 attempts logged, 121 failed. Recovered inline: 230 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 418 | 179 | 133 | 46 |
| elevation.nationalmap.gov | 1813 | 81 | 81 | 0 |
| libdrive.ethz.ch | 273 | 76 | 1 | 75 |
| overpass.private.coffee | 26 | 26 | 1 | 25 |
| download.geofabrik.de | 141 | 21 | 0 | 21 |
| lz4.overpass-api.de | 25 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 141 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 971 | 4 | 4 | 126 |
| web.archive.org | 141 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 121 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 76 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 44 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

