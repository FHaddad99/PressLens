"""Normalize the authenticated reference viewer's embedded data for the shared viewer."""

import base64
import gzip
import json
import re
import struct

from integrate import compress
from prepare import digest, require, sha


REFERENCE = "1899585"
VIEWER_SHA = "ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201"


def unpack(encoded):
    return gzip.decompress(base64.b64decode(encoded))


def load_anchor(data, original, match, index):
    require(digest(original) == VIEWER_SHA, "Reference prototype digest differs")
    script = [m[2] for m in re.finditer(r"(<script\b[^>]*>)(.*?)(</script>)", original.read_text(), re.S)]
    require(len(script) == 11, "Reference payload boundaries differ")
    core, boot = script[3], script[10]
    spec = json.loads(unpack(script[9]))
    n, ids = match["frames"], spec["d"]["ids"]
    require(list(map(int, match["ids"])) == ids and match["teams"] == spec["d"]["teams"], "Reference roster differs")
    track = unpack(spec["track"])
    frames = struct.unpack_from(f"<{n}i", track)
    periods = track[n * 4:n * 5]
    keys = [f"{p}|{f}" for p, f in zip(periods, frames)]
    require(len(track) == n * (5 + (len(ids) + 1) * 4), "Reference tracking dimensions differ")
    binary = track[:n * 4] + struct.pack(f"<{n}h", *periods) + track[n * 5:]
    match["tracking"] = "1899585_canonical_tracking.bin.gz"
    (data / match["tracking"]).write_bytes(gzip.compress(binary, mtime=0))
    match["sha256"] = digest(data / match["tracking"])

    registries = {basis: {channel: json.loads(unpack(payload)) for channel, payload in entries.items()}
                  for basis, entries in spec["reg"].items()}
    mechanism = unpack(re.search(r'let mb=await unzip\("([A-Za-z0-9+/=]+)"\)', boot)[1])
    offset, mechanism_count = 0, 0
    channel_order = list(registries["mechanical"])
    primary = spec["primary"]
    for basis in ("mechanical", "danger"):
        rows = registries[basis]
        count, = struct.unpack_from("<I", mechanism, offset)
        offset += 4
        mechanism_count += count
        for _ in range(count):
            j, = struct.unpack_from("<I", mechanism, offset)
            offset += 4
            key = keys[j]
            row = rows[primary[key]][key]
            require(row["edge"] and len(row["players"]) == 11 and row["mechanisms"] is None,
                    "Reference mechanism frame or roster differs")
            row["mechanisms"] = list(struct.iter_unpack("<fff", mechanism[offset:offset + 132]))
            offset += 132
    require(offset == len(mechanism), "Reference mechanism payload size differs")
    for channel in channel_order:
        pair = {}
        for basis, rows in registries.items():
            reg = rows[channel]
            if channel != "moving_ball":
                require(all(primary[k] == channel for k in reg), "Reference primary channel differs")
            file = f"1899585_canonical_{channel}_{basis}.json.gz"
            pair[basis] = dict(**compress(data, file, reg), status="available", frames=len(reg),
                               edges=sum(r["edge"] for r in reg.values()), provenance="Canonical R21B archive")
        if channel == "moving_ball":
            for info in pair.values():
                info["role"] = "comparator"
        index["channels"][channel] = pair
    require(sum(len(registries["mechanical"][c]) for c in channel_order if c != "moving_ball") == len(primary),
            "Reference primary allocation census differs")

    def literal(key):
        return json.JSONDecoder().raw_decode(core.split("const " + key + "=", 1)[1])[0]

    diagnostics = re.search(r'diagnostics:await unzip\("([A-Za-z0-9+/=]+)"\),diagnosticMeta:', boot)
    description = json.JSONDecoder().raw_decode(boot[diagnostics.end():])[0]
    diagnostic_bytes = unpack(diagnostics[1])
    require(sha(diagnostic_bytes) == description["sha256"], "Reference diagnostics digest differs")
    file = "1899585_canonical_diagnostics.bin.gz"
    (data / file).write_bytes(base64.b64decode(diagnostics[1]))
    blockers = json.JSONDecoder().raw_decode(core.split("const plBlockers=new Map(", 1)[1])[0]
    for j, row in enumerate(spec["old"]):
        require(keys[j] == f'{row["period"]}|{row["frame"]}', "Reference tracking override key differs")
    overlay = dict(match=REFERENCE, events=spec["events"], roles=literal("playerRoles"), scores=literal("scoreRecords"),
                   roster=literal("PLROSTER"), phases=literal("plDefPhaseRows"), owner=json.loads(script[2]),
                   provenance=json.loads(script[5]), actionFlags=json.loads(script[6]), terms=json.loads(script[1]),
                   clocksByPeriod=json.loads(script[4]), rows=spec["old"], passGaps=[], interruptions=[],
                   context=dict(clocks=[spec["clocks"][k] for k in keys], groups=[-1]*n, actors=[None]*n,
                                detected=[-32768 not in struct.unpack_from("<hh", track,
                                    5*n + (j*(len(ids)+1)+len(ids))*4) for j in range(n)]),
                   diagnostic=dict(file=file, sha256=digest(data / file), descriptor=description,
                                   lanes=literal("plLanes"), blockers=blockers))
    compress(data, "1899585_viewer.json.gz", overlay)
    return dict(reference_sha256=VIEWER_SHA, frames=n, roster=len(ids), mechanism_rows=mechanism_count,
                primary_frames=len(primary), diagnostic_frames=description["n"])
