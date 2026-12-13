# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

201 attempts logged, 130 failed. Recovered inline: 234 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 427 | 184 | 137 | 47 |
| libdrive.ethz.ch | 282 | 85 | 1 | 84 |
| elevation.nationalmap.gov | 1822 | 81 | 81 | 0 |
| overpass.private.coffee | 27 | 27 | 1 | 26 |
| download.geofabrik.de | 150 | 21 | 0 | 21 |
| lz4.overpass-api.de | 26 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 150 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 997 | 4 | 4 | 126 |
| web.archive.org | 150 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 130 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 85 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 53 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

