# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

180 attempts logged, 109 failed. Recovered inline: 228 calls; job re-runs: 51; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 406 | 172 | 132 | 40 |
| elevation.nationalmap.gov | 1801 | 81 | 81 | 0 |
| libdrive.ethz.ch | 261 | 64 | 1 | 63 |
| overpass.private.coffee | 20 | 20 | 1 | 19 |
| download.geofabrik.de | 129 | 17 | 0 | 17 |
| tnmaccess.nationalmap.gov | 129 | 17 | 7 | 10 |
| lz4.overpass-api.de | 19 | 15 | 2 | 13 |
| planetarycomputer.microsoft.com | 936 | 4 | 4 | 126 |
| web.archive.org | 129 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 109 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 64 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 32 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

