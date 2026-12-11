#!/usr/bin/env bash
set -euo pipefail

root=$(cd "$(dirname "$0")/.." && pwd -P)
inputs=$(realpath "${1:?usage: build-migration.sh INPUTS ACDEV_CES11_ROOT NEW_WORK}")
sdk=$(realpath "${2:?provide the verified official acdev 1.2.3-ces.11 directory}")
work=$(realpath -m "${3:?provide a new build directory}")
lock="$root/distribution/rebuild/semantic-files.lock.json"
if [[ ! -f $lock ]]; then
  printf '%s\n' 'The exact candidate build profile has not been sealed yet.' >&2
  exit 2
fi

space_options=()
if [[ ${BIGCAPITAL_COMPACT_BUILD_WORK:-0} == 1 ]]; then
  space_options=(--compact-work)
fi
exec python3 -B "$root/distribution/rebuild/rebuild.py" build --offline \
  --inputs "$inputs" --lock "$lock" --acdev-root "$sdk" --work "$work" "${space_options[@]}"
