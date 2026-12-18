"""Replay the census with the original uncontracted arithmetic on Apple Silicon."""
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import json
from pathlib import Path
import sys

import compute
from diagnose import compile_uncontracted
from restore import hash_file, need, read_json, write_json

LINKS = ("runtime", "codecs", "r65b", "source_metadata.sparse.zip")


def initialize(work, source, mid):
    native = source.receipt["native"]
    source.receipt["native"] = source.receipt["baseline_native"]
    try:
        model, runtime = ORIGINAL(work, source, mid)
    finally:
        source.receipt["native"] = native
    target = work / "native_uncontracted"
    need(all(hash_file(target / path) == pin for path, pin in native.items()), "Uncontracted binary digest differs")
    model.fast = runtime.kernel("fast", target)[0]
    model.reference = runtime.kernel("reference", target)[0]
    return model, runtime


ORIGINAL = compute.initialize


def process(work, mid):
    compute.initialize = initialize
    return compute.run_match(work, mid, (*compute.CHANNELS, "moving_ball"))


def run(baseline, workers):
    portable = baseline / "portable"
    portable.mkdir(exist_ok=True)
    receipt = portable / "inputs.json"
    if not receipt.exists():
        for relative in LINKS:
            link = portable / relative
            if not link.is_symlink():
                link.symlink_to(baseline / relative, target_is_directory=(baseline / relative).is_dir())
        data = read_json(baseline / "inputs.json")
        data["baseline_native"] = data["native"]
        native = portable / "native_uncontracted"
        native.mkdir(exist_ok=True)
        data["native"] = compile_uncontracted(baseline / "runtime/runtime/science/r14c_work/native", native)
        data["arithmetic"] = dict(flags="-O3 -std=c++17 -ffp-contract=off",
                                  implementation=hash_file(Path(__file__)),
                                  reason="Match frozen uncontracted arithmetic on Apple Silicon")
        write_json(receipt, data)
    else:
        need(read_json(receipt)["arithmetic"]["implementation"] == hash_file(Path(__file__)),
             "The portable build executable changed since the earlier checkpoint")
    failed = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(process, portable, mid): mid for mid in compute.DEVELOPMENT}
        for f in as_completed(jobs):
            try:
                f.result()
            except Exception as exc:
                mid = jobs[f]
                failed.append(mid)
                write_json(portable / "matches" / f"{mid}_blocked.json", dict(match=mid, error=repr(exc)))
                print(mid, "BLOCKED", repr(exc), flush=True)
    return failed


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--workers", type=int, default=4)
    args = p.parse_args()
    sys.exit(bool(run(args.work.resolve(), args.workers)))
