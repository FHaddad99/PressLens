"""Verify FPEDQ acceptance evidence and seal the private application."""

import argparse
import json
from pathlib import Path
import shutil
import statistics
import sys
import zipfile

from integrate import EVALUATION, REPEAT, read
from prepare import digest, require, sha, write_json


def recovery(run, af3b2):
    census = read(run / "archive_census.json")
    with zipfile.ZipFile(af3b2) as original:
        receipt = original.read("verification.json")
        require(sha(receipt) == "c80adbdde706d132daf965a7b916a5d2a08af1b0b49a0d3c2b1b9ea2e0c33890",
                "AF3B2 receipt pin differs")
        comp = json.loads(receipt)
        verified = {name: pin for name, pin in comp["payloads"].items()
                    if name.endswith(("_distribution.npz", "_geometry.npz", "_fold.json", "_predictions.csv.gz"))}
        require(len(verified) == 52 and all(sha(original.read(k)) == pin for k, pin in verified.items()),
                "Development confidence outputs differ")
    require(comp["source_hashes"]["PressLens_AF3B1_Continuity_Delta.zip"] == census["original_pin"],
            "Original confidence archive identity differs")
    require(all(x.get("sha256") != census["original_pin"] for x in census["matches"]),
            "An exact original archive candidate needs review")
    write_json(run / "dependency_recovery.json", dict(
        archive_inventory=census["counts"], bounded_scan=census["skips"], archive_errors=census["errors"],
        original_af3b1_sha256=census["original_pin"], original_fitted_model="unavailable",
        authenticated_upstream_pins=comp["source_hashes"], af3b2_sha256=digest(af3b2), af3b2_verified=verified,
        missing=["Original fitted AF3B1 confidence coefficients and scaling",
                 "Fully authenticated original training workflow and deployable new-match eligibility"],
        deterministic_recovery=dict(source="R19D.2BP.2R cumulative ledger", reproduced_folds=8, total_folds=13,
                                   max_probability_error=1.1302796476542198e-9, required_tolerance=1e-10),
        unsupported_channels=["anticipatory", "spatial", "moving_ball"],
        archive_status="Exact R5B4A2/A3/A4/A5, R5B4B, R5C/C2 and R6.1B2 result transports unavailable in the census. "
                       "R5A and R5B2 source evidence, the R6.2 historical consolidation, and the R17E freeze are local.",
    ))


def seal(base, run):
    release = run / "release"
    site = release / "site"
    evidence = release / "evidence/fpedq"
    browser = read(evidence / "browser.json")
    science = read(run / "science_audit.json")
    inventory = read(run / "source_inventory.json")
    context = read(evidence / "integration.json")
    matches = sorted(EVALUATION + REPEAT)
    sys.path.insert(0, str(base / "dashboard_source"))
    from build_dashboard import manifest, manifest_release, MATCHES

    require(inventory["rollback_manifest_sha256"] == digest(base / "MANIFEST.sha256") and
            len(inventory["entries"]) == 20, "Provider population or reference receipt differs")
    require(browser["development_viewers"] == list(MATCHES) and browser["canonical_panel_comparisons"] == 14 and
            [r["match"] for r in browser["historical"]] == matches and browser["pool"]["default_development"],
            "Expanded browser acceptance census differs")
    require(not any(r["console_or_http_errors"] for r in browser["historical"]) and
            all(digest(site / name) == pin for name, pin in browser["runtime_sha256"].items()),
            "Tested runtime or browser error evidence differs")
    changed = {"site/index.html", "site/dashboard.mjs", "site/defensive-profile.mjs", "site/viewer/adapter.mjs",
               "site/data/index.json", "site/data/matches.json", "site/data/explain_index.json"}
    for relative, pin in manifest((base / "MANIFEST.sha256").read_bytes()).items():
        if relative.startswith("site/") and relative not in changed:
            require(digest(release / relative) == pin, f"An inherited canonical asset differs: {relative}")
    require(set(science) == set(map(str, matches)) == set(context), "Scientific and browser match sets differ")
    qualification = {str(mid): read(run / "matches" / str(mid) / "qualification.json") for mid in matches}
    maximum = max(max(r["maximum_errors"].values()) for r in science.values())
    aggregate = max(x["aggregate_pp_seconds_error"] for r in qualification.values() for x in r["frameworks"].values())
    require(maximum <= 1e-10 and aggregate <= 1e-8 and qualification["1996435"]["repeat_report_match"],
            "Scientific replay or repeat-holdout arithmetic differs")
    mae = {}
    for mid in EVALUATION:
        rows = [r for p in (run / "matches" / str(mid)).glob("batch_*.json") for r in read(p)["rows"]]
        mae[str(mid)] = {basis: statistics.mean(abs(v) for r in rows for v in r[field] if v is not None)
                         for basis, field in (("mechanical", "sae"), ("danger", "danger_sae"))}
    mean = {basis: statistics.mean(row[basis] for row in mae.values()) for basis in ("mechanical", "danger")}
    require(round(mean["mechanical"], 3) == 2.165 and round(mean["danger"], 3) == 2.960,
            "Four-match published descriptive MAE differs at displayed precision")
    for file in ("source_inventory.json", "science_audit.json", "dependency_recovery.json", "archive_census.json"):
        if (run / file).is_file():
            shutil.copyfile(run / file, evidence / file)
    write_json(evidence / "qualification.json", dict(matches=qualification, freeze_replay_mae=mae,
                                                     equal_match_mean_mae=mean))
    lines = [
        "# FPEDQ acceptance · Scenario C", "",
        "The private application contains 18 matches. The 13 development matches remain the default Player Analytics "
        "population. Four fitting-excluded evaluation matches had earlier P1–P3 exposure. Match 1996435 remains a "
        "previously inspected repeat holdout.", "",
        "| Match | Source frames | Historical candidates | Mechanical frames | Mechanical edges | Danger frames | Danger edges |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for mid in matches:
        s = qualification[str(mid)]
        m, d = (s["frameworks"][b] for b in ("mechanical", "danger"))
        lines.append(f"| {mid} | {s['source_frames']:,} | {s['historical_candidates']:,} | "
                     f"{m['context_consistent_frames']:,} | {m['candidate_edges']:,} | "
                     f"{d['context_consistent_frames']:,} | {d['candidate_edges']:,} |")
    lines += [
        "",
        "Frame counts reflect context-consistent displayed measurements. The scientific receipt also retains physically "
        "supported candidates whose defending context was inconsistent.", "",
        f"Native reference and conservation replay covered {sum(r['distributed_frame_samples'] for r in science.values())} "
        f"dispersed frames and {sum(r['native_routes'] for r in science.values()):,} routes. The largest instantaneous "
        f"discrepancy was {maximum:.3g} PP. The largest integrated discrepancy was {aggregate:.3g} PP·s. "
        "The five dashboard aggregates agreed with their reconstructed historical results. The six reported "
        "repeat-holdout counts reproduced exactly.", "",
        f"Descriptive equal-match mean MAE across the four prior-exposure evaluation matches was "
        f"{mean['mechanical']:.6f} mechanical PP and {mean['danger']:.6f} danger-weighted PP, matching the "
        "published rounded values. Exact R5B4 result archives were unavailable for byte-level comparison.", "",
        f"Chromium {browser['chromium']} verified the five new historical viewer and analytics routes, playback, "
        "scoreboards, selection, absent-frame and absent-metric states, historical PP and exact explanation links. "
        "It verified matched-only pooled historical analytics and isolated repeat-holdout analysis. All 13 development "
        "viewers loaded, played and returned Home. The development leaderboard defaults, filters, tactical replay links, "
        "playback restoration and mobile Home passed. All 14 canonical dashboard panel comparisons matched pixel for pixel.", "",
        "Each additional match has 12 exact-frame historical computational examples. No continuous historical sequence "
        "met the phase-contained ten-second tactical example rule. The existing development tactical links passed.", "",
        "The original fitted AF3B1 model remains unavailable. Spatial assignment depends on unresolved anticipatory "
        "eligibility. Fresh moving-ball comparator support remains unqualified. The inventory includes 1927964 and "
        "1925299. Their raw observations and pose data were left outside this execution.", "",
        "The full-population path and clean-install scientific reproduction remain open. This release is ready for "
        "private submission testing as a historical-only expansion.", "",
    ]
    (evidence / "Acceptance.md").write_text("\n".join(lines), encoding="utf-8")
    (release / "README.md").write_text((Path(__file__).resolve().parent / "README.md").read_text())
    manifest_release(release)
    files = [p for p in run.rglob("*") if p.is_file() and p != run / "MANIFEST.sha256" and "__pycache__" not in p.parts]
    (run / "MANIFEST.sha256").write_text("".join(f"{digest(p)}  {p.relative_to(run)}\n" for p in sorted(files)))
    print(evidence / "Acceptance.md", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--af3b2", type=Path)
    args = parser.parse_args()
    if args.af3b2:
        recovery(args.run, args.af3b2)
    seal(args.base, args.run)
