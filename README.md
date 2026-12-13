# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

167 attempts logged, 98 failed. Recovered inline: 223 calls; job re-runs: 40; real failures: 45. Retried runs: 27, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 393 | 163 | 127 | 36 |
| elevation.nationalmap.gov | 1788 | 81 | 81 | 0 |
| libdrive.ethz.ch | 248 | 51 | 1 | 50 |
| tnmaccess.nationalmap.gov | 116 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 116 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 899 | 4 | 4 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 98 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 53 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 29 |
| build / fetch | 26 |
| probe / data hosts | 21 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

