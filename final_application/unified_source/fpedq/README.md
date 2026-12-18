# PressLens FPEDQ historical release

The private release has the 13 finalized development matches and five historical-only matches. Four appear under **Frozen-model evaluation matches** and one under **Repeat holdout**. The standard Player Analytics link opens the development population. The historical links open separate populations. Pooled historical rankings use only edges common to the mechanical and danger-weighted frameworks. Single-match analysis also offers native historical support.

## Open the private application

```sh
cd ~/Documents/PressLens_FPEDQ_Private/release
./install_presslens.sh
PRESSLENS_PORT=8767 ./launch_presslens.sh
```

The immutable reference is `~/Documents/PressLens_R21B_FPEDQ_Rollback`. Run its `install_presslens.sh` and `launch_presslens.sh` to open the 13-match reference independently.

## Reproduce the release

The tested local environment used macOS, the bundled Clang toolchain, Python 3.9, NumPy 2.0.2, pandas 2.3.3, SciPy 1.13.1, and Chromium through Playwright with Pillow for screenshot comparisons. The research sources and original pinned model and calibration files are in private archives. Package installation from a clean environment was outside the tested scope.

```sh
bash ~/Documents/PressLens_FPEDQ_Private/source/reproduce.sh ~/Documents/PressLens_FPEDQ_Reproduction
```

The command expects the same local R17E continuation, R6.2 collection, R19D source ZIP, R5B2 provenance and nested SkillCorner checkout used for this run. Set `PRESSLENS_R17E`, `PRESSLENS_R62`, `PRESSLENS_EVAL_SOURCE`, `PRESSLENS_EVAL_PROVENANCE`, `PRESSLENS_PROVIDER`, and `PRESSLENS_ROLLBACK` to override their locations. Every input is authenticated before its use. The original freeze is decoded byte-for-byte from R17E. The native kernels rebuild from the R6.2 sources. Models are loaded for inference only.

To reproduce or resume a single authorized match after building the runtime, run:

```sh
private="$HOME/Documents/PressLens_FPEDQ_Private"
repo="$HOME/Documents/GitHub/PressLens-Cup-2026"
python3 "$private/source/run_historical.py" 1996435 \
  --runtime "$private/historical_runtime" \
  --source "$repo/PressLens_R19D_Evaluation_Sources.zip" \
  --provenance "$HOME/Downloads/PressLens_R5B2_Source_Authentication/PressLens_R5B_Local_Provenance.json" \
  --output "$private/matches"
```

The runner checks identities and source hashes, loads one match at a time and commits 256-candidate batches with digests. It integrates valid same-period, same-roster, same-team, context-consistent edges with the original 0.1 s trapezoidal rule. Portfolio totals pool integrated values and exposure by stable player ID. Context-inconsistent historical predictions stay in the checkpoint research record and are excluded from the application registries.

## Research scope

Historical-only coverage does not establish full multi-channel reproducibility. The approved anticipatory confidence model remains missing. Fresh spatial assignment depends on the unresolved anticipatory decision. Moving-ball comparator eligibility and provenance were not qualified for the new population. Comparative Defensive Profile shows historical PP and expected allocations. Actual diagnostic categories requiring the original frame-specific archive show unavailable states. Refitting, substituting output-derived coefficients, and changing primary channel priority were outside scope.

All new results stay in the private package. The original research ledger and source archives remain necessary for the broader scientific continuation.
