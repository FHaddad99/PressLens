"""Seal, package and restore the private additive R6.5C release."""
import argparse
from functools import partial
import gzip
from http.server import ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import stat
import subprocess
import tempfile
from threading import Thread
from urllib.request import urlopen
import zipfile

from build import PATCHES, preserve, seal
from restore import PINS, atomic, checked, hash_file, manifest, need, read_json, sha, write_json


def verify(root, pins):
    for k, h in pins.items():
        path = root / k
        need(path.is_file() and path.resolve().is_relative_to(root) and hash_file(path) == h, f"Manifest mismatch: {k}")


def pack(approved, candidate, archive):
    base = manifest((approved / "MANIFEST.sha256").read_bytes())
    content = manifest((candidate / "MANIFEST.sha256").read_bytes())
    verify(candidate, content)
    added = sorted(name for name, h in content.items() if base.get(name) != h)
    need(all(name in content for name in base), "Candidate omitted an approved release member")
    need({name for name in added if name in base} == set(PATCHES), "Candidate changed an unexpected approved file")
    need(not archive.exists(), "Choose a new private archive filename")
    with tempfile.NamedTemporaryFile(dir=archive.parent, delete=False) as handle:
        staged = Path(handle.name)
    try:
        with zipfile.ZipFile(staged, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as out:
            out.write(candidate / "MANIFEST.sha256", "MANIFEST.sha256")
            for name in added:
                mode = zipfile.ZIP_STORED if name.endswith((".png", ".gz")) else zipfile.ZIP_DEFLATED
                out.write(candidate / name, name, compress_type=mode)
        staged.replace(archive)
    finally:
        staged.unlink(missing_ok=True)
    return dict(manifest_sha256=hash_file(candidate / "MANIFEST.sha256"), archive_sha256=hash_file(archive))


def restore(approved, approved_zip, archive, output):
    need(hash_file(approved_zip) == PINS["approved"], "Approved base ZIP digest differs")
    with zipfile.ZipFile(approved_zip) as src:
        approved_manifest = src.read("MANIFEST.sha256")
    need((approved / "MANIFEST.sha256").read_bytes() == approved_manifest, "Approved base directory manifest differs")
    pins = manifest(approved_manifest)
    verify(approved, pins)
    need(not output.exists() and not output.is_relative_to(approved), "Choose a fresh restoration directory")
    with zipfile.ZipFile(archive) as delta:
        raw = delta.read("MANIFEST.sha256")
        out_pins = manifest(raw)
        need(pins.keys() <= out_pins.keys(), "Additive archive removed an approved member")
        names = delta.namelist()
        changes = {name for name in out_pins if pins.get(name) != out_pins[name]}
        need(len(names) == len(set(names)) and set(names) == changes | {"MANIFEST.sha256"}, "Unexpected additive ZIP members")
        need(changes & pins.keys() == set(PATCHES), "Invalid approved source changes")
        need(all(not Path(name).is_absolute() and ".." not in Path(name).parts for name in changes),
             "Unsafe additive archive path")
        subprocess.run(["cp", "-cR", str(approved), str(output)], check=True)
        for name in sorted(changes):
            dest = output / name
            atomic(dest, checked(delta, out_pins, name))
            if stat.S_IMODE(delta.getinfo(name).external_attr >> 16) & 0o111:
                dest.chmod(0o700)
        atomic(output / "MANIFEST.sha256", raw)
    verify(output, out_pins)
    return dict(manifest_sha256=sha(raw), archive_sha256=hash_file(archive), restored_member_count=len(out_pins),
                approved_base_sha256=PINS["approved"], restored_delta_members=len(changes),
                http=verify_restored_routes(output))


def verify_restored_routes(output):
    spec = importlib.util.spec_from_file_location("restored_presslens_server", output / "serve_presslens.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    class Quiet(module.PressLensHandler):
        def log_message(self, *_):
            pass

    http = ThreadingHTTPServer(("127.0.0.1", 0), partial(Quiet, directory=str(output / "site")))
    Thread(target=http.serve_forever, daemon=True).start()
    try:
        def fetch(route):
            with urlopen(f"http://127.0.0.1:{http.server_port}/{route}", timeout=15) as response:
                return response.read()

        index = json.loads(fetch("data/rir_index.json"))
        need(index["schema"] == "presslens.rir.v1" and len(index["matches"]) == 20, "Restored catalogue differs")
        checks = {m: bool(v.get("file")) for m, v in index["matches"].items()}
        for mid, value in index["matches"].items():
            if not checks[mid]:
                need(mid in {"1925299", "1927964"} and all(ch["status"] == "unavailable" for ch in value["channels"].values()),
                     "Restored availability differs")
                continue
            payload = fetch("data/" + value["file"])
            need(sha(payload) == value["sha256"] and json.loads(gzip.decompress(payload))["match"] == mid,
                 f"Restored HTTP measurement differs: {mid}")
        assets = ("", "viewer/match.html?match=1899585", "viewer/match.html?match=1925299", "analytics.html", "guide.html")
        need(all(fetch(url) for url in assets), "Restored application route is empty")
        aggregate = fetch("data/" + index["player"]["file"])
        need(sha(aggregate) == index["player"]["sha256"], "Restored player aggregates differ")
        return dict(app_routes=len(assets), qualified_matches=sum(checks.values()), playback_only=20 - sum(checks.values()))
    finally:
        http.shutdown()
        http.server_close()


def accept(approved, candidate):
    evidence = candidate / "evidence/r65c"
    science = read_json(evidence / "scientific_summary.json")
    browser = read_json(evidence / "browser.json")
    need(len(browser["all_match_routes"]) == 20 and len(browser["reachability"]["analytics"]) == 18 and
         len(browser["approved_pitch_parity"]) == 3, "Browser acceptance is incomplete")
    need(all(r["max_app_error_pp"] <= 1e-10 and r["qualified_frames"] + r["rejected_frames"] == r["candidate_frames"]
             for r in science["channels"].values()), "Scientific qualification is incomplete")
    original = preserve(approved, candidate)
    report = dict(status="PASS_QUALIFIED_RELEASE_CANDIDATE", scientific_channels=science["channels"],
                  explicit_rejections=science["release_rejections"], protected_playback_only=science["playback_only_matches"],
                  shared_match_routes=20, qualified_dashboard_matches=18, tested_browser=browser["chromium"],
                  approved_pitch_pixel_parity_frames=3, archived_pitch_check=browser["archived_pitch_comparison"],
                  preserved_original_data=original["preserved_data_members"],
                  owner_review="Pending", local_url="http://127.0.0.1:8771/",
                  evidence={p: hash_file(evidence / p) for p in ("browser.json", "scientific_summary.json", "qualification.json",
                            "availability.json", "preservation.json", "SCIENTIFIC_REVIEW.md")})
    write_json(evidence / "ACCEPTANCE.json", report)
    return seal(candidate)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("accept", "pack", "restore"))
    parser.add_argument("--approved", type=Path, required=True)
    parser.add_argument("--approved-zip", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--restored", type=Path)
    parser.add_argument("--receipt", type=Path)
    options = parser.parse_args()
    if options.action == "accept":
        print(accept(options.approved.resolve(), options.candidate.resolve()))
    elif options.action == "pack":
        print(pack(options.approved.resolve(), options.candidate.resolve(), options.archive.resolve()))
    else:
        result = restore(options.approved.resolve(), options.approved_zip.resolve(),
                         options.archive.resolve(), options.restored.resolve())
        if options.receipt:
            write_json(options.receipt, result)
        print(result)
