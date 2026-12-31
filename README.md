# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

449 attempts logged, 189 failed, 55 passed on a last good copy. Recovered inline: 404 calls; job re-runs: 93 (the PC's free retry: 1); real failures: 58. Retried runs: 53, of them passed in the end: 5 (9%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 911 | 369 | 265 | 104 |
| libdrive.ethz.ch | 534 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2842 | 87 | 87 | 0 |
| download.geofabrik.de | 366 | 48 | 0 | 48 |
| tnmaccess.nationalmap.gov | 366 | 41 | 18 | 23 |
| overpass.private.coffee | 38 | 38 | 2 | 36 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| maps.vk.com | 35 | 12 | 11 | 1 |
| web.archive.org | 366 | 10 | 4 | 6 |
| planetarycomputer.microsoft.com | 2005 | 8 | 8 | 126 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 274 |

**By host**

| host | failures |
|---|---|
| (none) | 188 |
| download.geofabrik.de | 1 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 129 |
| unknown (real) | 29 |
| cancelled (real) | 28 |
| connect (transient) | 1 |
| fetch-incomplete (transient) | 1 |
| build-error (real) | 1 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 61 |
| build / build | 52 |
| build / fetch | 40 |
| queue / wait for the builds started before this one | 25 |
| build /  | 3 |
| build / pc setup | 2 |
| probe / wait for my data-host lane | 2 |
| build / paths | 1 |
| build / publish | 1 |
| build / restore | 1 |

