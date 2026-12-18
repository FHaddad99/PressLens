"""Reintegrate qualified native and matched edges and authenticate selected replay evidence."""

import argparse
import base64
import bisect
from collections import Counter, defaultdict
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import zipfile

import numpy as np

from build_dashboard import DASHBOARD, MATCHES, digest, read_json, require, write_json


PHASES = {
    "medium_block": "Mid-block", "low_block": "Low block", "high_block": "High block",
    "defending_transition": "Defensive transition", "defending_direct": "Defending direct play",
    "defending_quick_break": "Defending quick break", "defending_set_play": "Defending set play", "chaotic": "Chaotic",
}
FRAMEWORKS = ("mechanical", "danger")
INSTANT = 1e-10
INTEGRATED = 1e-8


def source(data, info):
    path = data / info["file"]
    require(digest(path) == info["sha256"], f"Qualified member hash differs: {path.name}")
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def frozen_context(z, pins, site, mid, meta):
    phases = defaultdict(list)
    if mid == MATCHES[0]:
        viewer = (site / "viewer/PressLens_R21B_Viewer.html").read_text(encoding="utf-8")
        payload = re.search(r'<script id="pl-full-payload" type="text/plain">([^<]+)</script>', viewer)[1]
        anchor = json.loads(gzip.decompress(base64.b64decode(payload)))
        interruption = {(r["period"], r["frame"]) for r in anchor["old"] if r.get("interruption")}
        for period, values in json.loads(re.search(r"const plDefPhaseRows=(\{[^;]+\});", viewer)[1]).items():
            phases[int(period)] = [tuple(v) for v in values]
        blockers = json.loads(re.search(r"const plBlockers=new Map\((\[.*\])\.map\(", viewer)[1])
        selected = set()
        examples = []
        # Use the original exact blocker records. Select the first archived observation for each defender.
        for period, frame, players, *_ in blockers:
            if any(pid not in selected for pid in players):
                examples.append(dict(period=period, frame=frame, players=[pid for pid in players if pid not in selected]))
                selected.update(players)
    else:
        member = f"{mid}_context.npz"
        blob = z.read(member)
        require(hashlib.sha256(blob).hexdigest() == pins[member], f"Context digest differs: {member}")
        with np.load(io.BytesIO(blob), allow_pickle=False) as context:
            require(len(context["frame"]) == meta["frames"], f"Context tracking count differs: {mid}")
            i = context["interruption_gap"]
            interruption = set(zip(context["period"][i].tolist(), context["frame"][i].tolist()))
        t = source(site / "data", meta["actions"])
        for i, row in enumerate(t["phases"]):
            team = int(row["team_in_possession_id"])
            require(team in {meta["home_id"], meta["away_id"]}, "Provider phase team mismatch")
            phases[int(row["period"])].append((int(row["frame_start"]), int(row["frame_end"]),
                                                int(team == meta["home_id"]), row["team_out_of_possession_phase_type"], i))
        examples = []
    for arr in phases.values():
        arr.sort()
    starts = {p: [v[0] for v in arr] for p, arr in phases.items()}

    def phase_at(p, f):
        arr = phases[p]
        i = bisect.bisect_right(starts[p], f) - 1
        return arr[i] if i >= 0 and f < arr[i][1] and (i == 0 or f >= arr[i - 1][1]) else None

    def scope(p, f, team):
        a, b = phase_at(p, f), phase_at(p, f - 1)
        return PHASES[a[3]] if a and a == b and a[2] == team and a[3] in PHASES and (
            p, f) not in interruption and (p, f - 1) not in interruption else "Unallocated phase"

    return scope, examples


def accumulate(target, row, before, phase):
    for pid, (app, epp), (papp, pepp) in zip(row["players"], row["instant"], before["instant"]):
        app_value = .05 * (app + papp)
        epp_value = .05 * (epp + pepp)
        for scope in ("All phases", phase):
            values = target[(str(pid), scope)]
            values[0] += app_value
            values[1] += epp_value
            values[2] += 1


def compare_population(computed, archived, index, meta):
    expected = {(r["player_id"], r["phase"]): r for r in archived}
    require(len(expected) == len(archived) and computed.keys() == expected.keys(), "Archived population identity differs")
    max_error = 0.
    for key, (app, epp, ticks) in computed.items():
        row = expected[key]
        identity = meta["players"][key[0]]
        require(row["player"] == identity["name"] and row["team_id"] == identity["team"] and
                row["role"] == identity["role"] and row["exposure"] > 0 and row["complete"] == index,
                f"Identity, role, team or coverage mismatch: {row}")
        max_error = max(max_error, abs(app - row["app"]), abs(epp - row["epp"]),
                        abs(app - epp - row["sae"]), abs(ticks / 10 - row["exposure"]))
    require(max_error <= INTEGRATED, f"Phase integrated difference: {max_error}")
    return max_error


def verify(root, supplement):
    site = root / "site"
    data = site / "data"
    dashboard = data / "dashboard_r21b.json.gz"
    payload = json.loads(gzip.decompress(dashboard.read_bytes()))
    native, matched = read_json(data / "analytics.json"), read_json(data / "matched_analytics.json")
    require(payload["native"] == native["rows"] and payload["matched"] == matched["rows"], "Dashboard rows differ from qualified data")
    require([{k: v for k, v in row.items() if k != "matched"} for row in payload["sequences"]] == native["sequences"],
            "Dashboard tactical sequences differ from qualified data")
    published = read_json(data / "totals.json")
    index = read_json(data / "index.json")["matches"]
    require(set(index) == set(MATCHES) == set(payload["matches"]), "Unexpected match population")
    report = {}
    explanation_count = 0
    with zipfile.ZipFile(supplement) as z:
        pins = json.loads(z.read("SHA256.json"))
        for mid in MATCHES:
            m, reg_index = payload["matches"][mid], index[mid]
            scope, original_examples = frozen_context(z, pins, site, mid, m)
            regs = {b: {} for b in FRAMEWORKS}
            accum = {kind: {b: defaultdict(lambda: [0., 0., 0]) for b in FRAMEWORKS} for kind in ("native", "matched")}
            all_frames, all_edges = Counter(), Counter()
            pair_edges = 0
            for channel, pair in reg_index["channels"].items():
                by_basis = {}
                for b in FRAMEWORKS:
                    info = pair[b]
                    by_basis[b] = source(data, info) if info["status"] == "available" else {}
                    require(len(by_basis[b]) == info["frames"], f"Frame support mismatch: {mid} {channel} {b}")
                    regs[b][channel] = by_basis[b]
                for b, reg in by_basis.items():
                    all_frames[b] += len(reg)
                    require(sum(r["edge"] for r in reg.values()) == pair[b]["edges"], "Certified incoming edge count differs")
                    for key, row in reg.items():
                        if not row["edge"]:
                            continue
                        p, f = map(int, key.split("|"))
                        before = reg[f"{p}|{f-1}"]
                        require(row["team"] == before["team"] and row["channel"] == before["channel"] == channel and
                                row["players"] == before["players"], f"Frozen incoming edge crossed context: {mid} {key}")
                        phase = scope(p, f, row["team"])
                        accumulate(accum["native"][b], row, before, phase)
                        all_edges[b] += 1
                        if b == "danger":
                            other, prior = by_basis["mechanical"][key], by_basis["mechanical"][f"{p}|{f-1}"]
                            require(other["edge"] and other["team"] == prior["team"] == row["team"] and
                                    other["players"] == prior["players"] == row["players"], "Matched support differs")
                            accumulate(accum["matched"]["mechanical"], other, prior, phase)
                            accumulate(accum["matched"]["danger"], row, before, phase)
                            pair_edges += 1
            maxima = {}
            for name, loaded in (("native", native), ("matched", matched)):
                for b in FRAMEWORKS:
                    rows = [r for r in loaded["rows"] if r["match"] == mid and r["framework"] == b]
                    complete = reg_index["complete"][b if name == "native" else "danger"]
                    maxima[name + "_" + b] = compare_population(accum[name][b], rows, complete, m)
            maxima["published_totals"] = 0.
            for row in published:
                if row["match"] != mid:
                    continue
                app, epp, ticks = accum["native"][row["framework"]][row["player_id"], "All phases"]
                expected = [float(row[k]) for k in ("app_pp_seconds", "epp_pp_seconds", "sae_pp_seconds", "exposure_seconds")]
                maxima["published_totals"] = max(maxima["published_totals"],
                    *(abs(x - y) for x, y in zip((app, epp, app - epp, ticks / 10), expected)))
            require(maxima["published_totals"] <= INTEGRATED, f"Published totals differ: {mid}")
            maxima["canonical_dashboard"] = 0.
            for row in payload["reference"] if mid == MATCHES[0] else ():
                app, epp, ticks = accum["native"][row["framework"]][row["player_id"], row["phase"]]
                expected = [row[k] for k in ("actual_pp_seconds", "expected_pp_seconds", "sae_pp_seconds", "exposure_seconds")]
                maxima["canonical_dashboard"] = max(maxima["canonical_dashboard"],
                    *(abs(x - y) for x, y in zip((app, epp, app - epp, ticks / 10), expected)))
            require(maxima["canonical_dashboard"] <= INTEGRATED, "Original dashboard reconciliation exceeds tolerance")
            main_track = data / m["tracking"]
            require(digest(main_track) == m["sha256"], "Replay tracking SHA mismatch")
            raw = gzip.decompress(main_track.read_bytes())
            n = m["frames"]
            frames = set(zip(struct.unpack_from(f"<{n}h", raw, n*4), struct.unpack_from(f"<{n}i", raw)))
            require(len(frames) == n, "Duplicated replay tracking key")
            count, maximum = 0, 0.
            for s in payload["sequences"]:
                if s["match"] != mid:
                    continue
                p, start, stop, pid = s["period"], s["start"], s["end"], int(s["player_id"])
                require((p, start) in frames and (p, stop) in frames, f"Tactical replay tracking key differs: {s}")
                native_reg, shared = regs[s["framework"]][s["channel"]], regs["danger"][s["channel"]]
                app = epp = 0.
                aligned = True
                signs = Counter()
                for f in range(start + 1, stop + 1):
                    row, before = native_reg[f"{p}|{f}"], native_reg[f"{p}|{f-1}"]
                    require(row["edge"] and s["phase"] == scope(p, f, row["team"]), "Tactical context or eligibility differs")
                    v = row["players"].index(pid)
                    a = .05 * (row["instant"][v][0] + before["instant"][v][0])
                    e = .05 * (row["instant"][v][1] + before["instant"][v][1])
                    app += a
                    epp += e
                    signs[(a > e) - (a < e)] += 1
                    aligned &= bool(shared.get(f"{p}|{f}", {}).get("edge"))
                error = max(abs(app - s["app"]), abs(epp - s["epp"]), abs(app - epp - s["sae"]),
                            abs(signs[1 if s["sae"] > 0 else -1] / (stop - start) - s["consistency"]))
                require(error <= INTEGRATED, f"Tactical replay integrated measurements differ: {s}")
                count += 1
                maximum = max(maximum, error)
                s["matched"] = aligned
            for s in original_examples:
                p, f = s["period"], s["frame"]
                reg = regs["mechanical"]["historical"].get(f"{p}|{f}")
                require((p, f) in frames and reg and set(s["players"]) <= set(reg["players"]),
                        "Original diagnostic sample does not match the qualified frame roster")
            if original_examples:
                payload["explanations"][mid] = original_examples
            entry = data / f"explain_{mid}.json"
            instant_error = 0.
            if entry.is_file():
                for sample in read_json(entry):
                    key = f"{sample['period']}|{sample['frame']}"
                    directions = [("mechanical", "mechanical", 0), ("danger", "danger", 0), ("danger", "expected", 1)]
                    for b, field, column in directions:
                        row = regs[b]["spatial"][key]
                        require(row["team"] == sample["team"] and row["players"] == sample["players"], "Diagnostic roster differs")
                        instant_error = max(instant_error, *(abs(a - b[column]) for a, b in zip(sample[field], row["instant"])))
                    explanation_count += 1
            require(instant_error <= INSTANT, "Instantaneous explanation differs from qualified PP")
            report[mid] = dict(native_frames=dict(all_frames), native_edges=dict(all_edges), shared_edges=pair_edges,
                               integrated_error=maxima, explanation_instantaneous_error_pp=instant_error,
                               sequences=count, sequence_integrated_error=maximum, original_examples=len(original_examples))
            print(mid, report[mid], flush=True)
    require(sum(v["shared_edges"] for v in report.values()) == 318568, "R4 matched edge census differs")
    require(sum(v["sequences"] for v in report.values()) == len(native["sequences"]) == 1778,
            "R4 tactical replay census differs")
    appearances = {(r["player_id"], r["match"]) for r in native["rows"]}
    players = Counter(player for player, _ in appearances)
    receipt = dict(native_rows=len(native["rows"]), matched_rows=len(matched["rows"]), appearances=len(appearances),
                   distinct_players=len(players), repeat_players=sum(n > 1 for n in players.values()),
                   explanation_samples=explanation_count, context_archive_sha256=digest(supplement),
                   matched_sequences=sum(s["matched"] for s in payload["sequences"]), matches=report)
    write_json(root / "evidence/dashboard/scientific.json", receipt)
    temp = dashboard.with_name(".dashboard-science.new")
    temp.write_bytes(gzip.compress(json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(), mtime=0))
    temp.replace(dashboard)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("release", type=Path)
    p.add_argument("context_archive", type=Path)
    args = p.parse_args()
    verify(args.release, args.context_archive)


if __name__ == "__main__":
    main()
