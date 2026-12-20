# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

315 attempts logged, 168 failed, 34 passed on a last good copy. Recovered inline: 344 calls; job re-runs: 84; real failures: 45. Retried runs: 44, of them passed in the end: 3 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 626 | 299 | 222 | 77 |
| libdrive.ethz.ch | 412 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2652 | 87 | 87 | 0 |
| overpass.private.coffee | 36 | 36 | 2 | 34 |
| tnmaccess.nationalmap.gov | 244 | 34 | 13 | 21 |
| download.geofabrik.de | 244 | 28 | 0 | 28 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| web.archive.org | 244 | 7 | 3 | 4 |
| planetarycomputer.microsoft.com | 1556 | 6 | 6 | 126 |
| maps.vk.com | 11 | 3 | 3 | 0 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 185 |

**By host**

| host | failures |
|---|---|
| (none) | 167 |
| download.geofabrik.de | 1 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 122 |
| unknown (real) | 28 |
| cancelled (real) | 17 |
| connect (transient) | 1 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 61 |
| build / build | 47 |
| build / fetch | 38 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

**Mirrors tried last** (`host-tuning.json`: every try failed in their last 3 runs among the last 10): overpass-api.de, overpass.private.coffee

