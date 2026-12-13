# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

179 attempts logged, 109 failed. Recovered inline: 228 calls; job re-runs: 51; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 405 | 171 | 132 | 39 |
| elevation.nationalmap.gov | 1800 | 81 | 81 | 0 |
| libdrive.ethz.ch | 260 | 63 | 1 | 62 |
| overpass.private.coffee | 19 | 19 | 1 | 18 |
| tnmaccess.nationalmap.gov | 128 | 17 | 7 | 10 |
| download.geofabrik.de | 128 | 16 | 0 | 16 |
| lz4.overpass-api.de | 18 | 14 | 2 | 12 |
| planetarycomputer.microsoft.com | 933 | 4 | 4 | 126 |
| web.archive.org | 128 | 3 | 0 | 3 |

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

