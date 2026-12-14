# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

242 attempts logged, 152 failed, 8 passed on a last good copy. Recovered inline: 271 calls; job re-runs: 73; real failures: 45. Retried runs: 38, of them passed in the end: 2 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 506 | 224 | 165 | 59 |
| libdrive.ethz.ch | 331 | 134 | 1 | 133 |
| elevation.nationalmap.gov | 2201 | 84 | 84 | 0 |
| overpass.private.coffee | 32 | 32 | 2 | 30 |
| download.geofabrik.de | 181 | 23 | 0 | 23 |
| tnmaccess.nationalmap.gov | 181 | 23 | 10 | 13 |
| lz4.overpass-api.de | 30 | 21 | 5 | 16 |
| planetarycomputer.microsoft.com | 1225 | 4 | 4 | 126 |
| web.archive.org | 181 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 56 |

**By host**

| host | failures |
|---|---|
| (none) | 152 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 107 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 38 |
| build / fetch | 32 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

