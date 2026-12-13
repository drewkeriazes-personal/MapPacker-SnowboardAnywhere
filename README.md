# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

231 attempts logged, 145 failed, 6 passed on a last good copy. Recovered inline: 260 calls; job re-runs: 71; real failures: 45. Retried runs: 38, of them passed in the end: 2 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 487 | 212 | 160 | 52 |
| libdrive.ethz.ch | 319 | 122 | 1 | 121 |
| elevation.nationalmap.gov | 2005 | 81 | 81 | 0 |
| overpass.private.coffee | 30 | 30 | 1 | 29 |
| download.geofabrik.de | 177 | 23 | 0 | 23 |
| lz4.overpass-api.de | 29 | 20 | 4 | 16 |
| tnmaccess.nationalmap.gov | 177 | 19 | 9 | 10 |
| planetarycomputer.microsoft.com | 1147 | 4 | 4 | 126 |
| web.archive.org | 177 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 36 |

**By host**

| host | failures |
|---|---|
| (none) | 145 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 100 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 34 |
| build / fetch | 29 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

