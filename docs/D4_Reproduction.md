# D4 reproducibility — R69F25 owner-approved scope

The original D4 frozen models and all finalized application code remain unchanged. The utilities in `tools/d4/` are the exact executed R69F21–25 source files. They require separately obtained, authenticated private research inputs; they do not reconstruct those inputs from raw SkillCorner data. Do not commit those inputs or their output receipts. Historical target byte identity is not established: the candidate target is numerically qualified for actual suppression and keys, not every contextual field.

## Inputs and command

Use Python 3.13.5, the pinned scientific dependencies, and a C++17 compiler. Provide the four explicit paths, outside the source tree. The private D4 archive contains the authenticated historical implementation and frozen models. Its contents are executed only after archive/member authentication. No data or models are supplied here.

```sh
python tools/reproduce_d4.py --archive /private/PressLens_D4_Frozen_SAE_Development_Models.zip \
  --target /private/player_frame_target.csv.gz \
  --routes /private/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip \
  --identity /private/jf8dg109df3db12r2a_upload_packet.zip \
  --output /private/new-d4-run
```

Default executes frozen deployment only. Add `--historical` for exposure, historical refitting and optimizer attribution diagnostics. The wrapper verifies input hashes, runs the existing utilities, checks receipts, and writes a separate run summary. The full wrapper has not been run with the private inputs in the assembly environment; the component utilities were previously executed on the owner's MacBook. R69F20 target parity was verified separately. The R69F25 closure script can audit the five original receipts using `--evidence /private/receipts --output /private/closure.json`.

## Evidence and limits

13 development matches, 81,348 frames, 894,828 player-frame observations per branch; 26 match-excluded exposure folds and 76 role-specific logistic fits. Frozen deployment maximum SAE discrepancy 3.553e-14 PP. Historical fitting maximum prediction difference 9.236e-8 PP, coefficient difference 2.833e-9, prediction RMSE 4.465e-10 PP. The stricter 1e-10 PP historical prediction diagnostic had 52,227 exceptions (51,624 LB, 603 GK, phase-aware NF-5). They remain adverse results at that threshold. Archived-exposure refits reproduced the discrepancy, supporting numerical fitting sensitivity, without identifying a specific optimizer operation.

Owner-approved December 17, 2026: historical maximum prediction error 1e-6 PP, coefficient error 1e-8, RMSE 1e-8 PP; population and exclusion integrity and original methodology retained. Frozen deployment stays at 1e-10 PP. No production model replacement. Original hashes and strict exceptions remain distinct. R69F25 receipt closure passed 56 checks. These results do not establish independent reconstruction of all raw contextual fields, all nested research folds, or the complete multi-channel application.

The eight original fitting, inference and branch-specific research source files are included under `science/d4_reference/` for inspection, unchanged and authenticated against the recovered original manifest. They are archival reference implementations, not independent public raw-data entry points.
