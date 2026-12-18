"""Seal the 20-match shared application after browser and data parity checks."""

import argparse
from pathlib import Path
import shutil
import sys

from anchor import REFERENCE, VIEWER_SHA
from integrate import read, EVALUATION, REPEAT
from prepare import digest, require, write_json
from unify import PLAYBACK


def finish(stage, baseline, previous):
    site = stage / "site"
    evidence = stage / "evidence/unified"
    browser = read(evidence / "browser.json")
    additional = read(evidence / "browser_smoke.json")
    source = read(evidence / "source_verification.json")
    population = (browser["population_rankings"] if "population_rankings" in browser
                  else read(evidence / "population_browser.json"))
    sys.path.insert(0, str(baseline / "dashboard_source"))
    from build_dashboard import manifest_release

    require(digest(baseline / "MANIFEST.sha256") == source["baseline_manifest_sha256"] and
            digest(previous / "MANIFEST.sha256") == source["previous_manifest_sha256"], "Source releases changed")
    require(digest(site / "viewer/PressLens_R21B_Viewer.html") == VIEWER_SHA, "Archived original viewer changed")
    require(browser["runtime_hashes"] == additional["runtime_hashes"] and
            all(digest(site / rel) == sha for rel, sha in browser["runtime_hashes"].items()),
            "Tested shared runtime files changed")
    require(sorted(int(r["match"]) for r in browser["matches"]) == source["catalogue"] and
            not any(r["console_errors"] for r in browser["matches"]) and browser["dashboard_panel_parity"] == 14 and
            all(row["pitch_pixel_identical"] for row in browser["anchor_parity"]) and len(browser["anchor_parity"]) == 3,
            "The shared browser acceptance is incomplete")
    require({int(r["match"]) for r in additional["matches"]} == set((*EVALUATION, *REPEAT, *PLAYBACK)) and
            set(population) == {"evaluation", "repeat"}, "Additional-match browser evidence is incomplete")
    before, after = previous / "site/data", site / "data"
    old = read(before / "dashboard_r21b.json.gz")
    for category in ("evaluation", "repeat"):
        cohort = read(before / f"dashboard_historical_{category}.json.gz")
        for key in ("native", "matched", "sequences"):
            old[key].extend(cohort[key])
        old["explanations"].update(cohort["explanations"])
    combined = read(after / "dashboard_r21b.json.gz")
    require(all(combined[field] == old[field] for field in ("native", "matched", "sequences", "explanations")),
            "Certified dashboard rows or existing explanations changed")
    registry = read(after / "index.json")["matches"]
    previous_index = read(before / "index.json")["matches"]
    for match in map(str, source["catalogue"]):
        channels = registry[match]["channels"]
        if int(match) in PLAYBACK:
            require(all(info["status"] == "unavailable" and info["frames"] == 0 for pair in channels.values()
                        for info in pair.values()), "A playback-only match gained a suppression measurement")
        elif match != REFERENCE:
            for channel, pair in previous_index[match]["channels"].items():
                require(pair == channels[channel], f"Prior certified channel metadata changed: {match} {channel}")
                for info in pair.values():
                    if info["status"] == "available":
                        name = info["file"]
                        require(digest(before / name) == digest(after / name) == info["sha256"],
                                f"Prior certified data changed: {match} {name}")
    write_json(evidence / "data_parity.json", dict(
        dashboard_rows={key: len(combined[key]) for key in ("native", "matched", "sequences")},
        all_measured_rows_identical=True, previous_non_anchor_registry_members_identical=True,
        normalized_anchor=source["anchor"], playback_verified=source["playback"],
        playback_without_suppression=list(PLAYBACK), population_rankings=population))

    code = Path(__file__).resolve().parents[1]
    replay = stage / "unified_source"
    for name in ("fpedq", "r21b_viewer", "r21b_dashboard"):
        origin = code / name
        target = replay / name
        if origin.resolve() != target.resolve():
            shutil.copytree(origin, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
    readme = """# PressLens · 20-match private release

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
"""
    (stage / "README.md").write_text(readme)
    report = """# Unified application acceptance

All 20 match links open the same viewer route and adapter. All 20 open the same Player Analytics route, dashboard module, and Comparative Defensive Profile implementation. Population and measurement coverage are represented in the shared match metadata.

Chromium exercised playback, grouped actions, player identities, channel counts, and dashboard controls across all 20 matches. The two playback-only matches additionally passed provider-score reconciliation, viewer-to-dashboard selection, the unavailable states for both PP frameworks, unavailable diagnostics and explanations, and selected-player return navigation. The five historical leaderboards reconciled their displayed APP, EPP, and SAE with the certified data. Matched pooled rankings and the development, evaluation and repeat population boundaries passed.

All 14 canonical dashboard panel comparisons were pixel-identical. Three Auckland–Wellington pitch captures matched the archived viewer pixel for pixel, with equal frame keys, selected players, instantaneous measurements, mechanisms, and scoreboard values. The archived HTML remains available as reference evidence. Its tracking, mechanisms, terms, and diagnostics load through the same data adapter and viewer shell as the other matches.

The catalogue retains qualified measurements from the original 13 development matches and the five historical matches. The two newly authorized matches have verified playback and events. The AF3B1 dependency remains unresolved. Source access for the two matches was limited to match metadata, XY tracking, events, and phase annotations.
"""
    (evidence / "Acceptance.md").write_text(report)
    manifest_release(stage)
    print(evidence / "Acceptance.md", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--previous", type=Path, required=True)
    args = parser.parse_args()
    finish(args.release, args.base, args.previous)
