# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

220 attempts logged, 139 failed, 6 passed on a last good copy. Recovered inline: 244 calls; job re-runs: 65; real failures: 45. Retried runs: 35, of them passed in the end: 2 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 459 | 196 | 146 | 50 |
| libdrive.ethz.ch | 305 | 108 | 1 | 107 |
| elevation.nationalmap.gov | 1881 | 81 | 81 | 0 |
| overpass.private.coffee | 28 | 28 | 1 | 27 |
| download.geofabrik.de | 169 | 23 | 0 | 23 |
| lz4.overpass-api.de | 27 | 19 | 3 | 16 |
| tnmaccess.nationalmap.gov | 169 | 18 | 8 | 10 |
| planetarycomputer.microsoft.com | 1079 | 4 | 4 | 126 |
| web.archive.org | 169 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 26 |

**By host**

| host | failures |
|---|---|
| (none) | 139 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 94 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 30 |
| build / fetch | 27 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

