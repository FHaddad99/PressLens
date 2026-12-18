"""Inventory local ZIPs for original confidence artifacts and saved historical runs."""

import argparse
from collections import Counter
import hashlib
import io
import json
import os
from pathlib import Path
import re
import tempfile
import zipfile


PIN = "e0b2a95bcbb4780a158321db290522fe79b99afd6e95702f2824d013a75a78e6"
NAMES = re.compile(r"af[-_. ]?3[-_. ]?[ab](?:1|2)?(?:[_. /-]|$)|r5b[._-]?4|r5c[._-]?2|r6[._-]?1b2|"
                   r"(?:origin|anticipatory|receiver)[^/]*(?:confidence|classifier|scaler)|"
                   r"(?:confidence|classifier|scaler)[^/]*\.(?:py|json|npz|pkl|joblib)$|"
                   r"(?:^|/)af3b/|batch_00000\.json$|1996435_context\.npz$", re.I)
RESEARCH_ZIP = re.compile(r"presslens|archive|continu|upload|package|return|research|checkpoint|source|final|evaluat", re.I)
PROTECTED_ZIP = re.compile(r"(?:1925299|1927964).*\.(?:jsonl|tracking|pose)\.zip$", re.I)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("roots", type=Path, nargs="+")
    args = parser.parse_args()
    skipped_dirs = {".git", "node_modules", ".venv", "__pycache__", "PressLens_R21B_FPEDQ_Rollback"}
    stat_seen, index_seen, nested_seen = set(), set(), set()
    counts, hits, errors, skipped, loose = Counter(), [], [], [], []
    remaining = 3 * 1024**3

    def index(src, label, depth):
        nonlocal remaining
        try:
            with zipfile.ZipFile(src) as archive:
                members = archive.infolist()
                names = [(m.filename, m.file_size, m.CRC) for m in members]
                census = hashlib.sha256(repr(names).encode()).digest()
                counts["zip_indexes_opened"] += 1
                if census in index_seen:
                    counts["duplicate_indexes"] += 1
                    return
                index_seen.add(census)
                counts["distinct_members_indexed"] += len(members)
                for m in members:
                    name = m.filename
                    # Ignore generic development batches, retain repeat or evaluation archive structure.
                    if NAMES.search(name) and ("batch_00000.json" not in name or
                            re.search(r"1874553|1886347|2007721|2010085|1996435|R5B4", label + "!" + name, re.I)):
                        hits.append({"archive": label, "member": name, "bytes": m.file_size})
                    base = Path(name).name
                    if not base.lower().endswith(".zip") or not RESEARCH_ZIP.search(base) or PROTECTED_ZIP.search(base):
                        continue
                    key = (m.file_size, m.CRC)
                    if key in nested_seen:
                        counts["duplicate_nested_members"] += 1
                        continue
                    if depth >= 5 or m.file_size > min(remaining, 800 * 1024**2):
                        skipped.append({"archive": label, "member": name, "bytes": m.file_size})
                        continue
                    nested_seen.add(key)
                    remaining -= m.file_size
                    counts["nested_bytes"] += m.file_size
                    temporary = io.BytesIO() if m.file_size < 12 * 1024**2 else tempfile.TemporaryFile()
                    with temporary as stream, archive.open(m) as raw:
                        digest = hashlib.sha256()
                        for block in iter(lambda: raw.read(1024**2), b""):
                            digest.update(block)
                            stream.write(block)
                        if digest.hexdigest() == PIN:
                            hits.append({"archive": label, "member": name, "sha256": PIN})
                        stream.seek(0)
                        index(stream, label + "!" + name, depth + 1)
        except (OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
            errors.append({"archive": label, "error": str(exc)})

    candidates = []
    for root in args.roots:
        for parent, dirs, files in os.walk(root, onerror=lambda exc: errors.append({"error": str(exc)})):
            dirs[:] = sorted(set(dirs) - skipped_dirs)
            for name in files:
                path = Path(parent) / name
                if NAMES.search(name) and path.suffix.lower() != ".zip":
                    loose.append(str(path))
                if path.suffix.lower() == ".zip" and not PROTECTED_ZIP.search(name):
                    candidates.append(path)
    candidates.sort(key=lambda p: (not bool(NAMES.search(str(p))), not bool(RESEARCH_ZIP.search(p.name)), str(p)))
    for path in candidates:
        try:
            st = path.stat()
        except OSError as exc:
            errors.append({"archive": str(path), "error": str(exc)})
            continue
        identity = (st.st_dev, st.st_ino)
        if identity in stat_seen:
            continue
        stat_seen.add(identity)
        counts["local_zip_paths"] += 1
        if NAMES.search(path.name):
            h = hashlib.sha256()
            with path.open("rb") as stream:
                for block in iter(lambda: stream.read(1024**2), b""):
                    h.update(block)
            hits.append({"archive": str(path), "sha256": h.hexdigest()})
        index(path, str(path), 0)
    output = dict(roots=[str(p) for p in args.roots], original_pin=PIN, counts=dict(counts),
                  matches=hits, loose_name_matches=sorted(set(loose)), skips=skipped, errors=errors)
    args.output.write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({**counts, "candidate_records": len(hits), "skips": len(skipped), "errors": len(errors)}))


if __name__ == "__main__":
    main()
