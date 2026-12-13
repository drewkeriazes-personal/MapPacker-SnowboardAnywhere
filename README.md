# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

183 attempts logged, 112 failed. Recovered inline: 228 calls; job re-runs: 54; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 409 | 173 | 132 | 41 |
| elevation.nationalmap.gov | 1804 | 81 | 81 | 0 |
| libdrive.ethz.ch | 264 | 67 | 1 | 66 |
| overpass.private.coffee | 21 | 21 | 1 | 20 |
| download.geofabrik.de | 132 | 18 | 0 | 18 |
| tnmaccess.nationalmap.gov | 132 | 17 | 7 | 10 |
| lz4.overpass-api.de | 20 | 16 | 2 | 14 |
| planetarycomputer.microsoft.com | 945 | 4 | 4 | 126 |
| web.archive.org | 132 | 4 | 0 | 4 |

**By host**

| host | failures |
|---|---|
| (none) | 112 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 67 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 35 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

