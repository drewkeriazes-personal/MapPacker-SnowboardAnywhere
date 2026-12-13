# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

185 attempts logged, 114 failed. Recovered inline: 228 calls; job re-runs: 56; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 411 | 175 | 132 | 43 |
| elevation.nationalmap.gov | 1806 | 81 | 81 | 0 |
| libdrive.ethz.ch | 266 | 69 | 1 | 68 |
| overpass.private.coffee | 23 | 23 | 1 | 22 |
| download.geofabrik.de | 134 | 19 | 0 | 19 |
| tnmaccess.nationalmap.gov | 134 | 17 | 7 | 10 |
| lz4.overpass-api.de | 22 | 17 | 2 | 15 |
| planetarycomputer.microsoft.com | 951 | 4 | 4 | 126 |
| web.archive.org | 134 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 114 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 69 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 37 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

