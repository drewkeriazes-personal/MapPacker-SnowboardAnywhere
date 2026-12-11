#!/usr/bin/env bash
# FEAT-424 (Unity port M-4): the C# PackReader conformance check, the same commands in CI (checks.yml
# pack-conformance) and on a PC. Fetches the Unity repo's pack reader at UNITY_REF, writes the golden samples from the
# pack with the pipeline's readers (conformance/golden.py) and compares the C# reads with them (conformance/csharp/).
# Needs Python with pipeline/requirements.txt and the .NET 8 SDK; no Unity.
#   bash conformance/run.sh <pack_dir> <work_dir>
set -euo pipefail
UNITY_REF=6d6ed088ac21ecbb8fa87394abae89095d91a05e  # SnowboardAnywhere_Unity main, Nov 30 2026; move it on purpose
UNITY_URL=${UNITY_URL:-https://github.com/drewkeriazes-personal/SnowboardAnywhere_Unity.git}
here=$(cd "$(dirname "$0")" && pwd)
pack=$1 work=$2
mkdir -p "$work"
unity="$work/unity"
if [ "$(git -C "$unity" rev-parse HEAD 2>/dev/null)" != "$UNITY_REF" ]; then
  rm -rf "$unity"
  git init -q "$unity"
  git -C "$unity" sparse-checkout set unity/Packages/com.snowboardanywhere.pack/Runtime dotnet/SnowboardAnywhere.Pack \
    unity/Assets/StreamingAssets/pack
  git -C "$unity" fetch -q --depth 1 "$UNITY_URL" "$UNITY_REF"
  git -C "$unity" checkout -q FETCH_HEAD
fi
echo "C# PackReader: $UNITY_URL at $UNITY_REF"
python "$here/golden.py" "$pack" "$work/golden.json"
(cd "$here/csharp" && echo ".NET SDK $(dotnet --version)" && dotnet build -c Release --nologo -v q -p:UnityRepo="$unity" --artifacts-path "$work/artifacts")
dotnet "$work/artifacts/bin/PackConformance/release/PackConformance.dll" "$pack" "$work/golden.json"
