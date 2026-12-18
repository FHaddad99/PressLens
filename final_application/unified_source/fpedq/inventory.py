"""Reconcile the provider catalogue with the finalized registry and frozen fitting declarations."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from run_historical import AUTHORIZED
from prepare import PINS, digest, require, write_json


SPECIAL = {
    1927964: dict(role="withheld", prior="DG105–DG109 development prototype and transfer research",
                  decision="Excluded from pristine evaluation and this frozen deployment scope."),
    1925299: dict(role="withheld", prior="Originally protected; later B9A/B9C/B10A scoped pose development",
                  decision="The scoped research authorization does not establish approval for this inference."),
    1996435: dict(role="repeat", prior="Previously inspected evaluation match, repeat scope only",
                  decision="R5B4A2/A3 scope kept separate."),
}


def inventory(args):
    catalogue = args.provider / "data/matches.json"
    content = catalogue.read_bytes()
    git = lambda *cmd: subprocess.check_output(["git", "-C", str(args.provider), *cmd])
    require(content == git("show", "HEAD:data/matches.json"), "Local catalogue differs from source repository")
    matches = json.loads(content)
    old = json.loads((args.app / "site/data/matches.json").read_text())
    dev = set(map(int, old))
    require(len(dev) == 13 and len(matches) == 20 and {r["id"] for r in matches} == dev | AUTHORIZED | set(SPECIAL),
            "Unexpected provider or development population")
    runtime = args.runtime / "runtime/science/r14c_work"
    declare = {}
    receipt = json.loads((args.runtime / "model_receipt.json").read_text())
    require(receipt["archives"] == PINS, "Unexpected freeze receipt")
    for path, pin in receipt["assets"].items():
        require(digest(args.runtime / "runtime/science" / path) == pin, f"Freeze asset digest differs: {path}")
    for branch in ("aware", "free"):
        declare[f"historical_EPP_{branch}"] = json.loads(
            (runtime / f"freeze/historical/{branch}/model.json").read_text())["training_ids"]
    declare["mechanical_EPP"] = json.loads((runtime / "freeze/mechanical/models.json").read_text())["training_matches"]
    for key, model in json.loads((runtime / "freeze/danger/models.json").read_text())["channels"].items():
        declare[f"danger_EPP_{key}"] = model["training_matches"]
    with zipfile.ZipFile(runtime / "PressLens_AR8G7ZC_Deployment_Calibration_Delta.zip") as z:
        declare["physical_calibration"] = json.loads(z.read("AR8G7ZC/deployment_physics.json"))["train_matches"]
    require(all(set(map(int, ids)) <= dev for ids in declare.values()), "Frozen membership differs")
    require(digest(args.provenance) == PINS["r5_source_provenance"], "R5 source provenance differs")
    proofs = json.loads(args.provenance.read_text())["members"]
    tree = {}
    for record in git("ls-tree", "-rz", "HEAD", "data/matches").split(b"\0"):
        if record:
            metadata, name = record.split(b"\t", 1)
            tree[name.decode()] = metadata.split()[-1].decode()
    result = []
    for row in sorted(matches, key=lambda row: row["id"]):
        mid = row["id"]
        if mid in SPECIAL:
            scope = SPECIAL[mid]
        elif mid in dev:
            scope = dict(role="development", prior="Finalized 13-match app and declared frozen training population")
        else:
            scope = dict(role="evaluation", prior="Prior P1–P3 observations, fitting- and calibration-excluded")
        entry = dict(**row, **scope, frozen_memberships=[group for group, ids in declare.items() if mid in map(int, ids)])
        entry["source_members"] = {
            proof["member"]: proof["original"]["sha256"] for proof in proofs
            if proof["member"].startswith(f"matches/{mid}/") and proof["original"]["matches_upload"]
        } if mid in AUTHORIZED else {}
        entry["provider_files"] = {}
        for kind in ("tracking_extrapolated.jsonl", "match.json", "dynamic_events.csv", "phases_of_play.csv"):
            relative = f"data/matches/{mid}/{mid}_{kind}"
            path = args.provider / relative
            entry["provider_files"][kind] = dict(path=relative, git_blob=tree.get(relative),
                                                  local_bytes=path.stat().st_size if path.is_file() else None)
        if mid in AUTHORIZED:
            require(len(entry["source_members"]) == 4, f"Authorized match provenance incomplete: {mid}")
        result.append(entry)
    write_json(args.output, dict(catalogue_sha256=hashlib.sha256(content).hexdigest(),
        catalogue_checkout=git("rev-parse", "HEAD").decode().strip(),
        rollback_manifest_sha256=digest(args.app / "MANIFEST.sha256"),
        frozen_declared_memberships=declare, entries=result))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("app", "provider", "runtime", "provenance", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    inventory(parser.parse_args())
