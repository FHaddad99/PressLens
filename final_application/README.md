# PressLens · 20-match private release

All 20 matches use one canonical Match Viewer and one Player Analytics Dashboard. Use Matches on Home or the match selector in Player Analytics to navigate. Development remains the default pooled population. The evaluation and repeat-holdout filters use matched historical support for pooled rankings.

The 13 development matches retain their qualified measurements. Four frozen-model evaluation matches and repeat holdout 1996435 have historical mechanical and danger-weighted suppression. Match 1925299 and match 1927964 have authenticated playback, provider events, lineups, and scoreboards. Their suppression measurements and scientific explanations display the unavailable state. Fresh anticipatory, spatial, and moving-ball coverage remains unqualified on the additional matches.

## Verify and launch

~~~sh
./install_presslens.sh
PRESSLENS_PORT=8768 ./launch_presslens.sh
~~~

## Rebuild the unified release

Use the authenticated 13-match rollback and prior 18-match scientific release. The rebuild reuses their qualified measurements and authenticates the two authorized playback sources against their committed provider Git blobs and Git LFS fingerprints.

~~~sh
app="$HOME/Documents/PressLens_20_Match_Private"
base="$HOME/Documents/PressLens_R21B_FPEDQ_Rollback"
previous="$HOME/Documents/PressLens_FPEDQ_Private/release"
provider="$HOME/Documents/GitHub/PressLens-Cup-2026/SkillCorner_opendata_soccer"
output="$HOME/Documents/PressLens_20_Match_Rebuild"
python3 "$app/unified_source/fpedq/unify.py" --base "$base" --previous "$previous" --provider "$provider" --output "$output"
python3 "$app/unified_source/fpedq/verify_unified.py" "$output"
python3 "$app/unified_source/fpedq/verify_unified.py" "$output" --match 1874553 --match 1886347 --match 1996435 --match 2007721 --match 2010085 --match 1925299 --match 1927964
python3 "$app/unified_source/fpedq/seal_unified.py" "$output" --base "$base" --previous "$previous"
~~~

Browser validation uses Chromium, Playwright, and Pillow. NumPy is used for tracking quantization and verification. Prior historical inference and AF3B1 recovery evidence remains available in the FPEDQ evidence directory.
