"""Authenticate R6.5 inputs and restore only the scientific runtime and requested arrays."""

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

import numpy as np


PINS = {
    "approved": "4ba8f3a0719f5549f30bc4613804b2bd0357954c91373ff5550aaa1aadc94a7d",
    "continuation": "3c35cdbfc11db0637d9dc5ab0470d32dae70edfbfb1c32d7b8fe4bf71cf960e1",
    "evidence": "bc891b437c216e73e2578dccdf3c53c8f4492884426db30a39e5d5c4b4e966d8",
    "runtime": "cd821b0173103f3cd206d66b7eb7ed954350faacd421eef1b934e7bb98a8dcf6",
    "context": "3872a14a0da234138405b506978c1a8a3294893ab4cf69df3b91c2c80f175f8f",
    "anchor": "258e254f2f50a7b9c78723fdde707266007a9c47c7e0222f32f49de3d878d0e9",
}
CODECS = ("fold_codec.py", "expected_reference_codec.py", "checkpoint_codec_v2.py")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hash_file(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def atomic(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
    Path(f.name).replace(path)


def write_json(path, value):
    atomic(path, (json.dumps(value, allow_nan=False, indent=2) + "\n").encode())


def read_json(path):
    return json.loads(path.read_bytes())


def manifest(raw):
    return {n: h for h, n in (line.split("  ", 1) for line in raw.decode().splitlines() if line)}


def archive_manifest(archive):
    return manifest(archive.read("MANIFEST.sha256"))


def checked(archive, pins, member):
    raw = archive.read(member)
    digest = pins[member]
    if isinstance(digest, dict):
        digest = digest["sha256"]
    need(sha(raw) == digest, f"Member digest differs: {member}")
    return raw


def prepare(args):
    import pandas
    import scipy

    need(__debug__, "Archive validation uses assertions in frozen source")
    versions = [sys.version.split()[0], np.__version__, pandas.__version__, scipy.__version__]
    need(versions == ["3.13.5", "2.3.5", "2.2.3", "1.17.0"], f"Unexpected scientific environment: {versions}")
    for label, pin in PINS.items():
        path = getattr(args, label).resolve()
        need(hash_file(path) == pin, f"{label} archive differs from authenticated source: {path}")
    release = args.release.resolve()
    with zipfile.ZipFile(args.approved) as z:
        expected = z.read("MANIFEST.sha256")
    need(expected == (release / "MANIFEST.sha256").read_bytes(), "Installed approved release manifest differs")
    subprocess.run(["shasum", "-a", "256", "-c", "--quiet", "MANIFEST.sha256"], cwd=release, check=True)
    work = args.work.resolve()
    need(not work.exists(), "Choose a fresh private scientific work directory")
    need(not any((p / ".git").exists() for p in (work, *work.parents)), "Scientific outputs belong outside Git")
    work.mkdir()
    files = []

    def restore(archive, pins, member, path, purpose):
        raw = checked(archive, pins, member)
        atomic(path, raw)
        files.append(dict(archive=str(archive.filename), internal=member, sha256=sha(raw), local=str(path),
                          purpose=purpose, authentication="exact"))
        return raw

    package = work / "runtime"
    with zipfile.ZipFile(args.runtime) as z:
        pins = archive_manifest(z)
        for name in pins:
            if name.startswith("inputs/"):
                continue
            if name.startswith("assets/"):
                restore(z, pins, name, package / "assets" / name.removeprefix("assets/"), "Frozen model or calibration")
        raw = checked(z, pins, "repository.zip")
        with zipfile.ZipFile(io.BytesIO(raw)) as code:
            sources = archive_manifest(code)
            for name in sources:
                if name.startswith(("science/", "src/", "tests/")) or name in (
                        "tools/prepare_science.py", "tools/science_asset_pins.json", "tools/run_historical.py"):
                    restore(code, sources, name, package / name, "Original historical and physical executable")
    subprocess.run([sys.executable, "tools/prepare_science.py", str(package / "assets")], cwd=package, check=True)
    native = package / "runtime/science/r14c_work/native"
    compiled = {p.name: hash_file(p) for p in native.glob("*.dylib")}
    need(len(compiled) == 4, "Expected four native libraries")

    with zipfile.ZipFile(args.evidence) as z:
        pins = archive_manifest(z)
        need(set(pins) == set(z.namelist()) - {"MANIFEST.sha256"}, "Unexpected R65B payload boundary")
        for name in pins:
            restore(z, pins, name, work / "r65b" / name, "R65B qualified evidence and scoped reference")
    with zipfile.ZipFile(args.continuation) as z:
        pins = json.loads(z.read("SHA256.json"))
        for name in CODECS:
            restore(z, pins, "r14d_next/" + name, work / "codecs" / name, "Archived lossless array decoder")
        recipe = json.loads(checked(z, pins, "base_compact/recipe.json"))
        root = recipe["nodes"][recipe["root"]]
        member = "base_compact/objects/" + root["skeleton"]
        skeleton = checked(z, pins, member)
        need(sha(skeleton) == root["skeleton"], "Compact root skeleton differs")
        # This indexes authenticated non-tracking members without restoring large tracking payloads to disk.
        with (work / "source_metadata.sparse.zip").open("wb") as f:
            pos = 0
            for e in root["entries"]:
                f.write(skeleton[pos:pos+e["gap"]])
                pos += e["gap"]
                f.seek(e["size"], 1)
            f.write(skeleton[pos:])
        need((work / "source_metadata.sparse.zip").stat().st_size == root["size"], "Sparse directory size differs")
    inputs = {name: dict(path=str(getattr(args, name).resolve()), sha256=pin) for name, pin in PINS.items()}
    write_json(work / "inputs.json", dict(archives=inputs, release=str(release), versions=versions,
                                         native=compiled, restored=files, base_archive_sha256=recipe["root"]))
    print("Approved app, R65B, R17E, context and native runtime authenticated", flush=True)


class ArchiveInputs:
    def __init__(self, work):
        self.work = work
        self.receipt = read_json(work / "inputs.json")
        self.archives = self.receipt["archives"]
        self.cont = zipfile.ZipFile(self.archives["continuation"]["path"])
        self.pins = json.loads(self.cont.read("SHA256.json"))
        self.base = zipfile.ZipFile(work / "source_metadata.sparse.zip")
        self.recipe = json.loads(self.get("base_compact/recipe.json"))
        self.context = zipfile.ZipFile(self.archives["context"]["path"])
        self.context_pins = json.loads(self.context.read("SHA256.json"))
        self.folds = json.loads(self.get("prior/fold_packed/members.json"))
        with zipfile.ZipFile(io.BytesIO(self.get("collected/PressLens_R14M8_Fold_Collection_Kit.zip"))) as kit:
            self.fold_pins = json.loads(kit.read("collection_pins.json"))["workspace_pins"]
        self.record = {}
        sys.path.insert(0, str(work / "codecs"))

    def get(self, name):
        return checked(self.cont, self.pins, name)

    def initial(self, mid):
        self.record = {}
        pins = json.loads(self.base.read(f"{mid}/manifest.json"))
        track_sha = pins["tracking.npz"]["sha256"]
        node = self.recipe["nodes"][track_sha]
        selected = {}
        names = {"frame", "period", "xy", "ball", "present", "detected", "segment_start"}

        def object_bytes(key):
            raw = self.get("base_compact/objects/" + key)
            need(sha(raw) == key, "Tracking object differs from original content address")
            return raw

        for entry in node["entries"]:
            key = entry["name"]
            if key not in names:
                continue
            if entry["kind"] == "raw":
                raw = zlib.decompress(object_bytes(entry["object"]), -15)
            elif entry["kind"] == "dict":
                dtype = np.dtype(entry["dtype"])
                delta = np.frombuffer(object_bytes(entry["delta"]), "u1").reshape(dtype.itemsize, -1)
                delta = delta.T.copy().view(dtype).reshape(entry["shape"])
                indices = np.cumsum(delta, axis=-1, dtype=dtype)
                dictionary = np.frombuffer(object_bytes(entry["dictionary"]), "<u8")
                raw = bytes.fromhex(entry["header"]) + dictionary[indices.transpose(np.argsort(entry["perm"]))].tobytes()
            else:
                raise ValueError(f"Unexpected selected tracking codec: {key}")
            need(sha(raw) == entry["npysha"], f"Original NPY digest differs: {mid}/{key}")
            selected[key] = np.load(io.BytesIO(raw), allow_pickle=False)
        need(set(selected) == names, f"Missing authenticated tracking arrays: {mid}")
        others = {}
        for name in ("identity.json", "metadata.json", "phases_reference.csv.gz"):
            raw = self.base.read(f"{mid}/{name}")
            need(sha(raw) == pins[name]["sha256"], f"Original source digest differs: {mid}/{name}")
            others[name] = raw
        self.record.update(tracking=dict(source_archive=self.archives["continuation"]["path"],
            internal=f"{mid}/tracking.npz", archive_member_identity=track_sha,
            restored_arrays={x["name"]: x["npysha"] for x in node["entries"] if x["name"] in selected},
            local="memory", authentication="selected NPY bytes verified"),
            metadata={name: sha(raw) for name, raw in others.items()})
        return selected, others

    def fold(self, mid, key):
        from fold_codec import decode_npz

        name = f"af3b2/{mid}_{key}.npz"
        entry = self.folds["workspace/" + name]
        need(entry["status"] == "packed", f"Unrecognized archived fold codec: {name}")
        raw = decode_npz(self.get("prior/fold_packed/" + entry["file"]))
        need(sha(raw) == self.fold_pins[name], f"Fold input digest differs: {name}")
        self.record[key] = dict(internal=name, sha256=sha(raw), local="memory", authentication="exact")
        with np.load(io.BytesIO(raw), allow_pickle=False) as data:
            return dict(data)

    def context_data(self, mid):
        import pandas as pd

        if mid == 1899585:
            with zipfile.ZipFile(self.archives["anchor"]["path"]) as z:
                pins = json.loads(z.read("receipt.json"))["payloads"]
                frame_name = "source/af4b3/1899585_frames.csv.gz"
                historical = "archives/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip/AR8G7E/1899585_frames.csv.gz"
                frame = pd.read_csv(io.BytesIO(checked(z, pins, frame_name)), compression="gzip")
                hist = pd.read_csv(io.BytesIO(checked(z, pins, historical)), compression="gzip")
                need(frame[["period", "frame"]].equals(hist[["period", "frame"]]), "Anchor context join differs")
                context = {key: hist[key].to_numpy() for key in ("period", "frame", "actor", "window", "cohort",
                                                              "interruption_gap", "pass_gap")}
                context["regenerated"] = frame["phase_led_context"].to_numpy()
                folds = []
                for key in ["distribution", "geometry"]:
                    name = f"source/af3b2/{mid}_{key}.npz"
                    with np.load(io.BytesIO(checked(z, pins, name)), allow_pickle=False) as value:
                        folds.append(dict(value))
                    self.record[key] = dict(internal=name, sha256=pins[name], local="memory", authentication="exact")
                self.record["context"] = {name: pins[name] for name in (frame_name, historical)}
            return context, *folds
        name = f"{mid}_context.npz"
        payload = checked(self.context, self.context_pins, name)
        with np.load(io.BytesIO(payload), allow_pickle=False) as data:
            context = dict(data)
        self.record["context"] = dict(internal=name, sha256=sha(payload), local="memory", authentication="exact")
        return context, self.fold(mid, "distribution"), self.fold(mid, "geometry")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (*PINS, "release", "work"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(parser.parse_args())
