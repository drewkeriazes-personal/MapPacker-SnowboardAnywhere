# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

160 attempts logged, 91 failed. Recovered inline: 220 calls; job re-runs: 33; real failures: 45. Retried runs: 20, of them passed in the end: 1 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 386 | 160 | 124 | 36 |
| elevation.nationalmap.gov | 1781 | 81 | 81 | 0 |
| libdrive.ethz.ch | 241 | 44 | 1 | 43 |
| tnmaccess.nationalmap.gov | 109 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 109 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 879 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 91 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 46 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 14 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

