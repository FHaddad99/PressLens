"""Restore the original frozen historical runtime without expanding the full R17E workspace."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


PINS = {
    "continuation": "3c35cdbfc11db0637d9dc5ab0470d32dae70edfbfb1c32d7b8fe4bf71cf960e1",
    "historical_code": "0a00f5d819f1e1a3cc0924933d0fba9ca90bcb8cbcdbd271e6364d59c5238827",
    "freeze": "18f856759895703a900932b12d7fab17e8997a5afae60047f95c632c79a5e779",
    "r5_source_provenance": "3f636ce377e55260b6cf3ad8e22b834119a7af62409576a046eba572c3a0a776",
}


def require(predicate, message):
    if not predicate:
        raise ValueError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024**2), b""):
            h.update(block)
    return h.hexdigest()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write_json(path, data):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")
    Path(stream.name).replace(path)


def prepare(continuation, historical_code, output):
    require(__debug__, "Archive codec validation requires assertions")
    for key, path in (("continuation", continuation), ("historical_code", historical_code)):
        require(digest(path) == PINS[key], f"Archive digest differs: {path}")
    require(not output.exists(), "Use a new runtime directory")
    output.parent.mkdir(parents=True, exist_ok=True)
    with (tempfile.TemporaryDirectory(prefix=".fpedq-restore-", dir=output.parent) as temp,
          zipfile.ZipFile(continuation) as parent, zipfile.ZipFile(historical_code) as code):
        work = Path(temp)
        package = work / "package"
        for item in code.infolist():
            name = item.filename
            if not item.is_dir() and (name.startswith(("science/", "tests/", "src/")) or name in {
                    "tools/run_historical.py", "tools/science_asset_pins.json", "requirements-science.txt"}):
                target = package / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(code.read(item))

        codecs = work / "codecs"
        codecs.mkdir()
        for name in ("freeze_codec.py", "fold_codec.py"):
            (codecs / name).write_bytes(parent.read("r14d_next/" + name))
        packed = work / "freeze"
        packed.mkdir()
        for name in parent.namelist():
            if name.startswith("prior/freeze_packed/") and not name.endswith("/"):
                with parent.open(name) as stream, (packed / Path(name).name).open("wb") as target:
                    shutil.copyfileobj(stream, target)
        alias = json.loads(parent.read("Freeze_Ledger_Alias.json"))
        start = alias["offset"]
        ledger = parent.read("Cumulative_Research_Ledger.md")[start:start + alias["size"]]
        require(sha(ledger) == alias["sha256"], "Frozen ledger alias differs")
        (packed / "ledger.bin").write_bytes(ledger)
        sys.path.insert(0, str(codecs))
        from freeze_codec import decode
        decoded = decode(packed)
        require(sha(decoded) == PINS["freeze"], "Restored scientific freeze differs")
        runtime = package / "runtime" / "science"
        runtime.parent.mkdir()
        (package / "science").rename(runtime)
        assets = json.loads((package / "tools/science_asset_pins.json").read_text())
        with zipfile.ZipFile(io.BytesIO(decoded)) as freeze:
            freeze_manifest = json.loads(freeze.read("MANIFEST.json"))
            for name, pin in assets.items():
                relative = name.removeprefix("r14c_work/")
                if relative.startswith("freeze/"):
                    member = relative.removeprefix("freeze/")
                    require(freeze_manifest[member] == pin, f"Freeze manifest pin differs: {member}")
                    value = freeze.read(member)
                else:
                    value = parent.read("collected/" + relative)
                require(sha(value) == pin, f"Restored model or calibration differs: {name}")
                target = runtime / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(value)
        native = runtime / "r14c_work/native"
        subprocess.run(["sh", "build_native.sh"], cwd=native, check=True)
        native_pins = {path.name: digest(path) for path in native.iterdir() if path.suffix in {".dylib", ".so"}}
        require(len(native_pins) == 4, "Expected four native kernels")
        write_json(package / "model_receipt.json", dict(archives=PINS, assets=assets, native=native_pins))
        package.rename(output)
    print(output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("continuation", type=Path)
    parser.add_argument("historical_code", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.continuation, args.historical_code, args.output)
