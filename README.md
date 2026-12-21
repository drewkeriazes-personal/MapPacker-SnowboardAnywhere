# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

345 attempts logged, 177 failed, 49 passed on a last good copy. Recovered inline: 362 calls; job re-runs: 84; real failures: 54. Retried runs: 44, of them passed in the end: 3 (6%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 660 | 319 | 233 | 86 |
| libdrive.ethz.ch | 438 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2678 | 87 | 87 | 0 |
| overpass.private.coffee | 38 | 38 | 2 | 36 |
| tnmaccess.nationalmap.gov | 270 | 36 | 15 | 21 |
| download.geofabrik.de | 270 | 32 | 0 | 32 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| web.archive.org | 270 | 8 | 4 | 4 |
| maps.vk.com | 21 | 7 | 6 | 1 |
| planetarycomputer.microsoft.com | 1632 | 6 | 6 | 126 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 257 |

**By host**

| host | failures |
|---|---|
| (none) | 176 |
| download.geofabrik.de | 1 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 122 |
| unknown (real) | 28 |
| cancelled (real) | 26 |
| connect (transient) | 1 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 61 |
| build / build | 49 |
| build / fetch | 38 |
| queue / wait for the builds started before this one | 18 |
| build /  | 3 |
| build / pc setup | 2 |
| probe / wait for my data-host lane | 2 |
| build / paths | 1 |
| build / publish | 1 |
| build / restore | 1 |

**Mirrors tried last** (`host-tuning.json`: every try failed in their last 3 runs among the last 10): overpass.private.coffee

