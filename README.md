# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

263 attempts logged, 163 failed, 13 passed on a last good copy. Recovered inline: 295 calls; job re-runs: 83; real failures: 45. Retried runs: 43, of them passed in the end: 2 (4%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 545 | 248 | 182 | 66 |
| libdrive.ethz.ch | 358 | 161 | 1 | 160 |
| elevation.nationalmap.gov | 2448 | 86 | 86 | 0 |
| overpass.private.coffee | 36 | 36 | 2 | 34 |
| tnmaccess.nationalmap.gov | 196 | 33 | 12 | 21 |
| download.geofabrik.de | 196 | 25 | 0 | 25 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| planetarycomputer.microsoft.com | 1360 | 5 | 5 | 126 |
| web.archive.org | 196 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 86 |

**By host**

| host | failures |
|---|---|
| (none) | 163 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 118 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 45 |
| build / fetch | 36 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

