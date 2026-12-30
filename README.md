# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

395 attempts logged, 186 failed, 52 passed on a last good copy. Recovered inline: 400 calls; job re-runs: 90 (the PC's free retry: 1); real failures: 58. Retried runs: 50, of them passed in the end: 4 (8%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 812 | 358 | 264 | 94 |
| libdrive.ethz.ch | 483 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2791 | 87 | 87 | 0 |
| tnmaccess.nationalmap.gov | 315 | 40 | 17 | 23 |
| download.geofabrik.de | 315 | 38 | 0 | 38 |
| overpass.private.coffee | 38 | 38 | 2 | 36 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| maps.vk.com | 26 | 10 | 9 | 1 |
| planetarycomputer.microsoft.com | 1859 | 8 | 8 | 126 |
| web.archive.org | 315 | 8 | 4 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 263 |

**By host**

| host | failures |
|---|---|
| (none) | 185 |
| download.geofabrik.de | 1 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 126 |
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
| queue / wait for the builds started before this one | 22 |
| build /  | 3 |
| build / pc setup | 2 |
| probe / wait for my data-host lane | 2 |
| build / paths | 1 |
| build / publish | 1 |
| build / restore | 1 |

