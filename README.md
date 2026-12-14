# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

245 attempts logged, 153 failed, 9 passed on a last good copy. Recovered inline: 272 calls; job re-runs: 74; real failures: 45. Retried runs: 39, of them passed in the end: 2 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 509 | 224 | 165 | 59 |
| libdrive.ethz.ch | 334 | 137 | 1 | 136 |
| elevation.nationalmap.gov | 2204 | 84 | 84 | 0 |
| overpass.private.coffee | 32 | 32 | 2 | 30 |
| tnmaccess.nationalmap.gov | 184 | 26 | 11 | 15 |
| download.geofabrik.de | 184 | 24 | 0 | 24 |
| lz4.overpass-api.de | 30 | 21 | 5 | 16 |
| planetarycomputer.microsoft.com | 1234 | 4 | 4 | 126 |
| web.archive.org | 184 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 61 |

**By host**

| host | failures |
|---|---|
| (none) | 153 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 108 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 39 |
| build / fetch | 32 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

