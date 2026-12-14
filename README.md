# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

257 attempts logged, 157 failed, 13 passed on a last good copy. Recovered inline: 287 calls; job re-runs: 78; real failures: 45. Retried runs: 42, of them passed in the end: 2 (4%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 534 | 239 | 176 | 63 |
| libdrive.ethz.ch | 351 | 154 | 1 | 153 |
| elevation.nationalmap.gov | 2331 | 84 | 84 | 0 |
| overpass.private.coffee | 35 | 35 | 2 | 33 |
| tnmaccess.nationalmap.gov | 195 | 33 | 12 | 21 |
| download.geofabrik.de | 195 | 25 | 0 | 25 |
| lz4.overpass-api.de | 33 | 23 | 7 | 16 |
| planetarycomputer.microsoft.com | 1312 | 5 | 5 | 126 |
| web.archive.org | 195 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 86 |

**By host**

| host | failures |
|---|---|
| (none) | 157 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 112 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 41 |
| build / fetch | 34 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

