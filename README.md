# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

157 attempts logged, 88 failed. Recovered inline: 219 calls; job re-runs: 30; real failures: 45. Retried runs: 17, of them passed in the end: 1 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 383 | 159 | 123 | 36 |
| elevation.nationalmap.gov | 1778 | 81 | 81 | 0 |
| libdrive.ethz.ch | 238 | 41 | 1 | 40 |
| tnmaccess.nationalmap.gov | 106 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 106 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 870 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 88 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 43 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 11 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

