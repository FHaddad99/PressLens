#!/bin/bash
set -euo pipefail

if [[ $# != 1 || -e "$1" ]]; then
  printf 'Usage: %s NEW_PRIVATE_RUN_DIRECTORY\n' "$0" >&2
  exit 2
fi
code="$(cd -- "$(dirname -- "$0")" && pwd)"
repo="${PRESSLENS_REPO:-$HOME/Documents/GitHub/PressLens-Cup-2026}"
downloads="${PRESSLENS_DOWNLOADS:-$HOME/Downloads}"
baseline="${PRESSLENS_ROLLBACK:-$HOME/Documents/PressLens_R21B_FPEDQ_Rollback}"
provider="${PRESSLENS_PROVIDER:-$repo/SkillCorner_opendata_soccer}"
source="${PRESSLENS_EVAL_SOURCE:-$repo/PressLens_R19D_Evaluation_Sources.zip}"
provenance="${PRESSLENS_EVAL_PROVENANCE:-$downloads/PressLens_R5B2_Source_Authentication/PressLens_R5B_Local_Provenance.json}"
continuation="${PRESSLENS_R17E:-$repo/PressLens_R17E_Executable_Continuation.zip}"
historical_code="${PRESSLENS_R62:-$downloads/PressLens_R6_2_Competition_README.zip}"
if git -C "$(dirname -- "$1")" rev-parse --show-toplevel >/dev/null 2>&1; then
  printf 'Choose a private directory outside Git.\n' >&2
  exit 2
fi
mkdir -- "$1"
work="$(cd -- "$1" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
python3 "$code/prepare.py" "$continuation" "$historical_code" "$work/historical_runtime"
python3 "$code/inventory.py" --app "$baseline" --provider "$provider" --runtime "$work/historical_runtime" \
  --provenance "$provenance" --output "$work/source_inventory.json"
for match in 1996435 1874553 1886347 2007721 2010085; do
  python3 "$code/run_historical.py" "$match" --runtime "$work/historical_runtime" --source "$source" \
    --provenance "$provenance" --output "$work/matches"
done
python3 "$code/science_audit.py" --runtime "$work/historical_runtime" --source "$source" \
  --provenance "$provenance" --matches "$work/matches" --output "$work/science_audit.json"
PYTHONPATH="$work/historical_runtime/src" python3 -m unittest discover -s "$work/historical_runtime/tests" -v
python3 "$code/integrate.py" --base "$baseline" --source "$source" --matches "$work/matches" --output "$work/release"
python3 "$code/verify_app.py" "$work/release"
python3 "$code/seal.py" --base "$baseline" --run "$work"
"$work/release/install_presslens.sh"
