#!/usr/bin/env bash
# FEAT-240 (from SnowboardAnywhere's FEAT-172): cache key for the synthetic pack built from a pipeline folder: a
# hash of its Python sources (tests excluded), requirements and the shared contract next to it (FEAT-420; none on a
# commit before it; not FEAT-422's consumers.json), so the same pipeline gives the same key wherever it is checked out.
# bash tools/ci/synth_key.sh <pipeline_dir>
set -euo pipefail
cd "$1"
h=$( { find . -name '*.py' -not -path './tests/*' | LC_ALL=C sort | xargs cat; cat requirements.txt; cat ../contract/pack-contract*.json 2>/dev/null || true; } | sha256sum | cut -c1-16)
echo "synth-$h"
