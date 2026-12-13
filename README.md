# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

177 attempts logged, 107 failed. Recovered inline: 226 calls; job re-runs: 49; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 403 | 169 | 130 | 39 |
| elevation.nationalmap.gov | 1798 | 81 | 81 | 0 |
| libdrive.ethz.ch | 258 | 61 | 1 | 60 |
| overpass.private.coffee | 19 | 19 | 1 | 18 |
| tnmaccess.nationalmap.gov | 126 | 17 | 7 | 10 |
| download.geofabrik.de | 126 | 16 | 0 | 16 |
| lz4.overpass-api.de | 18 | 14 | 2 | 12 |
| planetarycomputer.microsoft.com | 928 | 4 | 4 | 126 |
| web.archive.org | 126 | 3 | 0 | 3 |

**By host**

| host | failures |
|---|---|
| (none) | 107 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 62 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 30 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

