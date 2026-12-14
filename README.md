# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

255 attempts logged, 155 failed, 13 passed on a last good copy. Recovered inline: 282 calls; job re-runs: 76; real failures: 45. Retried runs: 41, of them passed in the end: 2 (4%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 528 | 235 | 172 | 63 |
| libdrive.ethz.ch | 348 | 151 | 1 | 150 |
| elevation.nationalmap.gov | 2254 | 84 | 84 | 0 |
| overpass.private.coffee | 35 | 35 | 2 | 33 |
| tnmaccess.nationalmap.gov | 194 | 33 | 12 | 21 |
| download.geofabrik.de | 194 | 25 | 0 | 25 |
| lz4.overpass-api.de | 33 | 23 | 7 | 16 |
| planetarycomputer.microsoft.com | 1289 | 4 | 4 | 126 |
| web.archive.org | 194 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 81 |

**By host**

| host | failures |
|---|---|
| (none) | 155 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 110 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 40 |
| build / fetch | 33 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

