# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

147 attempts logged, 78 failed. Recovered inline: 179 calls; job re-runs: 26; real failures: 45. Retried runs: 16, of them passed in the end: 1 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 363 | 151 | 115 | 36 |
| elevation.nationalmap.gov | 1584 | 50 | 50 | 0 |
| libdrive.ethz.ch | 228 | 31 | 1 | 30 |
| tnmaccess.nationalmap.gov | 104 | 17 | 7 | 10 |
| overpass.private.coffee | 16 | 16 | 1 | 15 |
| download.geofabrik.de | 104 | 13 | 0 | 13 |
| lz4.overpass-api.de | 15 | 12 | 2 | 10 |
| planetarycomputer.microsoft.com | 798 | 3 | 3 | 126 |

**By host**

| host | failures |
|---|---|
| (none) | 78 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 33 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| build / build | 24 |
| build / fetch | 23 |
| queue / wait for the builds started before this one | 17 |
| probe / data hosts | 9 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

