# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

209 attempts logged, 137 failed, 1 passed on a last good copy. Recovered inline: 237 calls; job re-runs: 63; real failures: 45. Retried runs: 33, of them passed in the end: 1 (3%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 435 | 187 | 139 | 48 |
| libdrive.ethz.ch | 290 | 93 | 1 | 92 |
| elevation.nationalmap.gov | 1830 | 81 | 81 | 0 |
| overpass.private.coffee | 28 | 28 | 1 | 27 |
| download.geofabrik.de | 158 | 23 | 0 | 23 |
| lz4.overpass-api.de | 27 | 19 | 3 | 16 |
| tnmaccess.nationalmap.gov | 158 | 18 | 8 | 10 |
| planetarycomputer.microsoft.com | 1020 | 4 | 4 | 126 |
| web.archive.org | 158 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 5 |

**By host**

| host | failures |
|---|---|
| (none) | 137 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 92 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 29 |
| build / fetch | 26 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

