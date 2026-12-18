# Authenticated application build stages

All 42 files under application/ are byte-identical to the unified source files in the frozen private release. The following is the original macOS build pathway, not a newly verified end-to-end command. All output paths must be new, private, outside Git. The historical reproduction script expects the earlier R6.2 ZIP, not this candidate.

```sh
code="$PWD/application/fpedq"
# Set PRESSLENS_ROLLBACK, PRESSLENS_PROVIDER, PRESSLENS_R17E, PRESSLENS_R62,
# PRESSLENS_EVAL_SOURCE and PRESSLENS_EVAL_PROVENANCE to authenticated local inputs.
bash "$code/reproduce.sh" "$HOME/Documents/PressLens_Rebuild_18"
base="$PRESSLENS_ROLLBACK"
previous="$HOME/Documents/PressLens_Rebuild_18/release"
output="$HOME/Documents/PressLens_Rebuild_20"
python3 "$code/unify.py" --base "$base" --previous "$previous" --provider "$PRESSLENS_PROVIDER" --output "$output"
python3 "$code/verify_unified.py" "$output"
python3 "$code/verify_unified.py" "$output" --match 1874553 --match 1886347 --match 1996435 --match 2007721 --match 2010085 --match 1925299 --match 1927964
python3 "$code/seal_unified.py" "$output" --base "$base" --previous "$previous"
final="$HOME/Documents/PressLens_Rebuild_Final"
python3 "$code/experience/build.py" --base "$output" --output "$final"
python3 "$code/experience/verify.py" "$final"
python3 "$code/experience/polish_home.py" --release "$final"
```

The UX stage requires the exact approved intermediate manifest, including evidence; if the pin differs, stop and report. This recipe does not establish exact final-release archive parity (acceptance receipts and evidence may differ), nor fresh scientific regeneration of the 13 development matches. The final source files retain original macOS-specific copy and flag operations. No portability claim is made for these builders. The missing original anticipatory confidence model remains unresolved. The 13 archived development populations are required, five matches have historical-only measurements, and two have playback only. No unsupported values are synthesized.
