# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

252 attempts logged, 154 failed, 12 passed on a last good copy. Recovered inline: 280 calls; job re-runs: 75; real failures: 45. Retried runs: 40, of them passed in the end: 2 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 525 | 233 | 170 | 63 |
| libdrive.ethz.ch | 345 | 148 | 1 | 147 |
| elevation.nationalmap.gov | 2251 | 84 | 84 | 0 |
| overpass.private.coffee | 35 | 35 | 2 | 33 |
| tnmaccess.nationalmap.gov | 191 | 32 | 12 | 20 |
| download.geofabrik.de | 191 | 25 | 0 | 25 |
| lz4.overpass-api.de | 33 | 23 | 7 | 16 |
| planetarycomputer.microsoft.com | 1281 | 4 | 4 | 126 |
| web.archive.org | 191 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 76 |

**By host**

| host | failures |
|---|---|
| (none) | 154 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 109 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 39 |
| build / fetch | 33 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

