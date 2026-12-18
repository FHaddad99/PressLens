"""Retry remaining portable failures using the frozen x86-64 arithmetic."""
import argparse
import gzip
import json
from pathlib import Path
import struct
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from compute import archived_routes, initialize, replay_frame
from restore import ArchiveInputs, hash_file, need, read_json, write_json

SOURCE = Path(__file__).with_name("x86_probe.cpp")


def compile_pair(native, target):
    bits = {"fast": ["grid_fast.cpp", "kernel_cached.cpp"],
            "reference": ["grid.cpp", "original_reach.cpp", "kernel.cpp"]}
    for mode, files in bits.items():
        subprocess.run(["clang++", "-arch", "x86_64", "-O3", "-std=c++17", "-ffp-contract=off",
                        str(SOURCE), *(str(native / f) for f in files), "-o", str(target / mode)], check=True)


def wrap(path):
    def run(rec, dp, dv, o, bounds, q, pr, params, radius, prof):
        args = tuple(np.asarray(x, dtype="<f8") for x in (rec, dp, dv, o, bounds, q, pr, params, radius, prof))
        need(tuple(a.size for a in args) == (len(rec) * 7, 22, 22, 2, 2, 9, 15, 5, 1, 156),
             "Unexpected architecture-probe input dimensions")
        payload = struct.pack("<ii", len(rec), 11) + b"".join(a.tobytes() for a in args)
        data = subprocess.check_output(["/usr/bin/arch", "-x86_64", str(path)], input=payload)
        count, = struct.unpack_from("<i", data)
        need(0 <= count <= 33 * len(rec) and len(data) == 4 + (56 + 16) * count, "Invalid native probe output")
        route = np.frombuffer(data, "<f8", count * 7, 4).reshape(count, 7)
        masks = np.frombuffer(data, "<i4", count * 4, 4 + 56 * count).reshape(count, 4)
        return route, masks

    return run


def run_frame(model, fast, reference, row, channel, k, expected):
    collected = []

    def tap(*args):
        result = fast(*args)
        collected.append(result)
        return result

    model.fast, model.reference = tap, reference
    a, b, routes, _, _, error, zeros = replay_frame(model, row, channel, k, True, collected, expected)
    return dict(rates=a.tolist(), collective=b.tolist(), route_counts=routes.tolist(),
                max_app_error_pp=error, positive_app_zero_rir=zeros, fast_reference_verified=True)


def recover(work, out):
    portable = work / "portable"
    targets = [read_json(p) for p in sorted((portable / "checkpoints").glob("*/*/qualification.json"))]
    native = work / "runtime/runtime/science/r14c_work/native"
    alternate = portable / "native_uncontracted"
    results = []
    with TemporaryDirectory(prefix="presslens-r65c-x86-") as directory:
        binaries = Path(directory)
        compile_pair(native / "sources", binaries)
        pins = {p.name: hash_file(p) for p in binaries.iterdir()}
        fast, reference = (wrap(binaries / mode) for mode in ("fast", "reference"))
        for target in targets:
            if not target["rejected"]:
                continue
            mid, channel = target["match"], target["channel"]
            source = ArchiveInputs(work)
            model, runtime = initialize(work, source, mid)
            original = [runtime.kernel(mode, alternate)[0] for mode in ("fast", "reference")]
            data = Path(source.receipt["release"]) / "site/data"
            info = read_json(data / "index.json")["matches"][str(mid)]["channels"][channel]["mechanical"]
            registry = json.loads(gzip.decompress((data / info["file"]).read_bytes()))
            census = archived_routes(source, mid, channel)
            for adverse in target["rejected"]:
                key = adverse["key"]
                p, f = map(int, key.split("|"))
                k = int(model.keys.get_loc((p, f)))
                check = dict(match=mid, channel=channel, key=key, portable_rejection=adverse["reason"],
                             source_registry_sha256=info["sha256"], matched_controls=[])
                try:
                    for neighbor in (f - 2, f - 1, f + 1, f + 2):
                        name = f"{p}|{neighbor}"
                        if name not in registry:
                            continue
                        i = int(model.keys.get_loc((p, neighbor)))
                        expected = run_frame(model, *original, registry[name], channel, i, census[i])
                        actual = run_frame(model, fast, reference, registry[name], channel, i, census[i])
                        need(expected["route_counts"] == actual["route_counts"] and
                             np.allclose(expected["rates"], actual["rates"], rtol=0, atol=1e-12) and
                             np.allclose(expected["collective"], actual["collective"], rtol=0, atol=1e-12),
                             "Architecture control differs")
                        check["matched_controls"].append(name)
                    need(bool(check["matched_controls"]), "No neighboring certified controls")
                    check.update(run_frame(model, fast, reference, registry[key], channel, k, census[k]))
                    check["status"] = "qualified"
                except (ValueError, KeyError, AssertionError) as exc:
                    check.update(status="unavailable", reason=str(exc) or "Frozen fast and reference masks disagree")
                results.append(check)
                print(mid, channel, key, check["status"], check["matched_controls"], flush=True)
    write_json(out, dict(execution="x86-64 via Rosetta, contraction disabled", source_sha256=hash_file(SOURCE),
                         executable_sha256=pins, observations=results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    recover(args.work, args.out)
