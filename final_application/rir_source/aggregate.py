"""Integrate RIR on certified edges and compare diagnostics on shared player-time."""
import argparse
from collections import defaultdict
import csv
import gzip
import io
import importlib
import json
from pathlib import Path
import sys

import numpy as np

from compute import CHANNELS, DEVELOPMENT
from restore import atomic, hash_file, manifest, need, read_json, sha, write_json

HISTORICAL = ("1874553", "1886347", "1996435", "2007721", "2010085")
PLAYBACK = ("1925299", "1927964")
COMPARISONS = ("Mechanical APP", "Collective blocker involvement", "Defensive coverage",
               "Passing-lane proximity", "Closing movement")
UNAVAILABLE = "No certified mechanical population for this channel."
PLAYBACK_REASON = "This match supports tracking playback. Scientific measurements are unavailable."


def compact_gzip(path, payload):
    data = gzip.compress(json.dumps(payload, separators=(",", ":"), allow_nan=False).encode(), compresslevel=5, mtime=0)
    atomic(path, data)
    return dict(file=path.name, sha256=sha(data))


def sorted_keys(registry):
    return sorted(registry, key=lambda key: tuple(map(int, key.split("|"))))


def replayed(work, mid, channel, keys, info, precision, architecture):
    checkpoint = work / "checkpoints" / mid / channel
    report = read_json(checkpoint / "qualification.json")
    need(report["source_registry_sha256"] == info["sha256"] and
         report["candidate_frames"] == len(keys), "Replay registry identity differs")
    frames = {}
    receipts = sorted(checkpoint.glob("[0-9]*.json"))
    reconstructed_rejections = {}
    for receipt_path in receipts:
        receipt = read_json(receipt_path)
        raw = receipt_path.with_suffix(".npz").read_bytes()
        need(sha(raw) == receipt["sha256"], f"Replay checkpoint digest differs: {receipt_path}")
        for entry in receipt["rejected"]:
            need(entry["key"] not in reconstructed_rejections, "Duplicate rejected frame")
            reconstructed_rejections[entry["key"]] = entry["reason"]
        with np.load(io.BytesIO(raw), allow_pickle=False) as payload:
            positions = payload["positions"]
            need(len(positions) == receipt["matched"], "Verified checkpoint count differs")
            if len(positions):
                for i, a, b, n in zip(positions, payload["rate"], payload["collective"], payload["routes"], strict=True):
                    key = keys[i]
                    need(key not in frames, "Duplicate replayed frame")
                    frames[key] = (a, b, int(n))
    need(len(frames) == report["qualified_frames"] and not frames.keys() & reconstructed_rejections.keys() and
         frames.keys() | reconstructed_rejections.keys() == set(keys) and
         reconstructed_rejections == {r["key"]: r["reason"] for r in report["rejected"]}, "Replay accounting differs")
    for key, test in precision.get((mid, channel), {}).items():
        if test["passes"] or key not in frames:
            continue
        frames.pop(key)
        report["rejected"].append(dict(key=key, reason=test["reason"], audit="targeted fast/reference comparison"))
        report["qualified_frames"] -= 1
        report["player_frames"] -= 11
        report["rejected_frames"] += 1
        report["positive_app_zero_rir"] -= test["positive_app_zero_rir"]
        for name, count in zip(("constructed_trajectories", "collectively_robust", "individually_robust_present",
                                "collectively_robust_without_individual"), test["route_counts"]):
            report[name] -= count
    proven = architecture.get((mid, channel), {})
    accepted = {key: r for key, r in proven.items() if r["status"] == "qualified"}
    need(accepted.keys() <= {r["key"] for r in report["rejected"]}, "Architecture audit must recover an earlier rejection")
    for key, test in accepted.items():
        a, b = (np.asarray(test[name]) for name in ("rates", "collective"))
        need(test["fast_reference_verified"] and bool(test["matched_controls"]) and
             test["max_app_error_pp"] <= 1e-10 and test["source_registry_sha256"] == info["sha256"] and
             a.shape == b.shape == (11,) and np.all((0 <= a) & (a <= b) & (b <= 100)) and
             test["route_counts"][0] > 0, "Invalid architecture-recovered observation")
        frames[key] = (a, b, test["route_counts"][0])
        report["rejected"] = [r for r in report["rejected"] if r["key"] != key]
        report["qualified_frames"] += 1
        report["player_frames"] += 11
        report["rejected_frames"] -= 1
        report["reference_mask_frames"] += 1
        report["positive_app_zero_rir"] += test["positive_app_zero_rir"]
        report["max_app_error_pp"] = max(report["max_app_error_pp"], test["max_app_error_pp"])
        for name, count in zip(("constructed_trajectories", "collectively_robust", "individually_robust_present",
                                "collectively_robust_without_individual"), test["route_counts"]):
            report[name] += count
        report.setdefault("architecture_recovery", []).append({k: v for k, v in test.items() if k not in {"rates", "collective"}})
    need(sum(cell[2] for cell in frames.values()) == report["constructed_trajectories"], "Qualified route census differs")
    report["checkpoint_manifest"] = {p.name: hash_file(p) for p in receipts}
    report["status"] = ("unavailable" if not frames else
                        "qualified_with_rejections" if reconstructed_rejections else "qualified")
    return frames, report


def reused(work, mid, registry, archive_pins):
    path = work / "r65b/full" / f"{mid}.json"
    need(hash_file(path) == archive_pins[f"full/{mid}.json"], "Historical RIR evidence changed")
    archived = read_json(path)
    need(archived["status"] == "PASS" and not archived["failures"], "Historical RIR qualification failed")
    frames = {}
    outside = []
    for row in archived["rows"]:
        key = f"{row['period']}|{row['frame']}"
        original = registry.get(key)
        if original is None:
            outside.append(key)
            continue
        roster = row["player"]
        need(row["team"] == original["team"] and set(roster) == set(original["players"]), "Historical identity differs")
        order = [roster.index(i) for i in original["players"]]
        routes = int(row["routes"])
        need(routes > 0, "Archived reachability denominator unavailable")
        a, b = (100 * np.asarray(row[k], dtype=float)[order] / routes
                for k in ("individual_all_four", "collective_involvement"))
        need(np.all((a >= 0) & (a <= b) & (b <= 100)), "Archived rate bounds differ")
        frames[key] = (a, b, routes)
    need(frames.keys() == registry.keys(), f"Published historic registry coverage differs: {mid}")
    report = dict(match=int(mid), channel="historical", status="reused", candidate_frames=len(registry),
                  qualified_frames=len(frames), player_frames=11 * len(frames), rejected_frames=0,
                  constructed_trajectories=sum(f[2] for f in frames.values()),
                  published_positive_app_zero_rir=sum(int(np.sum((a == 0) & (np.asarray(registry[k]["instant"])[:, 0] > 0)))
                                                      for k, (a, _, _) in frames.items()),
                  full_prior_census={k: v for k, v in archived.items() if k != "rows"},
                  excluded_by_approved_population=outside)
    return frames, report


def phase_lookup(overlay, periods, frames, phase_names):
    phases = {}
    for p, bands in overlay["phases"].items():
        for start, stop, team, phase, identity in bands:
            for f in range(start, stop):
                key = int(p), f
                phases[key] = None if key in phases else (team, phase, identity)
    excluded = {(int(periods[i]), int(frames[i])) for i in overlay["interruptions"]}

    def scope(p, f, team):
        current = phases.get((p, f))
        if (current and current == phases.get((p, f - 1)) and current[0] == team and
            all((p, k) not in excluded for k in (f - 1, f))):
            return phase_names.get(current[1], "Unallocated phase")
        return "Unallocated phase"

    return scope


def describe(rate):
    if not rate.size:
        return dict(count=0)
    return dict(count=int(rate.size), mean=float(rate.mean()), zero_count=int((rate == 0).sum()),
                quantiles=dict(zip(("p0", "p10", "p25", "p50", "p75", "p90", "p95", "p100"),
                                   np.quantile(rate, (0, .1, .25, .5, .75, .9, .95, 1)).tolist())))


class Correlation:
    def __init__(self):
        self.sums = np.zeros((len(COMPARISONS), 6))

    def include(self, rates, diagnostics):
        for i, x in enumerate(diagnostics.T):
            finite = np.isfinite(x)
            a, b = rates[finite], x[finite]
            self.sums[i] += (len(a), a.sum(), b.sum(), a @ a, b @ b, a @ b)

    def results(self):
        report = {}
        for name, (n, a, b, aa, bb, ab) in zip(COMPARISONS, self.sums):
            vx, vy = (max(0., n * aa - a * a), max(0., n * bb - b * b))
            report[name] = dict(coobserved_player_edges=int(n), coobserved_player_seconds=n / 10,
                                pearson_r=float(np.clip((n * ab - a * b) / (vx * vy) ** .5, -1, 1))
                                if vx > 0 and vy > 0 else None)
        return report


def edge_report(channel, frames, registers, phase, evidence, track_keys, player_ids, aggregates,
                channel_aggregates, comparisons):
    lookup, diag_channel, diag_team, diag_roster, diag_values = evidence
    roster = registers["mechanical"]
    edges = {}
    phase_counts = {}
    for basis, registry in registers.items():
        certified = [key for key, row in registry.items() if row["edge"]]
        selected, values, slots, labels, observations, pair = [], [], [], [], [], []
        for key in certified:
            p, f = map(int, key.split("|"))
            prior = f"{p}|{f - 1}"
            row, before = registry[key], registry[prior]
            need(row["team"] == before["team"] and row["players"] == before["players"] and
                 row["channel"] == before["channel"] == channel and
                 row["players"] == roster[key]["players"] == roster[prior]["players"], "Certified edge crosses context")
            if key not in frames or prior not in frames:
                continue
            selected.append(key)
            value = .5 * (frames[key][0] + frames[prior][0])
            values.append(value)
            slots.append(np.searchsorted(player_ids, row["players"]))
            labels.append(phase(p, f, row["team"]))
            pair.append(registers["danger" if basis == "mechanical" else "mechanical"].get(key, {}).get("edge", False))
            if basis != "mechanical":
                continue
            avg_app = .5 * (np.asarray(row["instant"])[:, 0] + np.asarray(before["instant"])[:, 0])
            collective = .5 * (frames[key][1] + frames[prior][1])
            j, k = [lookup[track_keys[k]] for k in (key, prior)]
            diagnostic = np.full((11, 3), np.nan)
            if (min(j, k) >= 0 and diag_channel[j] == diag_channel[k] == CHANNELS.index(channel) and
                diag_team[j] == diag_team[k] == row["team"] and set(diag_roster[j]) == set(diag_roster[k]) == set(row["players"])):
                original = [np.searchsorted(diag_roster[i], row["players"]) for i in (j, k)]
                diagnostic = .5 * (diag_values[j, original[0]][:, [4, 1, 2]] + diag_values[k, original[1]][:, [4, 1, 2]])
            observations.append(np.column_stack((avg_app, collective, diagnostic)))
        edges[basis] = (set(selected), len(certified), len(selected))
        if not selected:
            phase_counts[basis] = {}
            continue
        values, slots, labels, pair = map(np.asarray, (values, slots, labels, pair))
        phase_counts[basis] = {str(p): int((labels == p).sum()) for p in np.unique(labels)}
        if basis == "mechanical":
            comparisons.include(values.ravel(), np.concatenate(observations))
        for label in ("All phases", *np.unique(labels)):
            within = np.ones(len(labels), dtype=bool) if label == "All phases" else labels == label
            for support, eligible in (("native", within), ("matched", within & pair)):
                for target, key in ((aggregates, (support, basis, label)),
                                    (channel_aggregates, (support, basis, label, channel))):
                    area, ticks = target[key]
                    np.add.at(area, slots[eligible], values[eligible] / 100)
                    np.add.at(ticks, slots[eligible], 1)
    return {k: dict(certified=v[1], rir=v[2], phases=phase_counts[k]) for k, v in edges.items()}


def rows_of(bucket, player_ids):
    return {"|".join((*key, str(pid))): [float(total), int(count)]
            for key, (area, ticks) in sorted(bucket.items())
            for pid, total, count in zip(player_ids, area, ticks) if count}


def examples_of(mid, channel, keys, frames, registry, meta):
    result = {}
    for key in keys:
        if key not in frames:
            continue
        rate, collective, routes = frames[key]
        row = registry[key]
        app = np.asarray(row["instant"])[:, 0]
        for name, mask, rank in (
            ("positive_app_zero_rir", (app > 0) & (rate == 0), app),
            ("high_individual_rir", rate > 0, rate),
        ):
            if not mask.any():
                continue
            j = int(np.argmax(np.where(mask, rank, -1)))
            if name in result and result[name]["selection_value"] >= rank[j]:
                continue
            pid = row["players"][j]
            p, f = key.split("|")
            result[name] = dict(match=mid, channel=channel, player_id=pid, player=meta["players"][str(pid)]["name"],
                                period=int(p), frame=int(f), routes=routes, rir_pct=float(rate[j]),
                                collective_involvement_pct=float(collective[j]), mechanical_app=float(app[j]),
                                selection_value=float(rank[j]), viewer=f"viewer/match.html?match={mid}&period={p}&frame={f}&player={pid}")
    return result


def build(work, release, out, only_reused=False, incremental=False, assessment=None, alternate=None):
    data = release / "site/data"
    sys.path.insert(0, str(release / "dashboard_source"))
    diagnostics = importlib.import_module("build_defensive_profile")
    scientific = importlib.import_module("verify_science")
    approved_data = manifest((release / "MANIFEST.sha256").read_bytes())
    receipt = read_json(work / "inputs.json")
    precision = defaultdict(dict)
    architecture = defaultdict(dict)
    if "arithmetic" in receipt and not incremental:
        need(assessment is not None, "Include the targeted arithmetic audit for all first-pass rejections")
    if assessment is not None:
        tested = read_json(assessment)
        need(tested["uncontracted_kernel_sha256"] == receipt["native"], "Targeted audit used a different kernel build")
        for frame in tested["rejections"]:
            precision[str(frame["match"]), frame["channel"]][frame["key"]] = frame["contraction_disabled"]
    if alternate is not None:
        recovered = read_json(alternate)
        need(recovered["source_sha256"] == hash_file(Path(__file__).with_name("x86_probe.cpp")),
             "The alternate-architecture wrapper changed")
        for frame in recovered["observations"]:
            architecture[str(frame["match"]), frame["channel"]][frame["key"]] = frame
        write_json(out / "architecture_audit.json", recovered)
    import zipfile
    from restore import archive_manifest

    with zipfile.ZipFile(receipt["archives"]["evidence"]["path"]) as z:
        evidence_pins = archive_manifest(z)
    prior_csv = work / "r65b/temporal/player_rir.csv"
    need(hash_file(prior_csv) == evidence_pins["temporal/player_rir.csv"], "Historical temporal evidence changed")
    with prior_csv.open(newline="") as f:
        historical = {(r["match"], r["player_id"]): r for r in csv.DictReader(f)}
    seen_historical = set()
    base_index, matches = (read_json(data / name) for name in ("index.json", "matches.json"))
    frozen_player = json.loads(gzip.decompress((data / "dashboard_r21b.json.gz").read_bytes()))
    expected_ticks = defaultdict(dict)
    for support in ("native", "matched"):
        for row in frozen_player[support]:
            key = "|".join((support, row["framework"], row["phase"], row["player_id"]))
            expected_ticks[row["match"]][key] = round(row["exposure"] * 10)
    population, summary, player, detailed = {}, {}, {}, {}
    correlations = defaultdict(Correlation)
    candidates = list(map(str, DEVELOPMENT)) + list(HISTORICAL) + list(PLAYBACK)
    for mid in candidates:
        meta = matches[mid]
        cohorts = base_index["matches"][mid]["channels"]
        player[mid], detailed[mid] = {}, {}
        summary[mid] = {}
        frame_data, channel_info = {}, {}
        if mid in PLAYBACK:
            population[mid] = dict(channels={ch: dict(status="unavailable", reason=PLAYBACK_REASON)
                                             for ch in (*CHANNELS, "moving_ball")})
            summary[mid] = population[mid]["channels"]
            continue
        if only_reused and mid not in HISTORICAL:
            continue
        frame, period = diagnostics.tracking(data, meta)
        track_keys = {f"{p}|{f}": i for i, (p, f) in enumerate(zip(period, frame))}
        overlay_path = data / f"{mid}_viewer.json.gz"
        need(hash_file(overlay_path) == approved_data[f"site/data/{overlay_path.name}"], "Viewer context changed")
        overlay = json.loads(gzip.decompress(overlay_path.read_bytes()))
        if mid in HISTORICAL:
            phase = phase_lookup(overlay, period, frame, scientific.PHASES)
        else:
            archive_path = receipt["archives"]["context"]["path"]
            with zipfile.ZipFile(archive_path) as z:
                pins = json.loads(z.read("SHA256.json"))
                phase, _ = scientific.frozen_context(z, pins, release / "site", mid, meta)
        if mid == "1899585":
            archive = diagnostics.anchor(release / "site", frame, period)
        elif overlay["diagnostic"]:
            archive = diagnostics.additional(data, mid, meta, frame, period)
        else:
            empty = np.empty(0, dtype=int)
            archive = (empty, empty, empty, np.empty((0, 11), dtype=int), np.empty((0, 11, 5)))
        evidence = diagnostics.diagnostic_frames(archive, len(frame))
        player_ids = np.asarray(sorted(map(int, meta["ids"])))
        aggregates = defaultdict(lambda: (np.zeros(len(player_ids)), np.zeros(len(player_ids), dtype=int)))
        by_channel = defaultdict(lambda: (np.zeros(len(player_ids)), np.zeros(len(player_ids), dtype=int)))
        for channel in (*CHANNELS, "moving_ball"):
            infos = cohorts.get(channel, {})
            mechanical = infos.get("mechanical", {})
            if mechanical.get("status") != "available":
                summary[mid][channel] = channel_info[channel] = dict(status="unavailable", reason=UNAVAILABLE)
                continue
            qpath = work / "checkpoints" / mid / channel / "qualification.json"
            if mid not in HISTORICAL and not qpath.is_file() and incremental:
                summary[mid][channel] = channel_info[channel] = dict(status="unavailable", reason="Replay qualification is pending.")
                continue
            registry = scientific.source(data, mechanical)
            keys = sorted_keys(registry)
            frames, report = (reused(work, mid, registry, evidence_pins) if mid in HISTORICAL
                              else replayed(work, mid, channel, keys, mechanical, precision, architecture))
            if channel != "moving_ball":
                danger = infos["danger"]
                drows = scientific.source(data, danger) if danger["status"] == "available" else {}
                need(drows.keys() <= registry.keys() and all(r["players"] == registry[k]["players"] and
                     r["team"] == registry[k]["team"] for k, r in drows.items()), "Valuation roster scope differs")
                report["edges"] = edge_report(channel, frames, {"mechanical": registry, "danger": drows}, phase,
                                              evidence, track_keys, player_ids, aggregates, by_channel, correlations[channel])
                need(all(v["certified"] == infos[basis].get("edges", 0) for basis, v in report["edges"].items()),
                     f"Approved edge census differs: {mid} {channel}")
                report["examples"] = examples_of(mid, channel, keys, frames, registry, meta)
            else:
                need(mechanical["role"] == "comparator" and mechanical["edges"] == 0, "Moving-ball scope differs")
                report["interpretation"] = ("A separately qualified snapshot using the tracked ball coordinates as a single origin, "
                                            "with the frozen constructed delivery timings and receiver eligibility. The replay "
                                            "does not model an already moving ball’s observed flight or contribute to player exposure.")
            report["distribution_pct"] = describe(np.concatenate([a for a, _, _ in frames.values()]) if frames else np.array([]))
            report["source_registry_sha256"] = mechanical["sha256"]
            report["coverage"] = len(frames) / len(keys)
            summary[mid][channel] = report
            channel_info[channel] = {k: report[k] for k in ("status", "candidate_frames", "qualified_frames", "coverage")}
            if frames:
                frame_data[channel] = {k: [a.round(8).tolist(), n] for k, (a, _, n) in frames.items()}
            print(mid, channel, len(frames), "/", len(keys), flush=True)
        player[mid], detailed[mid] = rows_of(aggregates, player_ids), rows_of(by_channel, player_ids)
        actual_ticks = {key: ticks for key, (_, ticks) in player[mid].items()}
        expected = expected_ticks[mid]
        need(all(ticks <= expected.get(key, -1) for key, ticks in actual_ticks.items()),
             f"RIR exposure exceeds the approved player/phase scope: {mid}")
        complete = all(v["status"] in {"qualified", "reused"} or v.get("reason") == UNAVAILABLE
                       for ch, v in channel_info.items() if ch != "moving_ball")
        if complete:
            need(actual_ticks == expected, f"Qualified RIR exposure differs from equivalent approved support: {mid}")
        if mid in HISTORICAL:
            max_integral = max_exposure = 0.
            for key, (integral, ticks) in player[mid].items():
                if not key.startswith("native|mechanical|All phases|"):
                    continue
                pid = key.split("|")[-1]
                row = historical[mid, pid]
                seen_historical.add((mid, pid))
                max_integral = max(max_integral, abs(integral * 10 - float(row["integrated_rir_pct_seconds"])))
                max_exposure = max(max_exposure, abs(ticks / 10 - float(row["qualified_exposure_s"])))
            need(max(max_integral, max_exposure) <= 1e-8, f"Historical temporal parity failed: {mid} {max_integral} {max_exposure}")
            summary[mid]["historical"]["archived_temporal_parity"] = dict(integral_error_pct_seconds=max_integral,
                                                                        exposure_error_seconds=max_exposure)
        population[mid] = dict(channels=channel_info)
        if frame_data:
            population[mid].update(compact_gzip(out / "data" / f"{mid}_rir.json.gz", dict(match=mid, channels=frame_data)))
    need(seen_historical == historical.keys(), "Historical player aggregate comparison is incomplete")
    player_file = compact_gzip(out / "data/rir_player.json.gz", dict(matches=player, channels=detailed))
    write_json(out / "data/rir_index.json", dict(schema="presslens.rir.v1", matches=population, player=player_file))
    comparison = {channel: accumulator.results() for channel, accumulator in correlations.items()}
    write_json(out / "qualification.json", summary)
    write_json(out / "comparison.json", comparison)
    outputs_equal = {}
    for mid, rows in detailed.items():
        pooled = defaultdict(lambda: [0., 0])
        for key, (total, ticks) in rows.items():
            a, b, phase, _, pid = key.split("|")
            point = pooled["|".join((a, b, phase, pid))]
            point[0] += total
            point[1] += ticks
        need(pooled.keys() == player[mid].keys(), "Channel aggregate profile keys differ")
        maximum = max((abs(a - player[mid][key][0]) for key, (a, _) in pooled.items()), default=0.)
        need(maximum < 1e-8 and all(t == player[mid][k][1] for k, (_, t) in pooled.items()),
             "Channel aggregates do not close to player aggregates")
        outputs_equal[mid] = maximum
    write_json(out / "temporal_parity.json", dict(prior_profile_count=len(seen_historical),
               max_channel_closure_error=outputs_equal))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--only-reused", action="store_true")
    p.add_argument("--incremental", action="store_true")
    p.add_argument("--precision-audit", type=Path)
    p.add_argument("--architecture-audit", type=Path)
    args = p.parse_args()
    build(args.work, Path(read_json(args.work / "inputs.json")["release"]), args.out, args.only_reused,
          args.incremental, args.precision_audit, args.architecture_audit)
