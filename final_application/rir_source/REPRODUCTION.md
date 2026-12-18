# PressLens R6.5C private reproduction

The release adds Robust Interception Reachability to the current-frame Comparative Defensive Profile, the time-weighted Player Analytics profile and the Quick Start Guide. The approved private release remains the rollback checkpoint. Keep the application, measurements and dependencies on the local machine.

## Open the candidate

```sh
PRESSLENS_PORT=8771 PRESSLENS_NO_OPEN=1 "$HOME/Documents/PressLens_RIR_Final_Release_Candidate/launch_presslens.sh"
```

Open http://127.0.0.1:8771/. The launcher serves the app over loopback. Omitting `PRESSLENS_NO_OPEN=1` also opens the browser.

## Restore the private application

The additive R6.5C ZIP requires the approved release directory and the original private release ZIP. The restoration script checks the immutable ZIP’s SHA-256, authenticates every installed base file and verifies every reconstructed file against the candidate manifest. The Mac restoration uses APFS cloning to limit disk use.

```sh
scientific_python="$HOME/anaconda3/envs/presslens-reproduction/bin/python"
candidate="$HOME/Documents/PressLens_RIR_Final_Release_Candidate"
"$scientific_python" "$candidate/rir_source/release_package.py" restore \
  --approved "$HOME/Documents/PressLens_Final_Release_Candidate" \
  --approved-zip "$HOME/Downloads/PressLens_Final_Private_Release.zip" \
  --archive "$HOME/Downloads/PressLens_R65C_Private_Additive_Release.zip" \
  --restored "$HOME/Documents/PressLens_RIR_Restored"
(cd "$HOME/Documents/PressLens_RIR_Restored" && shasum -a 256 -c --quiet MANIFEST.sha256)
```

If the installed approved directory is absent, extract the immutable base ZIP into a separate approved directory first. The original base archive is approximately 854 MiB when extracted. The additive archive contains the candidate changes and evidence. Its scientific computation depends on the authenticated inputs recorded in `evidence/r65c/dependencies.json`.

## Reproduce the diagnostic and application

Use the `presslens-reproduction` environment with Python 3.13.5, NumPy 2.3.5, pandas 2.2.3 and SciPy 1.17.0. The Mac reproduction uses the Xcode command line tools. The browser regression uses the existing local Python 3 installation with Playwright and Pillow, plus Google Chrome.

```sh
repo="$HOME/Documents/GitHub/PressLens-Cup-2026"
src="$repo/tools/r65c"
work="$HOME/Documents/PressLens_R65C_Reproduction_Work"
approved="$HOME/Documents/PressLens_Final_Release_Candidate"
candidate="$HOME/Documents/PressLens_RIR_Rebuilt"
out="$work/output"
scientific_python="$HOME/anaconda3/envs/presslens-reproduction/bin/python"

"$scientific_python" "$src/restore.py" \
  --approved "$HOME/Downloads/PressLens_Final_Private_Release.zip" \
  --continuation "$repo/PressLens_R17E_Executable_Continuation.zip" \
  --evidence "$repo/notebooks/PressLens_R65B_Reachability_Qualification_Evidence.zip" \
  --runtime "$HOME/Downloads/PressLens_R6_1B2_Private_Historical_Reproduction.zip" \
  --context "$repo/notebooks/PressLens_R14S2_Authenticated_Supplement.zip" \
  --anchor "$repo/continuity/legacy_root/PressLens_R14L1_prototype_dependencies.zip" \
  --release "$approved" --work "$work"
"$scientific_python" "$src/compute.py" --work "$work" --workers 4 \
  --channels historical anticipatory spatial moving_ball
"$scientific_python" "$src/portable.py" --work "$work" --workers 4
"$scientific_python" "$src/diagnose.py" --work "$work" --out "$work/precision_audit.json"
"$scientific_python" "$src/recover_x86.py" --work "$work" --out "$work/architecture_audit.json"
"$scientific_python" "$src/aggregate.py" --work "$work/portable" --out "$out" \
  --precision-audit "$work/precision_audit.json" --architecture-audit "$work/architecture_audit.json"
"$scientific_python" "$src/report.py" --work "$work/portable" --out "$out" \
  --precision-audit "$work/precision_audit.json"
"$scientific_python" "$src/build.py" --approved "$approved" --science "$out" --candidate "$candidate"
PYTHONDONTWRITEBYTECODE=1 python3 "$src/verify_browser.py" "$candidate" --approved "$approved"
"$scientific_python" "$src/release_package.py" accept --approved "$approved" --candidate "$candidate"
```

The replay resumes from authenticated 512-frame checkpoints. Keep the work directory. The portable build recompiles the same frozen source with floating-point contraction disabled and verifies archived route counts and APP. The targeted comparison preserves initial adverse results and withholds any frame that fails an independent audit. Run metadata, file paths and browser captures can differ across machines. Compare scientific output payloads and acceptance values after verifying the local manifest.

## Research ledger extension

The R6.5B historical observations and qualified exposure were authenticated and linked to the same source frames and players in the approved release. The R6.5C census uses the exact same-defender intersection across four frozen physical assumptions, with the original per-origin normalization. Danger-weighted presentation scopes the physical diagnostic to the approved danger registry. Player Analytics uses trapezoids on certified consecutive edges and records its own exposure. The separate moving-ball diagnostic conditions on a tracked ball position and constructed delivery timing. The archive includes the default-build differences, the targeted audit and the remaining unqualified observations.

The scientific interpretation is descriptive. Individual RIR, team restriction, APP, EPP and SAE retain distinct meanings. The 20 matches use the existing canonical viewer and dashboard. The protected playback-only matches and the missing model for fresh anticipatory inference remain recorded in the scientific provenance.
