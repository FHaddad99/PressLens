"""Run the authenticated historical adapter in restartable batches for an authorized match."""

import argparse
from collections import defaultdict
import gzip
import importlib.util
import json
import os
from pathlib import Path
import time
import zipfile

from prepare import PINS, digest, require, sha, write_json


AUTHORIZED = {1874553, 1886347, 1996435, 2007721, 2010085}
FRAMEWORKS = {
    "mechanical": ("mechanical", "expected", "sae"),
    "danger": ("danger", "danger_expected", "danger_sae"),
}
BATCH = 256
INSTANT = 1e-10
INTEGRATED = 1e-8
REPEAT = [57602, 8734, 8673, 3861, 7876, 3435]


def import_runtime(root):
    os.environ["OPENBLAS_NUM_THREADS"] = "1"
    os.environ["OMP_NUM_THREADS"] = "1"
    code = root / "tools/run_historical.py"
    spec = importlib.util.spec_from_file_location("r61b_historical", code)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def read_provenance(path, archive, match):
    require(digest(path) == PINS["r5_source_provenance"], "R5 local provenance digest differs")
    origin = json.loads(path.read_text())
    prefix = f"matches/{match}/{match}_"
    names = [prefix + n for n in ("tracking_extrapolated.jsonl", "match.json", "dynamic_events.csv", "phases_of_play.csv")]
    pins = {}
    for row in origin["members"]:
        name = row["member"]
        if name in names:
            require(row["original"]["matches_upload"] and
                    row["original"]["sha256"] == row["uploaded_sha256"] == row["local_archive_sha256"],
                    f"Source proof does not reconcile: {name}")
            pins[name] = row["original"]["sha256"]
    require(set(pins) == set(names), "Incomplete authorized source proof")
    with zipfile.ZipFile(archive) as source:
        require(all(source.namelist().count(n) == 1 for n in names), "Duplicates or missing match source members")
    return pins


def timing(adapter, archive, match):
    import numpy as np

    p = adapter.n["period"]
    f = adapter.n["frame"]
    segment = np.r_[True, (np.diff(p) != 0) | (np.diff(f) != 1)]
    keyed = []
    with zipfile.ZipFile(archive) as z, z.open(f"matches/{match}/{match}_tracking_extrapolated.jsonl") as stream:
        for line in stream:
            row = json.loads(line)
            if row["period"] is None:
                continue
            h, m, s = map(float, row["timestamp"].split(":"))
            keyed.append((int(row["period"]), int(row["frame"]), 3600 * h + 60 * m + s))
    raw = np.asarray(keyed)
    require(np.array_equal(p, raw[:, 0]) and np.array_equal(f, raw[:, 1]), "Tracking clock keys differ")
    residual = np.abs(np.diff(raw[:, 2])[~segment[1:]] - .1)
    maximum = float(np.max(residual))
    require(maximum <= 1e-8, "Tracking timestamp interval differs from 0.1 s")
    return segment, maximum


def qualify(adapter, queue, rows, segment):
    import numpy as np

    cc = adapter.cc
    idx = np.array([r["index"] for r in rows])
    team = np.array([r["team"] for r in rows])
    players = np.array([r["player"] for r in rows], dtype=int)
    require(np.all(np.diff(idx) > 0) and np.isin(idx, queue).all(), "Rows outside certified historical candidate keys")
    period, frame = (cc[k][idx] for k in ("period", "frame"))
    require(np.array_equal(period, [r["period"] for r in rows]) and
            np.array_equal(frame, [r["frame"] for r in rows]), "Prediction frame identity differs")
    ids = {int(pid): int(t) for pid, t in zip(adapter.ids, adapter.team)}
    require(players.shape == (len(rows), 11) and
            all(len(set(ps)) == 11 and all(ids[pid] == t for pid in ps) for ps, t in zip(players, team)) and
            all(ids[int(pid)] == 1 - t for pid, t in zip(cc["actor"][idx], team)),
            "Actor or defending roster identity differs")
    ctx = cc["regenerated"][idx] == 1 - team
    order = np.argsort(players, axis=1)
    roster = np.take_along_axis(players, order, axis=1)
    continuous = ((np.diff(idx) == 1) & (np.diff(frame) == 1) & (np.diff(period) == 0) &
                  (np.diff(team) == 0) & np.all(roster[1:] == roster[:-1], axis=1) &
                  ~segment[idx[1:]] & ctx[1:] & ctx[:-1])
    report, masks, registry, totals = {}, {}, {}, {}
    for basis, fields in FRAMEWORKS.items():
        values = np.asarray([[r[k] for k in fields] for r in rows], dtype=float)
        present = np.isfinite(values).all(axis=(1, 2))
        require(np.all(present | ~np.isfinite(values).any(axis=(1, 2))), "Mixed unsupported score values")
        app, epp, sae = values[present].transpose(1, 0, 2)
        instant = float(np.max(np.abs(app - epp - sae)))
        require(instant <= INSTANT and min(app.min(), epp.min()) >= 0 and
                max(app.sum(1).max(), epp.sum(1).max()) <= 100 + INSTANT,
                f"Instantaneous arithmetic or collective bounds differ: {basis}")
        if basis == "danger":
            require(np.all(~present | ((cc["cohort"][idx] == "explicit") &
                    ~cc["pass_gap"][idx] & ~cc["interruption_gap"][idx])),
                    "Danger row violates its historical cohort")

        edges = np.r_[False, continuous & present[1:] & present[:-1]]
        masks[basis] = edges
        sorted_values = np.take_along_axis(values, order[:, None, :], axis=2)
        selected = np.flatnonzero(edges)
        areas = .05 * (sorted_values[selected] + sorted_values[selected - 1])
        closure = float(np.max(np.abs(areas[:, 0] - areas[:, 1] - areas[:, 2])))
        by_player = defaultdict(lambda: np.zeros(4))
        for i, measures in zip(selected, areas):
            for pid, scores in zip(roster[i], measures.T):
                by_player[int(pid)][:3] += scores
                by_player[int(pid)][3] += 1
        collective = areas.sum((0, 2))
        error = float(np.max(np.abs(collective - np.sum(list(by_player.values()), axis=0)[:3])))
        require(closure <= INSTANT and error <= INTEGRATED, f"Temporal arithmetic differs: {basis}")
        report[basis] = dict(finite_frames=int(present.sum()), context_consistent_frames=int((present & ctx).sum()),
                             context_inconsistent_frames=int((present & ~ctx).sum()), candidate_edges=len(selected),
                             team_seconds=len(selected) / 10, player_seconds=len(selected) * 1.1,
                             players=len(by_player), max_instantaneous_pp_error=instant,
                             max_edge_pp_seconds_error=closure, aggregate_pp_seconds_error=error,
                             app_pp_seconds=float(collective[0]), epp_pp_seconds=float(collective[1]),
                             sae_pp_seconds=float(collective[2]))
        totals[basis] = {pid: [float(a), float(e), float(s), int(t)]
                         for pid, (a, e, s, t) in sorted(by_player.items())}
        registry[basis] = {
            f"{period[i]}|{frame[i]}": dict(channel="historical", team=int(team[i]),
                players=roster[i].tolist(), instant=sorted_values[i, :2].T.tolist(), edge=bool(edges[i]))
            for i in np.flatnonzero(present & ctx)
        }
    require(np.all(~masks["danger"] | masks["mechanical"]), "Danger temporal support exceeds mechanics")
    return report, registry, totals, idx, masks


def run(args):
    match = args.match
    pins = read_provenance(args.provenance, args.source, match)
    runtime = import_runtime(args.runtime)
    import numpy as np

    started = time.monotonic()
    adapter = runtime.load_match(match, args.source, pins)
    queue = np.flatnonzero(adapter.cc["window"] & np.isfinite(adapter.cc["actor"]))
    print(f"{match} source authenticated, {len(adapter.keys)} keyed rows, {len(queue)} historical candidates", flush=True)
    output = args.output / str(match)
    output.mkdir(parents=True, exist_ok=True)
    lock = dict(match=match, source=pins, runtime=read_receipt(args.runtime), queue=sha(queue.astype("<i8").tobytes()))
    lock_path = output / "inputs.json"
    if lock_path.exists():
        require(json.loads(lock_path.read_text()) == lock, "Existing checkpoints use different frozen inputs")
    else:
        write_json(lock_path, lock)
    rows = []
    for start in range(0, min(len(queue), BATCH * args.batches) if args.batches else len(queue), BATCH):
        path = output / f"batch_{start:05}.json"
        window = queue[start:start + BATCH]
        if path.exists():
            saved = json.loads(path.read_text())
            require(saved["sha256"] == sha(json.dumps(saved["rows"], separators=(",", ":")).encode()),
                    f"Batch receipt mismatch: {path}")
            batch = saved["rows"]
        else:
            native_rows = adapter.batch("historical", window, audit=start == 0)
            batch = clean(native_rows, np)
            write_json(path, dict(rows=batch, sha256=sha(json.dumps(batch, separators=(",", ":")).encode())))
        keys = [row["index"] for row in batch]
        require(keys == sorted(set(keys)) and set(keys) <= set(window), f"Invalid historical batch keys: {path}")
        rows.extend(batch)
        if start % 2048 == 0 or start + BATCH >= len(queue):
            print(f"{match} {min(start + BATCH, len(queue))}/{len(queue)} candidates, {len(rows)} physical frames "
                  f"({time.monotonic() - started:.1f} s)", flush=True)
    if args.batches and BATCH * args.batches < len(queue):
        return
    segment, max_time = timing(adapter, args.source, match)
    frameworks, registry, totals, idx, masks = qualify(adapter, queue, rows, segment)
    census = [len(adapter.keys), len(queue), frameworks["mechanical"]["finite_frames"],
              frameworks["danger"]["finite_frames"], frameworks["mechanical"]["candidate_edges"],
              frameworks["danger"]["candidate_edges"]]
    if match == 1996435:
        require(census == REPEAT, f"Repeat-holdout census differs from the R5B4A2/A3 reports: {census}")
    for basis, values in registry.items():
        (output / f"historical_{basis}.json.gz").write_bytes(gzip.compress(
            json.dumps(values, separators=(",", ":"), allow_nan=False).encode(), mtime=0))
    write_json(output / "player_totals.json", totals)
    np.savez_compressed(output / "historical_edges.npz", index=idx, **masks)
    np.savez_compressed(output / "context.npz", **adapter.cc)
    write_json(output / "qualification.json", dict(
        match=match, source_frames=census[0], historical_candidates=census[1],
        physical_frames=len(rows), unsupported_historical_candidates=len(queue) - len(rows),
        known_possession_frames=int((adapter.cc["regenerated"] >= 0).sum()),
        tracking_frames_with_ball=int(np.isfinite(adapter.n["ball"][:, :2]).all(1).sum()),
        maximum_timing_error_s=max_time, elapsed_seconds=time.monotonic() - started,
        native_reference_checked_candidates=min(BATCH, len(queue)),
        frameworks=frameworks, repeat_report_match=census == REPEAT if match == 1996435 else None,
        withheld=["anticipatory", "spatial", "moving_ball"], framework_source=lock,
    ))
    print(json.dumps(frameworks), flush=True)


def read_receipt(root):
    return json.loads((root / "model_receipt.json").read_text())


def clean(value, np):
    if isinstance(value, np.ndarray):
        return clean(value.tolist(), np)
    if isinstance(value, np.generic):
        return clean(value.item(), np)
    if isinstance(value, float) and not np.isfinite(value):
        return None
    if isinstance(value, list):
        return [clean(x, np) for x in value]
    if isinstance(value, dict):
        return {k: clean(v, np) for k, v in value.items()}
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match", type=int, choices=sorted(AUTHORIZED))
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--provenance", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--batches", type=int, help="Stop after this many candidate batches without qualifying the partial run")
    args = parser.parse_args()
    if args.batches is not None and args.batches < 1:
        parser.error("--batches must be positive")
    run(args)
