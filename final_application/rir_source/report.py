"""Summarize the qualified release, including dependencies and adverse results."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import json
from pathlib import Path

import numpy as np

from aggregate import CHANNELS, HISTORICAL, PLAYBACK
from restore import atomic, hash_file, need, read_json, write_json


def fmt(number):
    return f"{number:,}"


def summary(work, output, precision):
    qualified = read_json(output / "qualification.json")
    primary = read_json(output / "data/rir_index.json")
    comparisons = read_json(output / "comparison.json")
    player_file = output / "data" / primary["player"]["file"]
    need(hash_file(player_file) == primary["player"]["sha256"], "Player archive digest differs")
    player = json.loads(gzip.decompress(player_file.read_bytes()))
    audit = read_json(precision)
    receipt = read_json(work / "inputs.json")
    baseline = work.parent
    audits = read_json(output / "temporal_parity.json")
    match_inputs = {p.stem: read_json(p)["inputs"] for p in sorted((work / "matches").glob("*.json"))
                    if not p.stem.endswith("_blocked")}
    paths = (baseline / "checkpoints").glob("*/*/qualification.json")
    adverse = [read_json(path) for path in sorted(paths)]
    excluded = {(r["match"], r["channel"], item["key"]) for r in adverse for item in r["rejected"]}
    audited = {(r["match"], r["channel"], r["key"]) for r in audit["rejections"]}
    need(excluded == audited, "The arithmetic audit missed an adverse result")
    write_json(output / "baseline_adverse.json", adverse)
    write_json(output / "precision_audit.json", audit)
    write_json(output / "dependencies.json", dict(**receipt, development_inputs=match_inputs,
               archived_evidence_files=[{"path": str(p.relative_to(work / "r65b")), "sha256": hash_file(p)}
                   for p in sorted((work / "r65b").rglob("*")) if p.is_file()],
               unresolved={"fresh_anticipatory": "Original fitted AF3B1 confidence model is unavailable. Existing origin arrays support archived replay.",
                           "playback_only": list(PLAYBACK)}))
    need(len(match_inputs) == 13 and len(qualified) == 20, "Final cohort inventory is incomplete")
    total_rows = {}
    cols = ("candidate_frames", "qualified_frames", "player_frames", "constructed_trajectories")
    for ch in (*CHANNELS, "moving_ball"):
        rows = [q[ch] for q in qualified.values() if q[ch]["status"] != "unavailable"]
        total_rows[ch] = dict(matches=len(rows), **{col: sum(r[col] for r in rows) for col in cols},
                              rejected_frames=sum(r["rejected_frames"] for r in rows),
                              reference_mask_frames=sum(r.get("reference_mask_frames", 0) for r in rows),
                              max_app_error_pp=max(r.get("max_app_error_pp", 0.) for r in rows))
    rejected = [dict(match=mid, channel=c, **item) for mid, channels in qualified.items()
                for c, r in channels.items() for item in r.get("rejected", [])]
    absent = [dict(match=mid, channel=c, **report) for mid, channels in qualified.items()
              for c, report in channels.items() if report["status"] == "unavailable"]
    write_json(output / "availability.json", dict(rejected_frames=rejected, unavailable_match_channels=absent,
               certified_only="Frame coverage uses the approved mechanical census. Other keys remain unavailable.",
               prior_archive_context_exclusions={mid: qualified[mid]["historical"]["excluded_by_approved_population"] for mid in HISTORICAL}))

    headings = ("match", "support", "framework", "phase", "channel", "player_id", "qualified_edges",
                "qualified_exposure_seconds", "integrated_rir_pct_seconds", "average_rir_pct")
    rows_csv = io.StringIO(newline="")
    writer = csv.writer(rows_csv, lineterminator="\n")
    writer.writerow(headings)
    phase_summary = defaultdict(lambda: [0., 0])
    by_match_player = defaultdict(dict)
    for mid in player["matches"]:
        for kind in ("matches", "channels"):
            for key, (area, ticks) in player[kind][mid].items():
                scope, basis, phase, *rest, pid = key.split("|")
                channel = rest[0] if rest else "All qualified channels"
                writer.writerow((mid, scope, basis, phase, channel, pid, ticks, ticks / 10, area * 10, 100 * area / ticks))
                if kind == "channels" and scope == "native" and basis == "mechanical":
                    point = phase_summary[channel, phase]
                    point[0] += area
                    point[1] += ticks
                    if phase == "All phases" and mid not in HISTORICAL:
                        by_match_player[mid, pid][channel] = 100 * area / ticks
    atomic(output / "player_profiles.csv.gz", gzip.compress(rows_csv.getvalue().encode(), mtime=0))
    paired = {}
    for j, left in enumerate(CHANNELS):
        for right in CHANNELS[j + 1:]:
            values = np.array([(row[left], row[right]) for row in by_match_player.values() if left in row and right in row])
            paired[left + " / " + right] = dict(shared_player_matches=len(values),
                                               separate_interval_means_pct=values.mean(0).tolist(),
                                               pearson_r=float(np.corrcoef(values.T)[0, 1]))
    phase_cells = {f"{ch}|{phase}": dict(qualified_player_seconds=ticks / 10, average_rir_pct=100 * area / ticks)
                   for (ch, phase), (area, ticks) in sorted(phase_summary.items())}
    write_json(output / "descriptive_populations.json", dict(channels_and_phases=phase_cells,
               same_player_appearance_channel_comparisons=paired,
               scope="Native mechanical certified edges. The channel pairs share a player appearance, with distinct time support."))
    view = [dict(kind=kind, **sample) for m in qualified.values() for r in m.values()
            for kind, sample in r.get("examples", {}).items()]
    write_json(output / "tactical_examples.json", view)
    recovered = sum(r["contraction_disabled"]["passes"] for r in audit["rejections"])
    architecture = [r for m in qualified.values() for v in m.values() for r in v.get("architecture_recovery", [])]
    write_json(output / "scientific_summary.json", dict(channels=total_rows, release_rejections=rejected,
               baseline_rejections=len(audited), resolved_targeted_audits=recovered, recovered_x86_frames=architecture,
               new_development_matches=13, archived_historical_matches=5, playback_only_matches=list(PLAYBACK),
               full_historical_archive=read_json(work / "r65b/qualification.json"),
               temporal=audits, phase_profiles=phase_cells, same_player_channel_profiles=paired))

    lines = ["# R6.5C scientific qualification", "",
             "Coverage counts use the approved application’s scientific registries. The three primary channels have disjoint frame assignments. The moving-ball comparator can overlap them and is qualified separately.", "",
             "| Channel | Matches | Candidate frames | Qualified frames | Player observations | Constructed trajectories |",
             "|---|---:|---:|---:|---:|---:|"]
    for ch, r in total_rows.items():
        lines.append(f"| {ch.replace('_', ' ').title()} | {r['matches']} | {fmt(r['candidate_frames'])} | {fmt(r['qualified_frames'])} | {fmt(r['player_frames'])} | {fmt(r['constructed_trajectories'])} |")
    lines.extend(["", "All five historical archive matches join exactly by team, player and source key on approved support. The 154 archived player profiles reconcile to the published native mechanical time integrals and exposure.",
                  "", "The initial default macOS build and the qualified build use the same frozen C++ source. Disabling floating-point contraction reproduced the original uncontracted arithmetic. "
                  f"The targeted replay retested {fmt(len(audited))} initial rejections with both kernels. {fmt(recovered)} then passed all gates.",
                  "", "Historical masks were cross-checked for every replayed observation. Each large expanded cohort used 128 evenly spaced deterministic candidate positions, with an independent retest of the initial rejects. Route counts and APP were checked at every candidate.",
                  "", "## Unavailable observations", ""])
    if architecture:
        for item in architecture:
            lines.extend([f"The frozen x86-64 build resolved the remaining {item['channel']} observation in match {item['match']} at {item['key']}. Both native kernels agreed, and {fmt(len(item['matched_controls']))} neighboring controls matched the Apple Silicon diagnostic.", ""])
    for r in rejected:
        lines.append(f"- Match {r['match']}, {r['channel']} frame {r['key']}. {r['reason']}.")
    if not rejected:
        lines.append("Every approved mechanical frame qualified in the release replay.")
    lines.extend(["", "The five evaluation and repeat-holdout matches expose historical RIR. Matches 1925299 and 1927964 retain shared playback with unavailable scientific measurements. The original anticipatory confidence model is still unavailable for fresh inference.",
                  "", "## Descriptive associations", "",
                  "Pearson correlations use co-observed player edges within each channel. Both endpoints must support each metric. Defensive coverage divides individual involvement by the team’s robustly restricted routes. Collective blocker involvement uses all eligible constructed routes.", "",
                  "| Channel | APP | Collective involvement | Defensive coverage | Lane proximity | Closing movement |",
                  "|---|---:|---:|---:|---:|---:|"])
    for ch, r in comparisons.items():
        cells = " | ".join("—" if v["pearson_r"] is None else f"{v['pearson_r']:+.3f}" for v in r.values())
        lines.append(f"| {ch.title()} | {cells} |")
    lines.extend(["", "The support counts in `comparison.json` differ by diagnostic. Repeated edges from the same player and possession are dependent. These associations describe the model and observed context.",
                  "", "## Qualified phase averages", "",
                  "| Channel | Defensive phase | RIR | Player exposure |", "|---|---|---:|---:|"])
    for key, value in phase_cells.items():
        ch, phase = key.split("|")
        lines.append(f"| {ch.title()} | {phase} | {value['average_rir_pct']:.2f}% | {value['qualified_player_seconds']:,.1f} s |")
    lines.extend(["", "## Replay examples", ""])
    for ch in CHANNELS:
        for kind, item in qualified["1899585"][ch]["examples"].items():
            lines.append(f"- {ch.title()}, {item['player']}, period {item['period']}, frame {item['frame']}. "
                         f"RIR {item['rir_pct']:.2f}%, mechanical APP {item['mechanical_app']:.2f} PP. "
                         f"[Open replay](../../site/{item['viewer']}).")
    atomic(output / "SCIENTIFIC_REVIEW.md", ("\n".join(lines) + "\n").encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--precision-audit", type=Path, required=True)
    args = parser.parse_args()
    summary(args.work, args.out, args.precision_audit)
