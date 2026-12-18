"""Check rejected frames against both original kernels with contraction disabled."""
import argparse
from collections import defaultdict
import gzip
import json
from pathlib import Path
import subprocess

import numpy as np

from compute import archived_routes, initialize, replay_frame
from restore import ArchiveInputs, hash_file, read_json, write_json


def compile_uncontracted(native, target):
    sdk = subprocess.check_output(["xcrun", "--show-sdk-path"], text=True).strip()
    sources = dict(grid_reference=("grid.cpp", "original_reach.cpp"), kernel_reference=("kernel.cpp",),
                   grid_fast=("grid_fast.cpp",), kernel_fast=("kernel_cached.cpp",))
    build = ["clang++", "-isysroot", sdk, "-O3", "-std=c++17", "-ffp-contract=off", "-dynamiclib"]
    for label, names in sources.items():
        subprocess.run([*build, *(str(native / "sources" / n) for n in names),
                        "-o", str(target / (label + ".dylib"))], check=True)
    return {path.name: hash_file(path) for path in target.glob("*.dylib")}


def observe(model, fast, reference, row, channel, k, routes):
    captured, disagreements = [], []

    def tap(*args):
        result = fast(*args)
        exact = reference(*args)
        captured.append(result)
        disagreements.append(dict(fast_routes=len(result[0]), reference_routes=len(exact[0]),
                                  geometry_equal=bool(np.array_equal(result[0][:, :5], exact[0][:, :5])),
                                  masks_equal=bool(np.array_equal(result[1], exact[1])),
                                  grid_first_mask_equal=bool(np.array_equal(exact[0][:, 5], exact[1][:, 0]))))
        return result

    model.fast, model.reference = tap, reference
    try:
        a, _, n, _, _, err, positive_app_zero = replay_frame(model, row, channel, k, False, captured, routes)
        agreed = all(o["geometry_equal"] and o["masks_equal"] and
                     (channel == "historical" or o["grid_first_mask_equal"]) for o in disagreements)
        outcome = dict(passes=agreed, routes=int(n[0]), max_app_error_pp=err, diagnostic_min=float(a.min()),
                       diagnostic_max=float(a.max()), route_counts=n.tolist(), positive_app_zero_rir=positive_app_zero)
        if not agreed:
            outcome["reason"] = "Fast/reference audit failure"
    except (ValueError, AssertionError, KeyError) as exc:
        outcome = dict(passes=False, reason=str(exc) or "Fast/reference audit failure")
        outcome["fast_routes"] = sum(len(routes) for routes, _ in captured)
    return dict(**outcome, origins=disagreements)


def main(work, result):
    by_match = defaultdict(dict)
    for receipt in sorted((work / "checkpoints").glob("*/*/qualification.json")):
        report = read_json(receipt)
        if report["rejected"]:
            by_match[report["match"]][report["channel"]] = report["rejected"]
    native = work / "runtime/runtime/science/r14c_work/native"
    portable = work / "portable/native_uncontracted"
    entries = []
    kernel_pins = {path.name: hash_file(path) for path in portable.glob("*.dylib")}
    assert kernel_pins == read_json(work / "portable/inputs.json")["native"]
    for mid, channels in by_match.items():
        source = ArchiveInputs(work)
        model, runtime = initialize(work, source, mid)
        compiled = {label: (runtime.kernel("fast", path)[0], runtime.kernel("reference", path)[0])
                    for label, path in (("baseline", native), ("contraction_disabled", portable))}
        data = Path(source.receipt["release"]) / "site/data"
        index = read_json(data / "index.json")["matches"][str(mid)]["channels"]
        for channel, rejected in channels.items():
            routes = archived_routes(source, mid, channel)
            rows = json.loads(gzip.decompress((data / index[channel]["mechanical"]["file"]).read_bytes()))
            for r in rejected:
                key = r["key"]
                k = int(model.keys.get_loc(tuple(map(int, key.split("|")))))
                outcomes = {label: observe(model, *kernel, rows[key], channel, k, routes[k])
                            for label, kernel in compiled.items()}
                entries.append(dict(match=mid, channel=channel, key=key, rejection=r["reason"], **outcomes))
                print(mid, channel, key, {b: v["passes"] for b, v in outcomes.items()}, flush=True)
    write_json(result, dict(uncontracted_kernel_sha256=kernel_pins, rejections=entries))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    main(args.work, args.out)
