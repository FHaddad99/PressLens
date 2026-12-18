"""Replay qualified development observations and checkpoint the additive RIR diagnostic."""

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import gzip
import hashlib
import importlib.util
import io
import json
import lzma
import os
from pathlib import Path
import struct
import sys
import zlib

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"

import numpy as np
import pandas as pd

from restore import ArchiveInputs, atomic, hash_file, need, read_json, sha, write_json


DEVELOPMENT = (1899585, 1953632, 1959846, 1986691, 1996436, 2006229, 2006363,
               2007448, 2011166, 2013725, 2015213, 2016236, 2017461)
CHANNELS = ("historical", "anticipatory", "spatial")
TOLERANCE = 1e-10
BITS = 1 << np.arange(11)
BATCH = 512


def packed_columns(payload, selected):
    """Read only independently encoded numerical fields of a pinned checkpoint."""
    magic = b"PLREF3\0"
    if payload.startswith(magic):
        size, = struct.unpack_from("<I", payload, len(magic))
        start = len(magic) + 4
        envelope = json.loads(payload[start:start + size])
        reference_fields = set(map(int, envelope["refs"]))
        payload = payload[start + size:]
    else:
        reference_fields = set()
    size, = struct.unpack_from("<I", payload)
    meta = json.loads(payload[4:4 + size])
    cursor = 4 + size + meta["skeleton_size"]
    arrays = {}
    for i, column in enumerate(meta["entries"]):
        name = column["name"]
        part = payload[cursor:cursor + column["size"]]
        cursor += column["size"]
        if name not in selected:
            continue
        need(i not in reference_fields, f"{name} depends on a model output")
        if column["kind"] == "raw":
            arrays[name] = np.load(io.BytesIO(zlib.decompress(part, -15)), allow_pickle=False)
        elif column["kind"] == "shuffle":
            body = np.frombuffer(zlib.decompress(part), "u1").reshape(column["itemsize"], -1).T.copy()
            data = bytes.fromhex(column["header"]) + body.tobytes()
            arrays[name] = np.load(io.BytesIO(data), allow_pickle=False)
        elif column["kind"] == "delta_lzma":
            shape = column["shape"]
            body = np.frombuffer(lzma.decompress(part), "u1").reshape(8, -1).T.copy().view("<u8")
            arrays[name] = np.cumsum(body.reshape(shape[1], shape[0]), axis=1, dtype=np.uint64).T.copy().view("<f8")
        else:
            raise ValueError(f"Unexpected numerical column codec: {column['kind']}")
    need(cursor == len(payload) and selected <= arrays.keys(), "Physical reference checkpoint lacks a requested field")
    return arrays


def archived_routes(source, mid, channel):
    if mid == 1899585:
        records = json.loads(source.get("r15a/first_codec_manifest.json"))
        names = ["r15a/packed_first/" + Path(e["name"]).stem + ".packed"
                 for e in records if e["name"].startswith(channel + "_")]
    else:
        folder = "r14d" if mid in (1953632, 1959846) else "r14d_next"
        prefix = f"{folder}/population_{mid}/{channel}_"
        names = sorted(n for n in source.pins if n.startswith(prefix) and n.endswith(".packed"))
    need(bool(names), f"No authenticated route census for {mid} {channel}")
    counts = {}
    for name in names:
        payload = source.get(name)
        try:
            data = packed_columns(payload, {"index", "routes"})
        except ValueError:
            # Empty archived checkpoint frames can carry only the index column.
            data = packed_columns(payload, {"index"})
            need(len(data["index"]) == 0, f"Supported cells lack archived route counts: {name}")
            continue
        for i, n in zip(data["index"], data["routes"]):
            need(int(i) not in counts, f"Duplicate archived route count: {mid} {channel} {i}")
            counts[int(i)] = int(n)
    source.record.setdefault("route_census", {})[channel] = {name: source.pins[name] for name in names}
    return counts


def frozen_runtime(work, native_pins):
    root = work / "runtime"
    native = root / "runtime/science/r14c_work/native"
    need(all(hash_file(native / name) == h for name, h in native_pins.items()), "Native runtime digest differs")
    spec = importlib.util.spec_from_file_location("original_historical_runtime", root / "tools/run_historical.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def initialize(work, source, mid):
    runtime = frozen_runtime(work, source.receipt["native"])
    n, metadata = source.initial(mid)
    cc, d, g = source.context_data(mid)
    need(np.array_equal(cc["period"], n["period"]) and np.array_equal(cc["frame"], n["frame"]),
         "Certified context source keys differ")
    ident, meta = (json.loads(metadata[name]) for name in ("identity.json", "metadata.json"))
    phases = pd.read_csv(io.BytesIO(metadata["phases_reference.csv.gz"]), compression="gzip", low_memory=False)
    model = runtime.Population.__new__(runtime.Population)
    runtime.HistoricalOnly.__init__(model, mid, n, ident, meta, cc, phases)
    model.d, model.g = d, g
    if "loc" not in model.g:
        model.g["loc"] = model.g["location"]
    need(np.array_equal(model.ids, d["ids"]) and np.array_equal(model.ids, g["ids"]) and
         len(g["loc"]) == len(d["frame"]) and
         all(key not in g or np.array_equal(d[key], g[key]) for key in ("period", "frame")),
         "Archived origin identities or keys differ")
    model.dist = pd.MultiIndex.from_arrays([d["period"], d["frame"]])
    need(model.dist.is_unique, "Archived origins share source keys")
    return model, runtime


def measures(cap, arrays=None):
    origins = [(route, mask) for route, mask in cap if len(route)]
    need(bool(origins), "No eligible constructed trajectories")
    weights = [1.] if arrays is None else [x[1] for x in arrays]
    need(len(weights) == len(origins) and np.isfinite(weights).all() and min(weights) > 0, "Qualified origin weights differ")
    restricted, individuals, collective = [], [], []
    counts = np.zeros(4, dtype=np.int64)
    for number, (routes, masks) in enumerate(origins):
        need(masks.shape == (len(routes), 4) and ((0 <= masks) & (masks < 2048)).all(), "Invalid physical model bitmasks")
        union = np.where((masks > 0).all(1), np.bitwise_or.reduce(masks, axis=1), 0)
        inter = np.bitwise_and.reduce(masks, axis=1)
        if arrays is not None:
            need(np.array_equal(union, arrays[number][3]), "Frozen collective route masks differ")
        hit = (inter[:, None] & BITS) != 0
        involvement = (union[:, None] & BITS) != 0
        need(np.all(~hit | involvement), "Individual reach exceeds collective involvement")
        individuals.append(hit.mean(axis=0))
        collective.append(involvement.mean(axis=0))
        restricted.append(union)
        counts += [len(routes), int((union > 0).sum()), int((inter > 0).sum()),
                   int(((union > 0) & (inter == 0)).sum())]
    rates = 100 * np.average(individuals, axis=0, weights=weights)
    involvement = 100 * np.average(collective, axis=0, weights=weights)
    need(np.all((rates >= 0) & (rates <= 100) & (rates <= involvement + 1e-12)), "RIR numerical bounds differ")
    return rates, involvement, restricted, np.asarray(weights), counts


def replay_frame(model, row, channel, k, sampled, cap, archived_count):
    cap.clear()
    if channel == "historical":
        need(model.cc["window"][k] and np.isfinite(model.cc["actor"][k]), "historical_actor_outside_frozen_support")
        state = model.historical_frame(k, audit=sampled)
        need(state is not None, "historical_physics_unavailable")
        ids, expected, team, arrays, origin_total = (state["player"], state["mechanical"], state["team"], None, 1.)
    else:
        need(model.ctx_team[k] == 1 - row["team"], "possession_context_mismatch")
        state = model.expanded_frame(k, channel, audit=sampled)
        need(state is not None, "expanded_physics_unavailable")
        arrays, ids, expected, _, team, origin_total = state
    need(team == row["team"] and len(ids) == len(set(ids)) == 11 and
         set(ids) == set(row["players"]), "defending_roster_or_team_mismatch")
    rates, collective, union, weights, counts = measures(cap, arrays)
    need(int(counts[0]) == archived_count, f"archived_route_count_mismatch: {counts[0]} vs {archived_count}")
    reconstructed = 100 * sum(w * model.alloc[mask].mean(axis=0) for w, mask in zip(weights, union)) / sum(weights)
    order = pd.Index(ids).get_indexer(row["players"])
    frozen = np.array(row["instant"])[:, 0]
    error = max(float(np.max(np.abs(expected[order] - frozen))), float(np.max(np.abs(reconstructed[order] - frozen))))
    need(error <= TOLERANCE, f"mechanical_app_parity: {error:.16g}")
    return (rates[order], collective[order], counts, sum(weights), origin_total, error,
            int(((rates[order] == 0) & (frozen > 0)).sum()))


def channel_replay(work, source, model, mid, channel, info, cap):
    src = Path(source.receipt["release"]) / "site/data" / info["file"]
    need(hash_file(src) == info["sha256"], f"Approved registry digest differs: {src}")
    registry = json.loads(gzip.decompress(src.read_bytes()))
    candidates = sorted(registry, key=lambda key: tuple(map(int, key.split("|"))))
    need(len(candidates) == info["frames"], "Approved frame census differs")
    archived = archived_routes(source, mid, channel)
    out = work / "checkpoints" / str(mid) / channel
    out.mkdir(parents=True, exist_ok=True)
    identity = dict(match=mid, channel=channel, registry=info["sha256"], kernel=source.receipt["native"],
                    implementation=hash_file(Path(__file__)), restore=hash_file(Path(__file__).with_name("restore.py")))
    pin_path = out / "inputs.json"
    if pin_path.exists():
        need(read_json(pin_path) == identity, "Checkpoint belongs to another executable or registry")
    else:
        write_json(pin_path, identity)
    audit = set(range(len(candidates))) if channel == "historical" else set(np.linspace(0, len(candidates)-1, 128, dtype=int))
    total = np.zeros(4, dtype=np.int64)
    accepted = tests = zeros = 0
    maximum = 0.
    failures = []
    for start in range(0, len(candidates), BATCH):
        batch = candidates[start:start+BATCH]
        data_path = out / f"{start:06d}.npz"
        receipt_path = out / f"{start:06d}.json"
        if receipt_path.exists():
            receipt = read_json(receipt_path)
            need(hash_file(data_path) == receipt["sha256"], f"Checkpoint digest differs: {data_path}")
        else:
            qualified, rejected = [], []
            routes = np.zeros(4, dtype=np.int64)
            reference = positive_zero = 0
            error_max = 0.
            for j, key in enumerate(batch, start):
                p, f = map(int, key.split("|"))
                row = registry[key]
                try:
                    k = int(model.keys.get_loc((p, f)))
                    need(k in archived, "approved_key_without_archived_route_census")
                    rate, collective, count, weight, prior, error, zero = replay_frame(
                        model, row, channel, k, j in audit, cap, archived[k])
                except (AssertionError, KeyError, ValueError) as exc:
                    rejected.append(dict(key=key, reason=str(exc) or "fast_reference_or_frozen_mask_disagreement"))
                    continue
                qualified.append((j, rate, collective, int(count[0]), weight, prior))
                routes += count
                error_max = max(error_max, error)
                positive_zero += zero
                reference += int(j in audit)
            data = io.BytesIO()
            cols = list(zip(*qualified))
            arrays = dict(zip(("positions", "rate", "collective", "routes", "retained_prior", "candidate_prior"),
                              map(np.asarray, cols))) if cols else dict(positions=np.empty(0, dtype=int))
            np.savez_compressed(data, **arrays)
            atomic(data_path, data.getvalue())
            receipt = dict(sha256=sha(data.getvalue()), matched=len(qualified), rejected=rejected,
                           counts=routes.tolist(), audit=reference, max_app_error=error_max, positive_app_zero_rir=positive_zero)
            write_json(receipt_path, receipt)
        total += receipt["counts"]
        accepted += receipt["matched"]
        tests += receipt["audit"]
        zeros += receipt["positive_app_zero_rir"]
        failures.extend(receipt["rejected"])
        maximum = max(maximum, receipt["max_app_error"])
        if start % 4096 == 0:
            print(mid, channel, start + len(batch), "/", len(candidates), "rejected", len(failures), flush=True)
    need(accepted + len(failures) == len(candidates), "Candidate accounting differs")
    summary = dict(match=mid, channel=channel, status="qualified_with_rejections" if failures else "qualified",
                   candidate_frames=len(candidates), qualified_frames=accepted, player_frames=11*accepted,
                   rejected_frames=len(failures), constructed_trajectories=int(total[0]), collectively_robust=int(total[1]),
                   individually_robust_present=int(total[2]), collectively_robust_without_individual=int(total[3]),
                   positive_app_zero_rir=zeros, max_app_error_pp=maximum, reference_mask_frames=tests,
                   rejected=failures, source_registry_sha256=info["sha256"])
    write_json(out / "qualification.json", summary)
    print(mid, channel, {k: v for k, v in summary.items() if k != "rejected"}, flush=True)
    return summary


def run_match(work, mid, channels):
    source = ArchiveInputs(work)
    model, _ = initialize(work, source, mid)
    cap = []
    native = model.fast

    def tap(*args):
        result = native(*args)
        cap.append(result)
        return result

    model.fast = tap
    index = read_json(Path(source.receipt["release"]) / "site/data/index.json")["matches"][str(mid)]
    result = {}
    for channel in channels:
        info = index["channels"].get(channel, {}).get("mechanical", {})
        if info.get("status") != "available":
            result[channel] = dict(status="unavailable", reason="No approved mechanical source population")
            continue
        if channel == "moving_ball":
            need(info.get("role") == "comparator", "Moving-ball scope is not an explicitly separate comparator")
        result[channel] = channel_replay(work, source, model, mid, channel, info, cap)
    write_json(work / "matches" / f"{mid}.json", dict(match=mid, channels=result, inputs=source.record))
    return mid


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--match", type=int, choices=DEVELOPMENT, nargs="+", default=DEVELOPMENT)
    parser.add_argument("--channels", nargs="+", choices=(*CHANNELS, "moving_ball"), default=CHANNELS)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        jobs = {pool.submit(run_match, args.work, mid, args.channels): mid for mid in args.match}
        failed = []
        for f in as_completed(jobs):
            try:
                f.result()
            except Exception as exc:
                mid = jobs[f]
                failed.append(mid)
                write_json(args.work / "matches" / f"{mid}_blocked.json", dict(match=mid, error=repr(exc)))
                print(mid, "BLOCKED", repr(exc), flush=True)
    sys.exit(bool(failed))
