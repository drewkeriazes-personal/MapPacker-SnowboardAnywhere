# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

202 attempts logged, 131 failed. Recovered inline: 234 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 428 | 184 | 137 | 47 |
| libdrive.ethz.ch | 283 | 86 | 1 | 85 |
| elevation.nationalmap.gov | 1823 | 81 | 81 | 0 |
| overpass.private.coffee | 27 | 27 | 1 | 26 |
| download.geofabrik.de | 151 | 21 | 0 | 21 |
| lz4.overpass-api.de | 26 | 18 | 3 | 15 |
| tnmaccess.nationalmap.gov | 151 | 17 | 7 | 10 |
| planetarycomputer.microsoft.com | 1000 | 4 | 4 | 126 |
| web.archive.org | 151 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 131 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 86 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 54 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

