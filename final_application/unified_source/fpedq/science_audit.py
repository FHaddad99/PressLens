"""Replay dispersed historical samples and reconcile native route and expectation allocation."""

import argparse
import gzip
import json
from pathlib import Path

from run_historical import AUTHORIZED, FRAMEWORKS, INSTANT, import_runtime, read_provenance
from prepare import require, write_json


def audit(args):
    runtime = import_runtime(args.runtime)
    import historical_adapter as frozen
    import numpy as np

    result = {}
    for match in sorted(AUTHORIZED):
        adapter = runtime.load_match(match, args.source, read_provenance(args.provenance, args.source, match))
        folder = args.matches / str(match)
        regs = {basis: json.loads(gzip.decompress((folder / f"historical_{basis}.json.gz").read_bytes()))
                for basis in FRAMEWORKS}
        selected = set()
        for basis in FRAMEWORKS:
            keys = list(regs[basis])
            selected.update(keys[i] for i in np.linspace(0, len(keys) - 1, 24, dtype=int))
        captured = {}

        def spy(fn, key):
            def capture(*args, **kwargs):
                observed = fn(*args, **kwargs)
                captured[key] = observed
                return observed
            return capture

        mechanical_predict = frozen.hi.predict_frame
        danger_predict = frozen.infer
        def predict(model, *args, **kwargs):
            observed = mechanical_predict(model, *args, **kwargs)
            key = "primary_expected" if model is frozen.hmodels["aware"] else "free_expected"
            captured[key] = observed
            return observed

        frozen.hi.predict_frame = predict
        frozen.infer = spy(danger_predict, "danger_expected")
        adapter.fast = spy(adapter.fast, "routes")
        adapter.histvalue.evaluate = spy(adapter.histvalue.evaluate, "valuation")
        maximum = dict(registry_pp=0., mechanical_app_pp=0., danger_app_pp=0., mechanical_epp_pp=0., danger_epp_pp=0.)
        counts = {basis: 0 for basis in FRAMEWORKS}
        routes = 0
        try:
            for key in sorted(selected, key=lambda v: tuple(map(int, v.split("|")))):
                captured.clear()
                p, f = map(int, key.split("|"))
                row = adapter.historical_frame(int(adapter.keys.get_loc((p, f))), audit=True)
                routes += int(row["routes"])
                for basis, (app_field, epp_field, _) in FRAMEWORKS.items():
                    reg = regs[basis].get(key)
                    if not reg:
                        continue
                    counts[basis] += 1
                    indices = [list(row["player"]).index(pid) for pid in reg["players"]]
                    delta = np.column_stack((row[app_field][indices], row[epp_field][indices])) - reg["instant"]
                    maximum["registry_pp"] = max(maximum["registry_pp"], float(np.max(np.abs(delta))))
                _, scenario_masks = captured["routes"]
                robust = (scenario_masks > 0).all(1)
                mechanical_pp = 100 * int(robust.sum()) / len(robust)
                maximum["mechanical_app_pp"] = max(maximum["mechanical_app_pp"],
                                                    abs(float(row["mechanical"].sum()) - mechanical_pp))
                if key in regs["mechanical"]:
                    aware = captured["primary_expected"]
                    primary = min(100., sum(aware["raw_expected_pp"]))
                    maximum["mechanical_epp_pp"] = max(maximum["mechanical_epp_pp"], abs(float(row["expected"].sum()) - primary))
                if key in regs["danger"]:
                    values, supported = captured["valuation"]
                    weight = np.maximum(0, values) * supported
                    collective = 100 * float(weight[robust].sum()) / float(weight.sum())
                    expected_team = float(captured["danger_expected"][1][0])
                    maximum["danger_app_pp"] = max(maximum["danger_app_pp"], abs(float(row["danger"].sum()) - collective))
                    maximum["danger_epp_pp"] = max(maximum["danger_epp_pp"],
                                                  abs(float(row["danger_expected"].sum()) - expected_team))
        finally:
            frozen.hi.predict_frame = mechanical_predict
            frozen.infer = danger_predict
        require(max(maximum.values()) <= INSTANT, f"Historical conservation or parity failed: {match} {maximum}")
        result[str(match)] = dict(distributed_frame_samples=len(selected), framework_samples=counts,
                                  native_routes=routes, maximum_errors=maximum)
        print(match, result[str(match)], flush=True)
    write_json(args.output, result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime", "source", "provenance", "matches", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    audit(parser.parse_args())
