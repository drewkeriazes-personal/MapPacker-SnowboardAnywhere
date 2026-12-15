# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

294 attempts logged, 167 failed, 21 passed on a last good copy. Recovered inline: 319 calls; job re-runs: 83; real failures: 45. Retried runs: 43, of them passed in the end: 2 (4%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 590 | 274 | 203 | 71 |
| libdrive.ethz.ch | 391 | 167 | 1 | 166 |
| elevation.nationalmap.gov | 2591 | 86 | 86 | 0 |
| overpass.private.coffee | 36 | 36 | 2 | 34 |
| tnmaccess.nationalmap.gov | 223 | 33 | 12 | 21 |
| download.geofabrik.de | 223 | 27 | 0 | 27 |
| lz4.overpass-api.de | 34 | 23 | 7 | 16 |
| planetarycomputer.microsoft.com | 1485 | 6 | 6 | 126 |
| web.archive.org | 223 | 4 | 0 | 4 |
| maps.vk.com | 5 | 2 | 2 | 0 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 129 |

**By host**

| host | failures |
|---|---|
| (none) | 167 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 122 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 47 |
| build / fetch | 38 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

**Mirrors tried last** (`host-tuning.json`: every try failed in their last 3 runs among the last 10): overpass-api.de, overpass.private.coffee

