# Build pack failures

Written by `tools/ci/build_failures.py record` on every Build pack attempt; the rows are in `build-failures.jsonl`.

225 attempts logged, 141 failed, 6 passed on a last good copy. Recovered inline: 254 calls; job re-runs: 67; real failures: 45. Retried runs: 36, of them passed in the end: 2 (5%).

**Inline retries by host** (a host that needs more and more of them is getting worse)

| host | calls | retried | recovered | failed |
|---|---|---|---|---|
| overpass-api.de | 474 | 205 | 155 | 50 |
| libdrive.ethz.ch | 313 | 116 | 1 | 115 |
| elevation.nationalmap.gov | 1925 | 81 | 81 | 0 |
| overpass.private.coffee | 28 | 28 | 1 | 27 |
| download.geofabrik.de | 173 | 23 | 0 | 23 |
| tnmaccess.nationalmap.gov | 173 | 19 | 9 | 10 |
| lz4.overpass-api.de | 27 | 19 | 3 | 16 |
| planetarycomputer.microsoft.com | 1116 | 4 | 4 | 126 |
| web.archive.org | 173 | 4 | 0 | 4 |

**Fallbacks by host** (items built on their last good copy: a host here keeps failing its fetches)

| host | items |
|---|---|
| overpass-api.de | 31 |

**By host**

| host | failures |
|---|---|
| (none) | 141 |

**By reason**

| reason | failures |
|---|---|
| log-unreadable (transient) | 96 |
| unknown (real) | 28 |
| cancelled (real) | 17 |

**By step**

| job / step | failures |
|---|---|
| probe / data hosts | 60 |
| build / build | 31 |
| build / fetch | 28 |
| queue / wait for the builds started before this one | 17 |
| build / pc setup | 2 |
| build / paths | 1 |
| build /  | 1 |
| build / publish | 1 |

