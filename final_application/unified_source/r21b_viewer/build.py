"""Derive the shared viewer and build match context against qualified R4.4C.2 assets."""

import argparse
import bisect
from collections import Counter
import csv
import gzip
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import struct
import subprocess
import time
import zipfile

import numpy as np


HERE = Path(__file__).resolve().parent
REFERENCE = "1899585"
CANONICAL = "PressLens_R21B_Viewer.html"
CANONICAL_SHA = "ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201"
R44_SHA = "9208284d78486f2c956ada46a8f7fc5a752c5bf86d3cbb1871a0a45971be7661"
MATCHES = ("1899585", "1953632", "1959846", "1986691", "1996436", "2006229", "2006363",
           "2007448", "2011166", "2013725", "2015213", "2016236", "2017461")
FRAMEWORKS = ("mechanical", "danger")
SCRIPT = re.compile(r"(<script\b[^>]*>)(.*?)(</script>)", re.S)


def sha(path):
    with path.open("rb") as f:
        return sha_stream(f)


def sha_stream(f):
    h = hashlib.sha256()
    for block in iter(lambda: f.read(1024 * 1024), b""):
        h.update(block)
    return h.hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def dumps(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def write(path, data):
    tmp = path.with_name("." + path.name + ".new")
    tmp.write_bytes(data)
    tmp.replace(path)


def write_json(path, value):
    write(path, (json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n").encode())


def read_json(path):
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def manifest(raw):
    result = {}
    for line in raw.decode().splitlines():
        digest, name = line.split("  ", 1)
        require(len(digest) == 64 and name not in result and not name.startswith("/")
                and ".." not in Path(name).parts, f"Invalid manifest member {name}")
        result[name] = digest
    return result


def clone(source, destination, expected=None):
    if destination.exists():
        require(expected is None or sha(destination) == expected, f"Existing payload differs: {destination}")
        return
    tmp = destination.with_name("." + destination.name + ".clone")
    if subprocess.run(["/bin/cp", "-c", str(source), str(tmp)], capture_output=True).returncode:
        shutil.copyfile(source, tmp)
    require(expected is None or sha(tmp) == expected, f"Payload fails authentication: {source}")
    tmp.replace(destination)


def replace_once(text, old, new):
    require(text.count(old) == 1, f"Canonical patch anchor: {old[:100]}")
    return text.replace(old, new, 1)


def replace_literal(text, name, replacement):
    """Replace an embedded JS JSON value using the authenticated source boundary."""
    anchor = "const " + name + "="
    start = text.index(anchor) + len(anchor)
    _, length = json.JSONDecoder().raw_decode(text[start:])
    return text[:start] + replacement + text[start + length:]


def shared_viewer(reference):
    source = reference.read_text(encoding="utf-8")
    scripts = list(SCRIPT.finditer(source))
    require(len(scripts) == 11, "Unexpected canonical script layout")
    core = scripts[3][2]
    for name, prop in (("playerRoles", "roles"), ("scoreRecords", "scores"), ("teamData", "teams"),
                       ("PLROSTER", "roster"), ("plDefPhaseRows", "phases"), ("plLanes", "lanes")):
        core = replace_literal(core, name, "PLFULL." + prop)
    core, edits = re.subn(r"const plBlockers=new Map\(.*?\.map\(.*?\)\);",
                        "const plBlockers=new Map(PLFULL.blockers??[]);", core, count=1)
    require(edits == 1 and "const plLanes=PLFULL.lanes;" in core, "Canonical blocker boundary")
    core = replace_once(core, "if(r.frame===885&&!q)", "if(PLFULL.D.match===1899585&&r.frame===885&&!q)")
    core = replace_once(core, "if(r.frame>=278&&r.frame<=284&&!q)", "if(PLFULL.D.match===1899585&&r.frame>=278&&r.frame<=284&&!q)")
    core = replace_once(core, ":dw?(reason[st]||'No qualified danger-weighted measurement')",
                        ":q?(q.population_provenance||'Qualified danger-weighted measurement')+' · detailed valuation support unavailable':dw?(reason[st]||'No qualified danger-weighted measurement')")
    core = replace_once(core, "const qp={},dqp={};\n", "")
    core = replace_once(core, "for(const c of Object.keys(Q.channels)){qp[c]=packedPrefix(Q.channels[c]);dqp[c]=packedPrefix(DW[c]);}\n", "")
    core = replace_once(core, "const activeAggregate=()=>dangerMode()?dqp:qp;\n", "")
    core = replace_once(core, "function averageCardPrefix(byChannel){let reg=byChannel===qp?Q.channels:DW,",
                        "function averageCardPrefix(reg){let ")
    core = replace_once(core, "const averageCardsM=averageCardPrefix(qp),averageCardsD=averageCardPrefix(dqp);",
                        "const averageCardsM=averageCardPrefix(Q.channels),averageCardsD=averageCardPrefix(DW);")
    core = replace_once(core, "'Phase-conditioned spatial only · Auckland attacking phase; Wellington defenders · interception attribution withheld'",
                        "'Phase-conditioned spatial only · interception attribution withheld'")
    core = replace_once(core, "Team inferred from tracking replacement; scientific identity unresolved",
                        "Provider display team differs from the archived scientific identity")
    old = "const p=new URLSearchParams({frame:String(i),players:[...selectedPlayers].join(',')});return '../PressLens_R21B_Player_Analytics.html#'+p;"
    new = ("const r=D.rows[i],players=[...selectedPlayers],p=new URLSearchParams({match:D.match,period:r.period,frame:r.frame,"
           "framework:r13dBasis,players:players.join(',')});if(players.length)p.set('player',players[0]);return '../analytics.html?'+p;")
    core = replace_once(core, old, new)
    core = replace_once(core, "const q=plBlockers.get(rec.k);if(!q)return null;",
                        "const q=plBlockers.get(rec.k);if(!q)return PLFULL.archiveRoute?.(rec.k,rec.ps[j])??null;")
    core = replace_once(core, "String(q.consistent)", "q.consistent==null?'—':String(q.consistent)")
    core = replace_once(core,
                        " if(!z){r13dNote(root,'No qualified instantaneous measurement. Previously selected players may not be in the current defending roster. Missing values are not zero.');return;}\n",
                        "")
    core = replace_once(core, "select.id='r13d-cohort';",
                        """select.id='r13d-cohort';
 if(!z){
  const cards=r13dView==='actual'?['Attacker proximity','Passing-lane proximity','Closing movement','Interception reachability','Defensive coverage']:['Collective expectation','Individual expected share'];
  for(const label of cards)r13dItem(root,label,label,'—',null,'Qualified measurement unavailable for this player and frame.',()=>{});
  plShowArchivedEvidence(root,r,id,z,r13dView);return;
 }""")
    core = replace_once(core, "if(r13dView==='actual')r13dActual(root,r,id,x,z);else r13dExpected(root,r,id,x,z);",
                        "if(r13dView==='actual')r13dActual(root,r,id,x,z);else r13dExpected(root,r,id,x,z);\n"
                        "plShowArchivedEvidence(root,r,id,z,r13dView);")
    nav = replace_once(scripts[7][2], "'Reconstructed delivery'",
                       "info.tracking_reconstructed||info.delivery_frame_estimated?'Reconstructed delivery':'Provider restart observation'")
    replacements = {1: "{}", 2: "{}", 3: core, 4: "{}", 5: "{}", 6: "{}", 7: nav, 9: ""}
    for i in sorted(replacements, reverse=True):
        m = scripts[i]
        source = source[:m.start(2)] + replacements[i] + source[m.end(2):]
    last = list(SCRIPT.finditer(source))[-1]
    source = source[:last.start()] + '<script type="module" src="adapter.mjs"></script>' + source[last.end():]
    source, edits = re.subn(r"<small>R20G · updated frozen measurement registries, 60,511 source tracking frames\..*?</small>",
                            '<small id="pl-match-provenance"></small>', source, count=1)
    require(edits == 1, "Canonical provenance footer anchor")
    style = re.compile(r"<style\b[^>]*>.*?</style>", re.S)
    require(style.findall(source) == style.findall(reference.read_text(encoding="utf-8")), "Canonical CSS changed")
    return source


def read_tracking(site, meta):
    path = site / "data" / meta["tracking"]
    require(sha(path) == meta["sha256"], f"Tracking hash mismatch: {path.name}")
    raw = gzip.decompress(path.read_bytes())
    n, width = meta["frames"], len(meta["ids"]) + 1
    require(len(raw) == n * (6 + width * 4), f"Wrong tracking size: {path.name}")
    frames = np.frombuffer(raw, "<i4", n)
    periods = np.frombuffer(raw, "<i2", n, 4 * n)
    xy = np.frombuffer(raw, "<i2", offset=6 * n).reshape(n, width, 2)
    keys = list(zip(periods.tolist(), frames.tolist()))
    require(keys == sorted(set(keys)), f"Unordered or duplicate tracking: {path.name}")
    return keys, xy


def roster_data(keys, ids, xy, provider):
    # Use the same full-frame lineup rule as canonical R20L2. Keep gaps bracketed.
    present = np.all(xy[:, :-1, :] != -32768, axis=2)
    counts = present.sum(axis=1)
    observed = (counts == 22) | (counts == 21)
    # A 21-player lineup is eligible only when an actual dismissal is recorded.
    dismissals = [p["playing_time"]["total"]["end_frame"] for p in provider["players"]
                  if p.get("red_card") and p.get("playing_time", {}).get("total", {}).get("end_frame") is not None]
    if dismissals:
        observed &= (counts == 22) | (np.array([f for _, f in keys]) > min(dismissals))
    else:
        observed = counts == 22
    changes, first, last, previous, last_observed = [], {}, {}, (), None
    for index in np.flatnonzero(observed):
        j = int(index)
        lineup = tuple(ids[k] for k in np.flatnonzero(present[j]))
        for pid in lineup:
            first.setdefault(pid, j)
            last[pid] = j
        if lineup != previous:
            period, frame = keys[j]
            changes.append(dict(index=j, period=period, frame=frame, previous_observed_index=last_observed,
                                previous_frame=keys[last_observed][1] if last_observed is not None else None,
                                ids=lineup, incoming=[p for p in lineup if previous and p not in previous],
                                outgoing=[p for p in previous if p not in lineup]))
            previous = lineup
        last_observed = j
    require(changes, "No observable full lineups")
    return dict(changes=changes, first=first, last=last, displayTeam={}), int(observed.sum())


def provider_context(root, mid, keys, ids, xy):
    directory = root / mid
    paths = {name: directory / f"{mid}_{name}.{ext}" for name, ext in (
        ("match", "json"), ("tracking_extrapolated", "jsonl"), ("dynamic_events", "csv"), ("phases_of_play", "csv"))}
    provider = read_json(paths["match"])
    require(str(provider["id"]) == mid, "Provider metadata match mismatch")
    columns = {p: j for j, p in enumerate(ids)}
    coords = np.full(xy.shape, np.nan)
    clocks, groups, actors, detected = [], [], [], []
    group_index = {"home team": 0, "away team": 1}
    tracking_hash = hashlib.sha256()
    with paths["tracking_extrapolated"].open("rb") as f:
        for line in f:
            tracking_hash.update(line)
            record = json.loads(line)
            if record["period"] is None:
                continue
            j = len(clocks)
            require(j < len(keys) and (record["period"], record["frame"]) == keys[j], "Raw and archived tracking keys differ")
            fields = record["timestamp"].split(":")
            clocks.append(round(3600 * int(fields[0]) + 60 * int(fields[1]) + float(fields[2]), 2))
            possession = record["possession"] or {}
            groups.append(group_index.get(possession.get("group"), -1))
            actors.append(possession.get("player_id") if possession.get("player_id") in columns else None)
            ball = record["ball_data"] or {}
            coords[j, -1] = ball.get("x"), ball.get("y")
            detected.append(bool(ball.get("is_detected")))
            for row in record["player_data"]:
                pid = columns.get(row["player_id"])
                if pid is not None:
                    coords[j, pid] = row["x"], row["y"]
    require(len(clocks) == len(keys), "Raw and archived tracking counts differ")
    packed = np.all(xy != -32768, axis=2)
    require(np.isfinite(coords[packed]).all(), "Archived position has no provider geometry")
    error = float(np.max(np.abs(xy[packed] / 10 - coords[packed])))
    require(error <= 0.0500000001, f"Archived geometry exceeds decimetre quantization: {error}")
    with paths["dynamic_events"].open(encoding="utf-8-sig", newline="") as f:
        events = {(int(e["period"]), e["event_id"]): e for e in csv.DictReader(f) if e["period"]}
    hashes = {k: sha(p) for k, p in paths.items() if k != "tracking_extrapolated"}
    hashes["tracking_extrapolated"] = tracking_hash.hexdigest()
    return provider, dict(clocks=clocks, groups=groups, actors=actors, detected=detected), events, hashes, error


def event_context(keys, meta, actions, outcomes, provider_events):
    frames = {}
    for p, f in keys:
        frames.setdefault(p, []).append(f)
    by_key = {key: j for j, key in enumerate(keys)}
    entries = []
    flags, tags, restarts, deliveries = {}, {}, {}, {}
    goals = {g["key"]: g for g in outcomes["goals"]}
    def pid(value):
        return int(value) if value and value.isdecimal() else None

    for group in actions["groups"]:
        for archived in [group["event"], *group["children"]]:
            p = int(archived["period"])
            eid = archived["event_id"]
            start, end = int(archived["frame_start"]), int(archived["frame_end"])
            source = provider_events.get((p, eid), {})
            label = archived.get("event_type", "")
            key = f"{p}|{eid}"
            require(source and source["frame_start"] == str(start) and source["frame_end"] == str(end),
                    f"Archived event does not match provider timing: {key}")
            actor = pid(source["player_id"])
            target = source["player_targeted_name"]
            outcome = outcomes["shots"].get(key, {})
            goal = goals.get(key)
            duration = float(source["duration"]) if source["duration"] else None
            entries.append(dict(p=p, s=start, e=end, id=eid, t=label, sub=source["event_subtype"],
                                st=source["start_type"], et=source["end_type"], duration=duration,
                                a=actor, f=pid(source["player_targeted_id"]), link=source["associated_player_possession_event_id"],
                                apos=source["player_position"], fpos=source["player_targeted_position"],
                                pass_outcome=source["pass_outcome"], actor_name=source["player_name"],
                                carrier_team=source["team_shortname"], ctx_s=start, ctx_e=end, incoming=None,
                                outgoing={"name": target, "player_id": pid(source["player_targeted_id"]),
                                          "position": source["player_targeted_position"]} if target else None,
                                goal_context=goal, outcome_label="Goal" if goal else outcome.get("label") or
                                {"successful": "Pass successful", "unsuccessful": "Pass unsuccessful"}.get(source["pass_outcome"]),
                                outcome_basis=goal["basis"] if goal else outcome.get("basis"),
                                shot_outcome_actor=outcome.get("actor")))
            flags[key] = [text for field, text in (("one_touch", "One-touch"), ("quick_pass", "Quick pass"), ("is_header", "Header"))
                          if source[field].lower() == "true"]
            tags[key] = [v["label"] for v in outcomes["details"].get(key, [])]
            restart = outcomes["restarts"].get(key)
            if restart and restart.get("team") in (0, 1):
                kind = restart["kind"]
                notation = {"throw in": "Throw-in", "goal kick": "Goal kick", "free kick": "Free kick", "corner": "Corner"}.get(kind)
                if notation:
                    deliveries[key] = dict(kind=kind.replace(" ", "_"), notation=notation, action=notation,
                                           team=[meta["home"], meta["away"]][restart["team"]],
                                           outcome=restart["outcome"], basis=restart["basis"], receiver=restart.get("receiver"),
                                           start_frame=restart["frame"], end_frame=restart["frame"],
                                           intercepted=restart["outcome"].lower().startswith("intercept"))
    entries.sort(key=lambda e: (e["p"], e["s"], e["e"], e["id"]))
    roots = [e for e in entries if e["t"] == "player_possession"]
    # Bracket pass flight only when the adjoining annotated possessor is the named target.
    pass_gaps, interruptions = set(), set()
    for current, after in zip(roots, roots[1:]):
        if current["p"] != after["p"] or after["s"] <= current["e"]:
            continue
        p = current["p"]
        left, right = current["e"], after["s"]
        ev = provider_events[p, current["id"]]
        if ev["game_interruption_after"] and ev["game_interruption_after"] not in ("none", "unknown"):
            interruptions.update(by_key[p, f] for f in range(left + 1, right) if (p, f) in by_key)
        elif current["et"] == "pass" and current["pass_outcome"] == "successful" and current["f"] == after["a"] and current["f"] is not None:
            pass_gaps.update(by_key[p, f] for f in range(left + 1, right) if (p, f) in by_key)
            current["ctx_e"] = after["s"]
            after["ctx_s"] = current["e"]
            current["ctx_after"] = "Provider-linked reception"
            after["ctx_before"] = "Provider-linked pass"
            after["incoming"] = {"name": current["actor_name"], "player_id": current["a"], "position": current["apos"]}
    events = []
    for e in entries:
        lo = bisect.bisect_left(frames[e["p"]], e["s"])
        hi = bisect.bisect_right(frames[e["p"]], e["e"]) - 1
        if lo > hi:
            continue
        events.append(dict(event_id=e["id"], event_type=e["t"], event_subtype=e["sub"],
                           player_name=e["actor_name"], team_shortname=e["carrier_team"],
                           time_start=provider_events[e["p"], e["id"]]["time_start"],
                           end_type=e["et"], start=e["s"], end=e["e"], period=e["p"],
                           lo=by_key[e["p"], frames[e["p"]][lo]], hi=by_key[e["p"], frames[e["p"]][hi]]))
    return entries, events, dict(flags=flags, tags=tags, restarts=restarts, deliveries=deliveries,
                                 details=outcomes["details"], carrier={}, restart_display={}), sorted(pass_gaps), sorted(interruptions)


def phases_data(actions, meta):
    rows = {}
    for r in sorted(actions["phases"], key=lambda p: (int(p["period"]), int(p["frame_start"]))):
        team = int(r["team_in_possession_id"])
        require(team in (meta["home_id"], meta["away_id"]), "Unknown team in provider phase")
        period = int(r["period"])
        start, end = int(r["frame_start"]), int(r["frame_end"])
        require(end >= start, "Reversed provider phase interval")
        if end > start:
            rows.setdefault(period, []).append([start, end, int(team == meta["home_id"]),
                                              r["team_out_of_possession_phase_type"], int(r["index"])])
    return rows


def archived_diagnostics(site, mid, legacy, keys, ids, index):
    if not legacy:
        return None
    assets, transport = legacy
    directory = site / "data"
    names = [f"{mid}.json", f"{mid}_core.bin", f"{mid}_diagnostics.bin"]
    archive_name = f"PressLens_App_{mid}.zip"
    project = read_json(transport)
    member = next(p for p in project["parts"] if p["name"] == archive_name)
    archive = transport.parents[1] / archive_name
    require(sha(archive) == member["sha256"], f"Legacy diagnostic archive SHA mismatch: {archive_name}")
    with zipfile.ZipFile(archive) as bundle:
        for name in names:
            with bundle.open("assets/" + name) as f:
                require(sha_stream(f) == sha(assets / name), f"Legacy asset differs from archived member: {name}")
    meta = read_json(assets / names[0])
    require(str(meta["match"]) == mid and meta["n"] == len(keys) and
            [p["id"] for p in meta["players"]] == ids, "Legacy diagnostic identity mismatch")

    def arrays(schema, name):
        raw = gzip.decompress((assets / name).read_bytes())
        require(hashlib.sha256(raw).hexdigest() == schema["sha256"], f"Legacy decoded SHA mismatch: {name}")
        return {k: np.frombuffer(raw, dtype, count, offset) for k, (offset, count, dtype) in schema["desc"].items()}

    core, diag = arrays(meta, names[1]), arrays(meta["diagnostics"], names[2])
    require(list(zip(core["period"].tolist(), core["frame"].tolist())) == keys, "Legacy tracking keys differ")
    correct = np.flatnonzero(diag["index"] >= 0)
    roster = diag["roster"].reshape(-1, 11)
    values = core["metrics"].reshape(len(keys), len(ids), 4)
    locations = {key: j for j, key in enumerate(keys)}
    checks, errors, valid = 0, [0., 0.], set()
    for b, basis in enumerate(FRAMEWORKS):
        for c, channel in enumerate(("historical", "anticipatory", "spatial"), 1):
            info = index["channels"][channel][basis]
            if info["status"] != "available":
                continue
            rows = read_json(directory / info["file"])
            for key, row in rows.items():
                j = locations[tuple(map(int, key.split("|")))]
                k = diag["index"][j]
                if k < 0 or core["channel"][j] != c or core["defteam"][j] != row["team"]:
                    if b:
                        valid.discard(j)
                    continue
                slots = {ids[i]: i for i in roster[k]}
                if set(slots) != set(row["players"]):
                    if b:
                        valid.discard(j)
                    continue
                source = values[j, [slots[i] for i in row["players"]], 2 * b:2 * b + 2]
                actual = np.asarray(row["instant"])
                delta = source - actual
                error = max(float(np.max(np.abs(delta))), float(np.max(np.abs(delta[:, 0] - delta[:, 1]))))
                if not np.isfinite(error) or error > 1e-10:
                    if b:
                        valid.discard(j)
                    continue
                if b == 0:
                    valid.add(j)
                errors[b] = max(errors[b], error)
                checks += int(source.size)
    for name, route in zip(names[1:], (f"{mid}_profile_core.bin", f"{mid}_profile_diagnostics.bin")):
        clone(assets / name, directory / route, sha(assets / name))
    return dict(core=dict(file=f"{mid}_profile_core.bin", desc=meta["desc"], sha256=sha(assets / names[1])),
                diagnostics=dict(file=f"{mid}_profile_diagnostics.bin", desc=meta["diagnostics"]["desc"], sha256=sha(assets / names[2])),
                excluded=[int(j) for j in correct if j not in valid], archived_frames=len(correct), verified_frames=len(valid),
                checks=checks, max_pp=dict(zip(FRAMEWORKS, errors)), transport_sha256=member["sha256"])


def prepare_match(site, root, mid, meta, index, legacy):
    started = time.monotonic()
    ids = list(map(int, meta["ids"]))
    keys, xy = read_tracking(site, meta)
    provider, context, raw_events, hashes, error = provider_context(root, mid, keys, ids, xy)
    require(provider["home_team"]["id"] == meta["home_id"] and provider["away_team"]["id"] == meta["away_id"],
            "Archived and provider team identities differ")
    require(provider["match_periods"] == meta["periods"], "Archived and provider periods differ")
    if mid == "1953632":
        require(len(keys) == 59231 and len(ids) == 31, "Pilot tracking population differs")
    tracking_elapsed = time.monotonic() - started
    data = site / "data"
    actions = read_json(data / meta["actions"]["file"])
    outcomes = read_json(data / meta["outcomes"]["file"])
    entries, events, owner, passes, interruptions = event_context(keys, meta, actions, outcomes, raw_events)
    roster, observed = roster_data(keys, ids, xy, provider)
    provider_players = {int(p["id"]): p for p in provider["players"]}
    roles = {}
    mismatches = []
    for pid, team in zip(ids, meta["teams"]):
        archived = meta["players"].get(str(pid), {})
        p = provider_players.get(pid, {})
        role = p.get("player_role") or {}
        code = archived.get("role") or role.get("acronym")
        # A current provider role may enrich a display label only where its acronym agrees.
        roles[pid] = dict(acronym=code or "—", name=(role.get("name") if code == role.get("acronym") else code) or "Position unavailable")
        display_team = next((i for i, t in enumerate((meta["home_id"], meta["away_id"])) if p.get("team_id") == t), None)
        if display_team is not None and display_team != team:
            mismatches.append(dict(player=pid, measurement_team=team, provider_team=display_team))
            roster["displayTeam"][pid] = display_team
    scores = { (r["period"], r["frame"]): r["score"] for r in outcomes["score_observations"] }
    running = [0, 0]
    for g in outcomes["goals"]:
        running[g["team"]] += 1
        if outcomes["score_reconciled"]:
            scores[(g["period"], g["frame"])] = running.copy()
    payload = dict(match=mid, context=context, roster=roster, roles=roles, phases=phases_data(actions, meta),
                   events=events, provenance={"events": entries}, owner=owner, passGaps=passes,
                   interruptions=interruptions, scores=[dict(period=p, frame=f, home=v[0], away=v[1])
                                                         for (p, f), v in sorted(scores.items())],
                   goals=outcomes["goals"], source=hashes)
    scientific = certify(site, mid, keys, ids, index, meta)
    diagnostic = archived_diagnostics(site, mid, legacy, keys, ids, index)
    payload["diagnostic"] = diagnostic
    audit = dict(match=mid, frames=len(keys), tracked_identities=len(ids), period_counts=dict(Counter(p for p, _ in keys)),
                 period_boundaries=[[p, min(f for pp, f in keys if pp == p), max(f for pp, f in keys if pp == p)]
                                    for p in sorted({p for p, _ in keys})],
                 observed_lineup_frames=observed, lineup_changes=len(roster["changes"]) - 1, events=len(entries),
                 score_reconciled=outcomes["score_reconciled"], final_score=outcomes["final"], identity_discrepancies=mismatches,
                 max_tracking_quantization_m=error, source_hashes=hashes, science=scientific,
                 diagnostics={k: v for k, v in diagnostic.items() if k not in ("core", "diagnostics", "excluded")} if diagnostic else None,
                 timing_seconds=dict(raw_and_packed_tracking=round(tracking_elapsed, 3), total=round(time.monotonic() - started, 3)))
    return payload, audit


def certify(site, mid, keys, ids, index, meta):
    key_set = set(keys)
    id_set = set(ids)
    data = site / "data"
    result = {}
    primary = {}
    for basis in FRAMEWORKS:
        all_rows, details = {}, {}
        for channel, pair in index["channels"].items():
            info = pair[basis]
            if info["status"] == "withheld_hash_mismatch":
                details[channel] = dict(frames=0, edges=0, provenance=info["provenance"], status=info["status"])
                continue
            require(info["status"] == "available", "Unknown coverage status")
            path = data / info["file"]
            require(sha(path) == info["sha256"], "Registry SHA mismatch")
            rows = read_json(path)
            require(len(rows) == info["frames"] and sum(bool(row["edge"]) for row in rows.values()) == info["edges"],
                    f"Registry counts differ: {path.name}")
            for key, row in rows.items():
                p, f = map(int, key.split("|"))
                require((p, f) in key_set and key not in all_rows and row["channel"] == channel,
                        f"Invalid primary membership {path.name} {key}")
                primary.setdefault(key, channel)
                require(primary[key] == channel, f"Frameworks disagree on primary channel at {key}")
                require(row["team"] in (0, 1) and len(row["players"]) == len(set(row["players"])) == len(row["instant"])
                        and set(row["players"]) <= id_set, f"Registry roster mismatch: {path.name} {key}")
                require(np.isfinite(row["instant"]).all(), f"Nonfinite measurement: {path.name} {key}")
                if row["edge"]:
                    previous = rows.get(f"{p}|{f-1}")
                    require(previous is not None and previous["team"] == row["team"] and
                            set(previous["players"]) == set(row["players"]), f"Invalid qualified edge: {path.name} {key}")
                all_rows[key] = row
            details[channel] = dict(frames=info["frames"], edges=info["edges"], provenance=info["provenance"], status=info["status"])
        totals, samples = {}, {}
        eligible = list(k for k in keys if f"{k[0]}|{k[1]}" in all_rows)
        sample = {eligible[0], eligible[len(eligible) // 2], eligible[-1], keys[-1]} if eligible else {keys[-1]}
        for p, f in keys:
            key = f"{p}|{f}"
            row = all_rows.get(key)
            if row and row["edge"]:
                previous = all_rows[f"{p}|{f-1}"]
                preceding = dict(zip(previous["players"], previous["instant"]))
                for pid, (app, epp) in zip(row["players"], row["instant"]):
                    a, e, n = totals.get(pid, (0., 0., 0.))
                    old_a, old_e = preceding[pid]
                    totals[pid] = (a + .05 * (old_a + app), e + .05 * (old_e + epp), n + .1)
            if (p, f) in sample:
                samples[key] = dict(current=row, cumulative=totals.copy())
        result[basis] = dict(channels=details, frames=len(all_rows), samples=samples)
    return result


def install_inputs(source_site, archive, target, reference):
    require(sha(reference) == CANONICAL_SHA, "Canonical source does not match the approved SHA-256")
    require(sha(archive) == R44_SHA, "R4.4C.2 does not match the R6.2 release pin")
    with zipfile.ZipFile(archive) as f:
        pins = manifest(f.read("MANIFEST.sha256"))
    site = target / "site"
    for path in (site / "viewer", site / "data", target / "evidence"):
        path.mkdir(parents=True, exist_ok=True)
    runtime = {"site/analytics.html", "site/analytics.mjs", "site/PressLens_R21B_Player_Analytics.html",
               "site/explain.html", "site/explain.mjs", "site/registry.mjs"}
    for name, expected in pins.items():
        if (name.startswith("site/data/") or name in runtime):
            relative = Path(name).relative_to("site")
            clone(source_site / relative, site / relative, expected)
    path = site / "viewer" / CANONICAL
    clone(reference, path, CANONICAL_SHA)
    if path.stat().st_mode & 0o222:
        path.chmod(0o444)
    icon = (struct.pack("<HHHBBBBHHII", 0, 1, 1, 1, 1, 0, 0, 1, 32, 48, 22)
            + struct.pack("<IiiHHIIiiII", 40, 1, 2, 1, 32, 0, 4, 0, 0, 0, 0)
            + bytes((181, 219, 139, 255, 0, 0, 0, 0)))
    write(site / "favicon.ico", icon)
    write(site / "viewer" / "match.html", shared_viewer(path).encode())
    for fname in ("adapter.mjs", "launch_presslens.sh", "README.md"):
        destination = site / "viewer" / fname if fname.endswith(".mjs") else target / fname
        write(destination, (HERE / fname).read_bytes())
    (target / "launch_presslens.sh").chmod(0o755)
    return site


def landing(site, meta):
    options = "\n".join(
        f'<li><a href="viewer/{CANONICAL if mid == REFERENCE else f"match.html?match={mid}"}">'
        f'{html.escape(meta[mid]["home"])} vs {html.escape(meta[mid]["away"])}</a></li>'
        for mid in MATCHES if mid == REFERENCE or (site / "data" / f"{mid}_viewer.json.gz").is_file()
    )
    page = f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>PressLens · Match selection</title><style>
body{{background:#111c24;color:#e5edf0;font:16px system-ui,sans-serif;margin:2rem auto;max-width:55rem;padding:0 1rem}}
a{{color:#8bd8b5}} li{{margin:.7rem 0}}</style>
<h1>PressLens</h1><nav><a href="analytics.html">Player Analytics</a></nav><h2>Development matches</h2>
<ul>{options}</ul><script type="module">
const p=new URLSearchParams(location.search),m=p.get("match");
if(m==="{REFERENCE}"){{
  let frame=p.get("frame"),player=p.get("players")||p.get("player");
  const q=new URLSearchParams();
  if(frame!==null){{
    const p2=Number(p.get("period"))===2;
    const n=Number(frame)-(p2?29770:10)+(p2?29751:0);
    if(Number.isInteger(n)&&n>=0&&n<60511)q.set("frame",n);
  }}
  if(player)q.set("players",player);
  location.replace("viewer/{CANONICAL}"+(q.size?"#"+q:""));
}}else if({dumps(list(MATCHES[1:]))}.includes(m))location.replace("viewer/match.html?"+p);
</script></html>'''
    write(site / "index.html", page.encode())


def release_manifest(target):
    entries = []
    for path in sorted(target.rglob("*")):
        if path.is_file() and path.name != "MANIFEST.sha256" and not path.name.startswith("."):
            entries.append(f"{sha(path)}  {path.relative_to(target).as_posix()}")
    write(target / "MANIFEST.sha256", ("\n".join(entries) + "\n").encode())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("archive", "source-site", "reference", "provider", "target"):
        parser.add_argument("--" + field, type=Path, required=True)
    parser.add_argument("--legacy-assets", type=Path)
    parser.add_argument("--legacy-transport", type=Path)
    parser.add_argument("matches", nargs="+", choices=MATCHES[1:])
    args = parser.parse_args()
    require(bool(args.legacy_assets) == bool(args.legacy_transport), "Supply both legacy diagnostic source paths")
    legacy = (args.legacy_assets, args.legacy_transport) if args.legacy_assets else None
    target = args.target.resolve()
    require(not any((parent / ".git").exists() for parent in [target, *target.parents]),
            "Private release target must be outside a Git checkout")
    site = install_inputs(args.source_site, args.archive, target, args.reference)
    all_meta = read_json(site / "data" / "matches.json")
    index = read_json(site / "data" / "index.json")
    require(set(index["matches"]) == set(all_meta) == set(MATCHES), "Development match population mismatch")
    for mid in args.matches:
        checkpoint = target / "evidence" / f"{mid}_qualification.json"
        output = site / "data" / f"{mid}_viewer.json.gz"
        version = hashlib.sha256(Path(__file__).read_bytes() + (HERE / "adapter.mjs").read_bytes() +
                                 (args.legacy_transport.read_bytes() if legacy else b"")).hexdigest()
        if checkpoint.is_file() and output.is_file():
            saved = read_json(checkpoint)
            if saved.get("adapter_sha256") == version and saved.get("payload_sha256") == sha(output):
                print(mid, "verified checkpoint reused", flush=True)
                continue
        payload, audit = prepare_match(site, args.provider, mid, all_meta[mid], index["matches"][mid], legacy)
        write(output, gzip.compress(dumps(payload).encode(), compresslevel=5, mtime=0))
        audit.update(adapter_sha256=version, payload_sha256=sha(output))
        write_json(checkpoint, audit)
        print(mid, audit["frames"], audit["tracked_identities"], audit["timing_seconds"], flush=True)
    landing(site, all_meta)
    release_manifest(target)


if __name__ == "__main__":
    main()
