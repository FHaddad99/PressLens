"""Aggregate authenticated viewer diagnostics over the dashboard's certified intervals."""

import argparse
import base64
from collections import defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re
import zipfile

import numpy as np

from build_dashboard import MATCHES, digest, read_json, require, write_json
from verify_science import FRAMEWORKS, frozen_context, source


FIELDS = ("attacker", "lane", "closing", "reachability", "coverage", "team", "share", "expected")
CHANNELS = ("historical", "anticipatory", "spatial", "moving_ball")
FILENAME = "data/dashboard_defensive_profile.json.gz"


def ratio(numerator, denominator):
    return np.divide(numerator, denominator, out=np.full(numerator.shape, np.nan), where=denominator > 0)


def tracking(data, meta):
    path = data / meta["tracking"]
    require(digest(path) == meta["sha256"], f"Tracking digest differs: {path.name}")
    raw = gzip.decompress(path.read_bytes())
    n = meta["frames"]
    return np.frombuffer(raw, "<i4", n), np.frombuffer(raw, "<i2", n, 4 * n)


def archive_arrays(data, spec):
    path = data / spec["file"]
    require(digest(path) == spec["sha256"], f"Diagnostic digest differs: {path.name}")
    raw = gzip.decompress(path.read_bytes())
    return {key: np.frombuffer(raw, dtype, count, offset)
            for key, (offset, count, dtype) in spec["desc"].items()}


def geometry_distance(segment, player):
    start, end = segment[..., :2], segment[..., 2:4]
    direction = end - start
    lengths = (direction ** 2).sum(axis=-1)
    relative = player - start
    proportion = np.clip(np.divide((relative * direction).sum(axis=-1), lengths,
                                   out=np.zeros_like(lengths), where=lengths > 0), 0, 1)
    distance = np.linalg.norm(relative - proportion[..., None] * direction, axis=-1)
    measured = segment[..., 6]
    return np.isfinite(segment[..., 4]) & (np.abs(distance - measured) <= 1e-7)


def additional(data, mid, meta, frames, periods):
    overlay = json.loads(gzip.decompress((data / f"{mid}_viewer.json.gz").read_bytes()))
    spec = overlay["diagnostic"]
    core, archived = (archive_arrays(data, spec[k]) for k in ("core", "diagnostics"))
    require(np.array_equal(frames, core["frame"]) and np.array_equal(periods, core["period"]),
            f"Diagnostic tracking keys differ: {mid}")
    valid = archived["index"] >= 0
    valid[spec["excluded"]] = False
    j = np.flatnonzero(valid)
    require(len(j) == spec["verified_frames"], f"Diagnostic frame census differs: {mid}")
    a = archived["index"][j]
    ids = np.asarray(meta["ids"], dtype=np.int64)
    roster = archived["roster"].reshape(-1, 11)[a]
    require(np.all((roster >= 0) & (roster < len(ids))), f"Diagnostic roster out of bounds: {mid}")
    values = archived["values"].reshape(-1, 11, 13)[a]
    result = np.full((len(j), 11, 5), np.nan)

    carrier = core["carrier"][j]
    actors = np.asarray([actor if actor is not None else -1 for actor in overlay["context"]["actors"]])
    actors[overlay["passGaps"]] = -1
    actors[overlay["interruptions"]] = -1
    explicit = (carrier >= 0) & (ids[np.maximum(0, carrier)] == actors[j])
    result[explicit, :, 0] = values[explicit, :, 0]
    result[explicit, :, 2] = -values[explicit, :, 1]

    nearest, restricted = archived["lanes"].reshape(-1, 11, 2, 7)[a].transpose(2, 0, 1, 3)
    player = core["xy"].reshape(len(frames), len(ids), 2)[j[:, None], roster]
    lane = (geometry_distance(nearest, player) & geometry_distance(restricted, player) &
            np.all(nearest[..., :2] == restricted[..., :2], axis=-1))
    result[..., 1] = np.where(lane, restricted[..., 6], np.nan)

    involved, exclusive, robust, routes = (values[..., k] for k in (8, 9, 11, 12))
    counts = values[..., [8, 9, 11, 12]]
    credible = (np.all(np.isfinite(counts) & (counts == np.floor(counts)), axis=-1) &
                (exclusive >= 0) & (involved >= exclusive) & (robust >= involved) & (routes >= robust))
    result[..., 4] = ratio(involved, np.where(credible, robust, 0))
    return j, core["channel"][j] - 1, core["defteam"][j], ids[roster], result


def anchor(site, frames, periods):
    viewer = (site / "viewer/PressLens_R21B_Viewer.html").read_text(encoding="utf-8")
    payload = re.search(r'<script id="pl-full-payload" type="text/plain">([^<]+)</script>', viewer)[1]
    track = json.loads(gzip.decompress(base64.b64decode(payload)))
    raw = gzip.decompress(base64.b64decode(track["track"]))
    n = len(frames)
    require(np.array_equal(frames, np.frombuffer(raw, "<i4", n)) and
            np.array_equal(periods, np.frombuffer(raw, "|u1", n, 4 * n)), "Original diagnostic tracking keys differ")

    packed = re.search(r'diagnostics:await unzip\("([A-Za-z0-9+/=]+)"\),diagnosticMeta:', viewer)
    meta = json.JSONDecoder().raw_decode(viewer[packed.end():])[0]
    raw = gzip.decompress(base64.b64decode(packed[1]))
    require(hashlib.sha256(raw).hexdigest() == meta["sha256"], "Original diagnostic digest differs")
    arrays = {key: np.ndarray(shape, dtype, buffer=raw, offset=offset)
              for key, (offset, shape, dtype) in meta["des"].items()}
    require(tuple(meta["channels"]) == CHANNELS, "Original diagnostic channels differ")
    j, roster = arrays["index"], arrays["player"]
    result = np.full((*roster.shape, 5), np.nan)
    result[..., 0] = arrays["values"][..., 0]
    result[..., 2] = -arrays["values"][..., 1]
    reached, tested = arrays["counts"].transpose(2, 0, 1)
    require(np.all(reached <= tested), "Original reachability counts differ")
    result[..., 3] = ratio(reached, tested)

    keys = {f"{periods[k]}|{frames[k]}": i for i, k in enumerate(j)}
    lanes = json.JSONDecoder().raw_decode(viewer[viewer.index("const plLanes=") + len("const plLanes="):])[0]
    for key, by_player in lanes.items():
        i = keys[key]
        for k, pid in enumerate(roster[i]):
            if str(pid) in by_player:
                result[i, k, 1] = by_player[str(pid)]["value"]
    blockers = json.JSONDecoder().raw_decode(viewer[viewer.index("const plBlockers=new Map(") +
                                                   len("const plBlockers=new Map("):])[0]
    for p, f, players, _, involved, exclusive, robust, routes, *_ in blockers:
        i = keys[f"{p}|{f}"]
        require(set(players) == set(roster[i]) and all(0 <= e <= a <= robust <= routes
                for e, a in zip(exclusive, involved)), "Original coverage roster or counts differ")
        if robust > 0:
            by_player = dict(zip(players, involved))
            result[i, :, 4] = [by_player[pid] / robust for pid in roster[i]]
    teams = {int(pid): team for pid, team in zip(track["d"]["ids"], track["d"]["teams"])}
    team = np.asarray([teams[pid] for pid in roster[:, 0]])
    require(np.all(np.array([[teams[pid] for pid in players] for players in roster]) == team[:, None]),
            "Original diagnostic roster mixes defending teams")
    return j, arrays["channel"], team, roster, result


def diagnostic_frames(archive, n):
    j, channel, team, roster, values = archive
    require(len(np.unique(j)) == len(j) and np.all((j >= 0) & (j < n)), "Invalid diagnostic row index")
    order = np.argsort(roster, axis=1)
    ids = np.take_along_axis(roster, order, axis=1)
    values = np.take_along_axis(values, order[..., None], axis=1)
    lookup = np.full(n, -1, dtype=np.int32)
    lookup[j] = np.arange(len(j))
    return lookup, channel, team, ids, values


def integrate(mid, data, channels, scope, keys, evidence, player_ids):
    phases = {}
    lookup, diag_channel, diag_team, diag_roster, diag_values = evidence
    accum = defaultdict(lambda: np.zeros((len(player_ids), len(FIELDS), 2)))
    for channel, pair in channels.items():
        regs = {basis: source(data, info) if info["status"] == "available" else {}
                for basis, info in pair.items()}
        for basis, reg in regs.items():
            edges = [key for key, row in reg.items() if row["edge"]]
            require(len(edges) == pair[basis]["edges"], f"Certified edge census differs: {mid} {channel} {basis}")
            if not edges:
                continue
            index = []
            shared = []
            for key in edges:
                p, f = map(int, key.split("|"))
                prior = f"{p}|{f - 1}"
                row, before = reg[key], reg[prior]
                require(row["team"] == before["team"] and row["channel"] == before["channel"] == channel and
                        row["players"] == before["players"], f"Certified edge crosses context: {mid} {key}")
                phase_key = (p, f, row["team"])
                if phase_key not in phases:
                    phases[phase_key] = scope(*phase_key)
                index.append((keys[prior], keys[key], phases[phase_key], row["team"]))
                other = "danger" if basis == "mechanical" else "mechanical"
                paired = regs[other].get(key, {}).get("edge", False)
                if paired:
                    require(regs[other][key]["team"] == row["team"] and
                            regs[other][key]["players"] == row["players"], f"Matched roster differs: {mid} {key}")
                shared.append(paired)
            before, end, phase, team = map(np.asarray, zip(*index))
            before, end, team = before.astype(int), end.astype(int), team.astype(int)
            roster = np.asarray([reg[key]["players"] for key in edges])
            order = np.argsort(roster, axis=1)
            roster = np.take_along_axis(roster, order, axis=1)
            slots = np.searchsorted(player_ids, roster)
            require(np.all(player_ids[slots] == roster), f"Unknown qualified player: {mid}")

            def endpoint(track_index, row_keys):
                j = lookup[track_index]
                valid = ((j >= 0) & (diag_channel[j] == CHANNELS.index(channel)) &
                         (diag_team[j] == team) & np.all(diag_roster[j] == roster, axis=1))
                expected = np.asarray([reg[k]["instant"] for k in row_keys])[..., 1]
                expected = np.take_along_axis(expected, order, axis=1)
                collective = np.broadcast_to(expected.sum(axis=1, keepdims=True), expected.shape)
                actual = np.where(valid[:, None, None], diag_values[j], np.nan)
                return np.concatenate((actual, np.stack((collective, ratio(expected, collective), expected), axis=-1)),
                                      axis=-1)

            prior_keys = [f"{p}|{int(f)-1}" for p, f in (k.split("|") for k in edges)]
            values = (endpoint(before, prior_keys) + endpoint(end, edges)) * .5
            valid = np.isfinite(values)
            values = np.where(valid, values, 0)
            paired = np.asarray(shared, dtype=bool)
            for label in ["All phases", *sorted(set(phase))]:
                mask = np.ones(len(edges), dtype=bool) if label == "All phases" else phase == label
                for support, chosen in (("native", mask), ("matched", mask & paired)):
                    if chosen.any():
                        bucket = accum[support, basis, label]
                        np.add.at(bucket[..., 0], slots[chosen], values[chosen])
                        np.add.at(bucket[..., 1], slots[chosen], valid[chosen])
    return accum


def build(root, supplement, output):
    site = root / "site"
    data = site / "data"
    matches = read_json(data / "matches.json")
    registry = read_json(data / "index.json")["matches"]
    expected = {kind: defaultdict(dict) for kind in ("native", "matched")}
    for kind, path in (("native", "analytics.json"), ("matched", "matched_analytics.json")):
        for row in read_json(data / path)["rows"]:
            expected[kind][row["match"]][row["framework"], row["phase"], row["player_id"]] = row

    result, report = {}, {}
    with zipfile.ZipFile(supplement) as z:
        pins = json.loads(z.read("SHA256.json"))
        for mid in MATCHES:
            meta = matches[mid]
            frame, period = tracking(data, meta)
            keys = {f"{p}|{f}": i for i, (p, f) in enumerate(zip(period, frame))}
            require(len(keys) == len(frame), f"Duplicate tracking key: {mid}")
            archive = anchor(site, frame, period) if mid == MATCHES[0] else additional(data, mid, meta, frame, period)
            evidence = diagnostic_frames(archive, len(frame))
            player_ids = np.asarray(sorted(map(int, meta["ids"])))
            scope, _ = frozen_context(z, pins, site, mid, meta)
            aggregates = integrate(mid, data, registry[mid]["channels"], scope, keys, evidence, player_ids)
            maximum = 0.
            rows = {}
            seen = defaultdict(set)
            counts = {b: np.zeros(len(FIELDS), dtype=np.int64) for b in FRAMEWORKS}
            for (kind, basis, phase), bucket in sorted(aggregates.items()):
                for pid, values in zip(player_ids, bucket):
                    ticks = values[-1, 1]
                    if not ticks:
                        continue
                    key = basis, phase, str(pid)
                    row = expected[kind][mid][key]
                    require(np.all((0 <= values[:, 1]) & (values[:, 1] <= ticks)) and
                            ticks == round(row["exposure"] * 10), f"Diagnostic interval census differs: {mid} {key}")
                    maximum = max(maximum, abs(row["epp"] - values[-1, 0] / 10))
                    if kind == "native" and phase == "All phases":
                        counts[basis] += values[:, 1].astype(int)
                    seen[kind].add(key)
                    rows["|".join((kind, *key))] = [[round(float(total), 9), int(count)] for total, count in values]
            require(maximum <= 1e-8 and all(seen[k] == expected[k][mid].keys() for k in expected),
                    f"Expected PP reconciliation differs: {mid} ({maximum})")
            result[mid] = rows
            report[mid] = dict(rows=len(rows), expected_pp_seconds_error=maximum,
                               all_phase_player_edge_counts={b: dict(zip(FIELDS, counts[b].tolist())) for b in counts})
            print(mid, report[mid], flush=True)
    if output is None:
        archive = site / FILENAME
        receipt = root / "evidence/dashboard/defensive_profile.json"
    else:
        output.mkdir(parents=True, exist_ok=True)
        archive = output / Path(FILENAME).name
        receipt = output / "defensive_profile.json"
    archive.write_bytes(gzip.compress(json.dumps(dict(fields=FIELDS, matches=result), allow_nan=False,
                                                  separators=(",", ":")).encode(), mtime=0))
    write_json(receipt, dict(sha256=digest(archive), matches=report, context_archive_sha256=digest(supplement)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("context_archive", type=Path)
    parser.add_argument("output_directory", type=Path, nargs="?")
    args = parser.parse_args()
    build(args.release, args.context_archive, args.output_directory)
