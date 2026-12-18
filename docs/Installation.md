# Installation and reproduction — R66V6 source review candidate

Keep authorized private inputs and generated data outside Git. The code-only repository does not contain all scientific dependencies.

## 1. Historical V5 restoration (superseded; retained for provenance)

Requires Python 3.13 and the authorized private R6.6V.5 ZIP and receipt. The archive is not distributed publicly. Its SHA-256 is `2089f9c51d06ac4787cb45d38ebc688a12183f876afd810073f66cc59f43b8d7`.

```sh
python tools/restore_final.py --archive ~/Downloads/PressLens_R66V5_Final_Private_Release.zip --receipt ~/Downloads/PressLens_R66V5_Final_Private_Release.receipt.json --output ~/Documents/PressLens_R66V5_Restored
cd ~/Documents/PressLens_R66V5_Restored
PRESSLENS_PORT=8775 ./launch_presslens.sh
```

The owner-side receipt verifies 623 archived files, 622 manifest entries and 250 scientific data files. The updated restoration utility passed owner-side isolated extraction, installation and 72 HTTP route checks on the latest complete archive. It reverified 314 runtime files. Its optional legacy browser suite is not a qualification of every new dashboard feature. Earlier release restoration passed; archived replay is not fresh science.

## 2. Fresh historical scientific sample (previously verified with installed dependencies)

Requires Python 3.13, the versions in requirements-science.txt, C++17 compiler, original authenticated private model assets, R19D evaluation source ZIP and provenance JSON. The private assets directory must contain the paths in tools/science_asset_pins.json. Obtain original SkillCorner data through the competition's authorized source; the pinned private evaluation bundle and provenance are also necessary for this runner and are not supplied publicly. A clean macOS installation of the pinned dependencies was subsequently verified; 160 historical observations reproduced across Linux and macOS within 1e-10 PP.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-science.txt
python tools/prepare_science.py /path/to/private/assets
PYTHONPATH=src python -m unittest discover -s tests -v
python tools/run_historical.py /path/to/PressLens_R19D_Evaluation_Sources.zip /path/to/PressLens_R5B_Local_Provenance.json 1996435 --start 0 --count 16 --output runtime/smoke.json
```

Six tests passed again in a fresh source extraction. Four native libraries compiled, and a fresh 32-candidate repeat-holdout run reproduced the prior output SHA-256 exactly (`1c845fa2209d324301fb387ba92bb3aafb6d92f626af6f5d957359811ecccc85`). Private assets were authenticated but are not publicly included. No refit. Missing outputs remain missing. The later macOS test qualifies bounded historical portability, not complete multi-channel regeneration.

## 3. Application regeneration from qualified intermediates (source recovered; full chain not newly executed)

`application/fpedq/reproduce.sh` runs the prior 18-match workflow on macOS using the private 13-match rollback, R17E continuation, R6.2 code archive, provider Git checkout, R19D source ZIP and R5B2 provenance. See application/fpedq/README.md for environment overrides. The 20-match and final experience builders are separate stages. See [build stages](Build_Stages.md). The experience builder enforces its original base manifest pin; a fresh rebuild with differing evidence files may be rejected. Do not bypass this gate. The original reference HTML contains embedded data and is excluded from the candidate.

## Code checks

Run `python tools/verify_manifest.py`, `python tools/check_public_tree.py`, and `python tools/verify_final_sources.py`. A static guard is not a comprehensive data rights, secrets or license review. MIT licensing of original contributions is approved; third-party and disclosure gates remain. See Public_Demo.md for an archive-free example.

## Current R66V6 private restoration (supersedes V5 for the latest product)

The owner-side V6 archive and restoration receipts report 624 files, 623 manifest entries and HTTP-only verification. Use the separately held archive and receipt, not the V5 archive. The V6-specific utility passed owner-side extraction, installation and 72 HTTP checks; the optional original browser suite failed. See Browser_Qualification.md for separately qualified browser scope.

```sh
python tools/restore_r66v6.py --archive /private/PressLens_R66V6_Final_Private_Release.zip --receipt /private/PressLens_R66V6_Final_Private_Release.receipt.json --output /private/new-v6-restore
```

V6 archive SHA-256: `88a09cb010ba1b73733ae75b9f306f23c320cbacbc092787cadd3f15c5322778`. Browser verification is separate; optional legacy suite does not establish all V6 UI behavior. See [D4 reproduction](D4_Reproduction.md) for newly integrated scientific diagnostics.

## Dependency preflight and scoped browser checks

Install Node.js 22, Git, Bash and a C++17 compiler separately. On macOS, a Conda environment with Python 3.13 and Node.js 22 is suitable. Browser package versions are not pinned to the owner environment (not recorded in receipts).

```sh
python -m pip install -r requirements-science.txt -r requirements-browser.txt
python -m playwright install chromium
python tools/preflight.py --browser
python tools/verify_browser_compat.py --release /private/new-v6-restore --output /private/browser-evidence
python tools/verify_native_leaderboard.py --release /private/new-v6-restore --expected /private/PressLens_R69F28E_Expected_Values.json --output /private/numeric.json
```

The compatibility runner retains the historical match assertion, which failed on the owner run; inspect its receipt, not just the process exit status. The numeric runner requires the exact private reference JSON. Neither runner constitutes complete browser or raw-source qualification.
