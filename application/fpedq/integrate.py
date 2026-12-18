"""Build the separate historical evaluation population using the canonical R21B runtime."""

import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import html
import io
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import numpy as np

from run_historical import AUTHORIZED, FRAMEWORKS
from prepare import digest, require, sha, write_json


HERE = Path(__file__).resolve().parent
EVALUATION = sorted(AUTHORIZED - {1996435})
REPEAT = [1996435]
GROUPS = {
    **dict.fromkeys(("CF", "ST", "RW", "LW", "LF", "RF"), "Forwards"),
    **dict.fromkeys(("RM", "LM", "AM", "CAM", "CM", "LCM", "RCM", "DM", "LDM", "RDM"), "Midfielders"),
    **dict.fromkeys(("CB", "RCB", "LCB"), "Centre-backs"),
    **dict.fromkeys(("RB", "LB", "LWB", "RWB"), "Full-backs / Wing-backs"),
    "GK": "Goalkeepers",
}
FIELDS = ["attacker", "lane", "closing", "reachability", "coverage", "team", "share", "expected"]


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()) if path.suffix == ".gz" else path.read_bytes())


def compress(data, file, value):
    raw = json.dumps(value, allow_nan=False, separators=(",", ":"), ensure_ascii=False).encode()
    packed = gzip.compress(raw, mtime=0)
    (data / file).write_bytes(packed)
    return dict(file=file, sha256=sha(packed))


def events_and_scores(provider, events, phases):
    roots = {(e["period"], e["event_id"]): dict(event=e, children=[])
             for e in events if e["event_type"] == "player_possession"}
    teams = [provider["home_team"]["id"], provider["away_team"]["id"]]
    ordered = sorted(events, key=lambda e: (int(e["period"]), int(e["frame_start"]), int(e["index"])))
    goals, shots, restarts, groups, scoreboard = [], {}, {}, list(roots.values()), {}
    restart_type = {"throw_in_reception": "throw in", "free_kick_reception": "free kick",
                    "corner_reception": "corner", "goal_kick_reception": "goal kick"}
    for e in ordered:
        p, frame = int(e["period"]), int(e["frame_start"])
        team = teams.index(int(e["team_id"]))
        key = e["period"] + "|" + e["event_id"]
        if e["event_type"] != "player_possession":
            origin = roots.get((e["period"], e["associated_player_possession_event_id"]))
            if origin:
                origin["children"].append(e)
            else:
                groups.append(dict(event=e, children=[]))
            continue
        if e["team_score"] and e["opponent_team_score"]:
            score = [int(e["team_score"]), int(e["opponent_team_score"])]
            scoreboard[p, frame] = score if team == 0 else score[::-1]
        if e["end_type"] == "shot":
            if e["game_interruption_after"] == "goal_for":
                goals.append(dict(key=key, period=p, frame=int(e["frame_end"]), team=team,
                                  scorer=e["player_name"], source_action="shot",
                                  basis="Provider goal_for at possession end"))
            elif e["game_interruption_after"] in {"corner_for", "goal_kick_against", "goal_kick_for"}:
                label = e["game_interruption_after"].replace("_", " ").capitalize()
                shots[key] = dict(label=label, basis="Provider interruption annotation")
        if e["start_type"] in restart_type:
            restarts[key] = dict(kind=restart_type[e["start_type"]], team=team, receiver=e["player_name"],
                                 outcome="Received", period=p, frame=frame,
                                 basis="Provider restart reception; delivery time unavailable")
    goals.sort(key=lambda g: (g["period"], g["frame"]))
    final = [provider["home_team_score"], provider["away_team_score"]]
    scores = Counter(g["team"] for g in goals)
    require([scores[0], scores[1]] == final, f"Annotated goals disagree with provider final score: {provider['id']}")
    previous = None
    observations = []
    for (period, frame), score in sorted(scoreboard.items()):
        if previous != score:
            observations.append(dict(period=period, frame=frame, score=score))
            previous = score
    require(previous == final, f"Observed score disagrees with provider final score: {provider['id']}")
    groups.sort(key=lambda g: (int(g["event"]["period"]), int(g["event"]["frame_start"])))
    actions = dict(groups=groups, phases=phases)
    outcome = dict(details={}, goals=goals, restarts=restarts, shots=shots, final=final, score_reconciled=True,
                   score_observations=observations)
    return actions, outcome


def tracking(z, mid, pins, position):
    prefix = f"matches/{mid}/{mid}_"
    resource = prefix + "tracking_extrapolated.jsonl"
    keys, xy, clocks, groups, actors, detected = [], [], [], [], [], []
    tracker_digest = hashlib.sha256()
    with z.open(resource) as stream:
        for line in stream:
            tracker_digest.update(line)
            row = json.loads(line)
            if row["period"] is None:
                continue
            keys.append((int(row["period"]), int(row["frame"])))
            frame = np.full((len(position) + 1, 2), np.nan)
            for player in row["player_data"]:
                frame[position[int(player["player_id"])]] = (player["x"], player["y"])
            ball = row.get("ball_data") or {}
            frame[-1] = ball.get("x"), ball.get("y")
            xy.append(frame)
            h, m, s = map(float, row["timestamp"].split(":"))
            clocks.append(round(3600*h + 60*m + s, 2))
            context = row.get("possession") or {}
            groups.append({"home team": 0, "away team": 1}.get(context.get("group"), -1))
            actors.append(context.get("player_id") if context.get("player_id") in position else None)
            detected.append(bool(ball.get("is_detected")))
    require(tracker_digest.hexdigest() == pins[resource] and keys == sorted(set(keys)), "Tracking identity differs")
    xy = np.asarray(xy)
    mask = np.isfinite(xy).all(axis=2)
    rounded = np.rint(xy[mask] * 10)
    error = float(np.max(np.abs(rounded / 10 - xy[mask])))
    require(np.max(np.abs(rounded)) < 32767 and error <= .0500000001, "Tracking quantization failed")
    packed = np.full(xy.shape, -32768, dtype="<i2")
    packed[mask] = rounded
    return keys, packed, dict(clocks=clocks, groups=groups, actors=actors, detected=detected), error


def match_context(data, source, mid, outputs, viewer):
    provenance = read(outputs / "inputs.json")["source"]
    with zipfile.ZipFile(source) as z:
        return provider_context(data, z, mid, provenance, viewer,
                                read(outputs / "qualification.json")["source_frames"])


def provider_context(data, source, mid, provenance, viewer, expected_frames=None):
    prefix = f"matches/{mid}/{mid}_"
    def member(name):
        path = prefix + name
        content = source.read(path)
        require(sha(content) == provenance[path], f"Provider source hash differs: {path}")
        return content

    def table(name):
        return list(csv.DictReader(io.StringIO(member(name).decode("utf-8-sig"))))

    provider = json.loads(member("match.json"))
    require(int(provider["id"]) == mid, "Provider metadata ID differs")
    teams = [provider[k] for k in ("home_team", "away_team")]
    team_ids = [team["id"] for team in teams]
    roster = {int(p["id"]): p for p in provider["players"]}
    ids = sorted(roster, key=str)
    keys, packed, context, error = tracking(source, mid, provenance, {pid: j for j, pid in enumerate(ids)})
    raw_events = table("dynamic_events.csv")
    phases = table("phases_of_play.csv")
    require(expected_frames is None or len(keys) == expected_frames, "Tracking census differs")
    players, roles = {}, {}
    for pid, player in roster.items():
        role = player.get("player_role") or {}
        code = role.get("acronym") or "Unresolved"
        name = player.get("short_name") or player.get("name") or str(pid)
        players[str(pid)] = dict(team=player["team_id"], role=code, name=name)
        roles[pid] = dict(acronym=code, name=role.get("name") or code)
    require(set(row["match_id"] for row in raw_events + phases) == {str(mid)}, "Event or phase match identity differs")
    actions, outcomes = events_and_scores(provider, raw_events, phases)
    binary = (np.array([f for _, f in keys], dtype="<i4").tobytes() +
              np.array([p for p, _ in keys], dtype="<i2").tobytes() + packed.tobytes())
    file = f"{mid}_tracking.bin.gz"
    (data / file).write_bytes(gzip.compress(binary, mtime=0))
    metadata = dict(home=teams[0]["name"], away=teams[1]["name"], home_id=team_ids[0], away_id=team_ids[1],
                    length=provider["pitch_length"], width=provider["pitch_width"], periods=provider["match_periods"],
                    frames=len(keys), ids=list(map(str, ids)), teams=[team_ids.index(roster[pid]["team_id"]) for pid in ids],
                    players=players, tracking=file, sha256=digest(data / file), max_rounding_m=error,
                    actions=compress(data, f"{mid}_actions.json.gz", actions),
                    outcomes=compress(data, f"{mid}_outcomes.json.gz", outcomes))
    event_map = {(int(row["period"]), row["event_id"]): row for row in raw_events}
    require(len(event_map) == len(raw_events), "Provider event keys are ambiguous")
    entries, events, owner, passes, stops = viewer.event_context(keys, metadata, actions, outcomes, event_map)
    lineup, observed = viewer.roster_data(keys, ids, packed, provider)
    scores = {(r["period"], r["frame"]): r["score"] for r in outcomes["score_observations"]}
    score = [0, 0]
    for goal in outcomes["goals"]:
        score[goal["team"]] += 1
        scores[goal["period"], goal["frame"]] = score.copy()
    overlay = dict(match=str(mid), context=context, roster=lineup, roles=roles, phases=viewer.phases_data(actions, metadata),
                   events=events, provenance=dict(events=entries), owner=owner, passGaps=passes, interruptions=stops,
                   scores=[dict(period=p, frame=f, home=s[0], away=s[1]) for (p, f), s in sorted(scores.items())],
                   goals=outcomes["goals"], diagnostic=None)
    compress(data, f"{mid}_viewer.json.gz", overlay)
    return metadata, overlay["phases"], set(keys), dict(final_score=score, goals=len(outcomes["goals"]),
        source_frames=len(keys), observed_lineups=observed, event_count=len(entries), quantization_error_m=error)


def tactical(mid, basis, runs, matched):
    candidates = defaultdict(list)
    for (period, phase, ids), start, rows in runs:
        if len(rows) < 100:
            continue
        values = np.asarray(rows)
        prefix = np.concatenate((np.zeros_like(values[:1]), values.cumsum(axis=0)))
        totals = prefix[100:] - prefix[:-100]
        sae = totals[..., 0] - totals[..., 1]
        for j, pid in enumerate(ids):
            for sign in (1, -1):
                offsets = []
                for i in np.argsort(-sign * sae[:, j], kind="stable"):
                    if sign * sae[i, j] <= 0:
                        break
                    if any(abs(i - k) < 100 for k in offsets):
                        continue
                    offsets.append(i)
                    first = start + int(i)
                    a, e = map(float, totals[i, j])
                    consistent = float(np.count_nonzero(sign * np.diff(values[i:i + 100, j], axis=1) < 0) / 100)
                    candidates[pid, phase, sign].append(dict(match=str(mid), framework=basis, player_id=str(pid),
                        phase=phase, channel="historical", period=period, start=first, end=first+100,
                        app=a, epp=e, sae=a-e, consistency=consistent,
                        matched=all(f"{period}|{f}" in matched for f in range(first+1, first+101))))
                    if len(offsets) == 6:
                        break
    result = []
    for (_, _, sign), examples in candidates.items():
        selected = []
        for row in sorted(examples, key=lambda x: -sign * x["sae"]):
            if all(row["period"] != last["period"] or row["start"] >= last["end"] or
                   row["end"] <= last["start"] for last in selected):
                selected.append(row)
                if len(selected) == 3:
                    break
        result.extend(selected)
    return result


def analytics(mid, meta, phases, registries, outputs, labels):
    with np.load(outputs / "context.npz", allow_pickle=False) as context:
        interruptions = {(int(p), int(f)) for p, f in zip(context["period"][context["interruption_gap"]],
                                                         context["frame"][context["interruption_gap"]])}
    phase_by_key = {}
    for period, bands in phases.items():
        for start, stop, team, phase, identifier in bands:
            for f in range(start, stop):
                key = period, f
                phase_by_key[key] = None if key in phase_by_key else (team, phase, identifier)
    rows, profile, sequences = dict(native=[], matched=[]), {}, []
    matched = {key for key, r in registries["danger"].items() if r["edge"]}
    report_totals = read(outputs / "player_totals.json")
    maximum = 0.
    for basis, registry in registries.items():
        accum = defaultdict(lambda: np.zeros(3))
        expectation = defaultdict(lambda: np.zeros((3, 2)))
        runs, run, previous = [], [], None
        for key, row in registry.items():
            if not row["edge"]:
                continue
            p, f = map(int, key.split("|"))
            prior = registry[f"{p}|{f-1}"]
            ids = tuple(row["players"])
            require(row["players"] == prior["players"] and row["team"] == prior["team"], "Historical edge roster differs")
            left, right = np.asarray(prior["instant"]), np.asarray(row["instant"])
            integral = .05 * (left + right)
            team = (left[:, 1].sum(), right[:, 1].sum())
            share = (.5 * (left[:, 1] / team[0] + right[:, 1] / team[1])
                     if min(team) > 0 else np.full(len(ids), np.nan))
            current = phase_by_key.get((p, f))
            scope = (labels.get(current[1], "Unallocated phase") if current and
                     current == phase_by_key.get((p, f-1)) and current[0] == row["team"] and
                     (p, f) not in interruptions and (p, f-1) not in interruptions else "Unallocated phase")
            for support in ("native", "matched") if key in matched else ("native",):
                for phase in ("All phases", scope):
                    for j, pid in enumerate(ids):
                        name = support, phase, str(pid)
                        accum[name] += [integral[j, 0], integral[j, 1], 1]
                        expectation[name][0] += [sum(team) / 2, 1]
                        if np.isfinite(share[j]):
                            expectation[name][1] += [share[j], 1]
                        expectation[name][2] += [integral[j, 1] * 10, 1]
            marker = (p, scope, ids)
            if scope == "Unallocated phase" or not previous or previous != (marker, f-1, current):
                if run:
                    runs.append((previous[0], previous[1] - len(run), run))
                run = []
            if scope != "Unallocated phase":
                run.append(integral)
            previous = marker, f, current
        if run:
            runs.append((previous[0], previous[1] - len(run), run))
        sequences.extend(tactical(mid, basis, runs, matched))
        for (support, phase, pid), (app, epp, ticks) in accum.items():
            player = meta["players"][pid]
            if support == "native" and phase == "All phases":
                a, e, _, count = report_totals[basis][pid]
                maximum = max(maximum, abs(app-a), abs(epp-e))
                require(ticks == count, f"Dashboard player exposure differs: {mid} {pid}")
            rows[support].append(dict(match=str(mid), framework=basis, player_id=pid, player=player["name"],
                team=meta["home"] if player["team"] == meta["home_id"] else meta["away"], team_id=player["team"],
                role=player["role"], group=GROUPS.get(player["role"], "Unresolved"), phase=phase, app=app, epp=epp,
                sae=app-epp, exposure=ticks/10, complete=False))
            profile["|".join((support, basis, phase, pid))] = [[0, 0]]*5 + [
                [float(total), int(count)] for total, count in expectation[support, phase, pid]]
    require(maximum <= 1e-8, f"Dashboard historical totals differ: {mid}")
    return rows, profile, sequences, maximum


def explanations(mid, registries, outputs, data):
    """Select evenly spaced, jointly supported rows from authenticated native batches."""
    both = [key for key in registries["danger"] if key in registries["mechanical"]]
    picked = {both[i] for i in np.linspace(0, len(both) - 1, 12, dtype=int)}
    result = []
    for path in sorted(outputs.glob("batch_*.json")):
        batch = read(path)
        require(batch["sha256"] == sha(json.dumps(batch["rows"], separators=(",", ":")).encode()),
                f"Historical explanation batch digest differs: {path.name}")
        for row in batch["rows"]:
            key = f'{row["period"]}|{row["frame"]}'
            if key not in picked:
                continue
            by_id = {pid: j for j, pid in enumerate(row["player"])}
            ids = registries["danger"][key]["players"]
            columns = {}
            for basis, (app, epp, sae) in FRAMEWORKS.items():
                columns[basis] = [[row[k][by_id[pid]] for k in (app, epp, sae)] for pid in ids]
                expected = registries[basis][key]["instant"]
                require(np.max(np.abs(np.array(columns[basis])[:, :2] - expected)) <= 1e-10,
                        "Historical explanation values disagree with the qualified registry")
            result.append(dict(match=mid, period=row["period"], frame=row["frame"], players=ids, historical=columns,
                routes=row["routes"], supported_routes=row["supported_routes"], positive_mass=row["positive_mass"],
                restricted_mass=row["restricted_mass"]))
    require(len(result) == len(picked), f"Missing historical explanation samples: {mid}")
    filename = f"explain_{mid}.json"
    write_json(data / filename, result)
    return dict(file=filename, sha256=digest(data / filename), frames=len(result)), [
        {k: s[k] for k in ("period", "frame", "players")} for s in result]


def once(text, old, new):
    require(text.count(old) == 1, f"Unexpected canonical patch anchor: {old[:80]}")
    return text.replace(old, new)


def routes(site, meta):
    index = site / "index.html"
    old = index.read_text()
    sections = []
    for heading, population, matches in (("Frozen-model evaluation matches", "evaluation", EVALUATION),
                                         ("Repeat holdout", "repeat", REPEAT)):
        links = "".join(
            f'<li><a href="viewer/match.html?match={mid}">{html.escape(meta[str(mid)]["home"])} vs '
            f'{html.escape(meta[str(mid)]["away"])}</a> · Historical only</li>' for mid in matches)
        adjective = ("Prior P1–P3 research exposure. Excluded from declared fitting and calibration."
                     if population == "evaluation" else "Previously inspected repeat evaluation.")
        sections.append(f'<section aria-label="{heading}"><h2>{heading}</h2><p>{adjective} '
                        f'<a href="analytics.html?population={population}">Historical Player Analytics</a></p>'
                        f'<ul>{links}</ul></section>')
    sections.append('<section><h2>Other catalogue matches</h2><ul>'
                    '<li>1927964 · Prior prototype and transfer research. Withheld from this release.</li>'
                    '<li>1925299 · Prior restricted pose research. Withheld from this release.</li></ul></section>')
    old = once(old, '</ul><script type="module">', '</ul>' + "".join(sections) + '<script type="module">')
    old = once(old, '.includes(m))location.replace("viewer/match.html?"+p);',
               '.concat(' + json.dumps(list(map(str, sorted(AUTHORIZED)))) + ').includes(m))location.replace("viewer/match.html?"+p);')
    index.write_text(old)

    dashboard = site / "dashboard.mjs"
    js = dashboard.read_text()
    js = once(js, "  const result = await fetch(new URL('data/dashboard_r21b.json.gz', location.href));", """
  const url = new URLSearchParams(location.search);
  const requested = url.get('match');
  const evaluation = ['1874553', '1886347', '2007721', '2010085'];
  const populationScope = requested === '1996435' ? 'repeat' : evaluation.includes(requested) ? 'evaluation' :
    ['repeat', 'evaluation'].includes(url.get('population')) ? url.get('population') : null;
  const populationLabel = populationScope === 'repeat' ? 'Repeat holdout' : 'Frozen-model evaluation';
  const filename = populationScope ? `dashboard_historical_${populationScope}.json.gz` : 'dashboard_r21b.json.gz';
  const result = await fetch(new URL('data/' + filename, location.href));""".rstrip())
    js = once(js, "matchControl.replaceChildren(new Option('All development matches', 'all'),",
              "matchControl.replaceChildren(new Option(populationScope ? populationLabel + ' · all matches' : 'All development matches', 'all'),")
    js = once(js, "    const teamsToShow = visibleTeams(), old = $('team').value;", """
    if (populationScope) {
      supportControl.options[0].disabled = !isSingle();
      if (!isSingle()) supportControl.value = 'matched';
    }
    const teamsToShow = visibleTeams(), old = $('team').value;""".lstrip("\n"))
    js = once(js, "    $('back-viewer').href = originLink();", """
    if (populationScope) {
      $('dashboard-context').textContent = (isSingle() ? matchLabel(matchControl.value) + ' · ' : '') +
        populationLabel + ' · Historical suppression only';
      $('dashboard-footer').textContent = 'Historical-only population. Anticipatory, spatial and moving-ball measurements are unavailable. ' +
        'Pooled rankings require matched mechanical and danger-weighted intervals. ' +
        (populationScope === 'evaluation' ? 'Four previously exposed P1–P3 matches excluded from declared fitting and calibration.' :
          'Previously inspected repeat evaluation.');
    }
    $('back-viewer').href = originLink();""".lstrip("\n"))
    js = once(js, "'full loaded match' : 'development matches · pooled player identity'",
              "(populationScope ? 'historical support in this match' : 'full loaded match') : "
              "(populationScope ? 'matched historical support · pooled player identity' : 'development matches · pooled player identity')")
    js = once(js, "isSingle() ? matchLabel(matchControl.value) : 'All development matches', phase,",
              "isSingle() ? matchLabel(matchControl.value) : populationScope ? populationLabel : 'All development matches', phase,")
    js = once(js, "    return {scope, player, peers};\n  });",
              "    return {scope, player, peers};\n  }, populationScope ? 'dashboard_historical_profile.json.gz' : undefined);")
    dashboard.write_text(js)
    profile = site / "defensive-profile.mjs"
    js = once(profile.read_text(), "async function load() {\n  const response = await fetch(new URL('data/dashboard_defensive_profile.json.gz', location.href));",
              "async function load(file) {\n  const response = await fetch(new URL('data/' + file, location.href));")
    js = once(js, "export function createDefensiveProfile($, resolve) {",
              "export function createDefensiveProfile($, resolve, file = 'dashboard_defensive_profile.json.gz') {")
    profile.write_text(once(js, "request = load().catch", "request = load(file).catch"))

    adapter = site / "viewer/adapter.mjs"
    js = adapter.read_text()
    js = once(js, "    const isActual = mode === 'actual';", """
    const isActual = mode === 'actual';
    if (score.c === 'historical' && j >= 0 && sample.historical) {
      const rows = sample.historical[r13dBasis];
      const [actual, expected, sae] = rows[j];
      if (Math.abs(actual - score.a) <= 1e-10 && Math.abs(expected - score.e) <= 1e-10) {
        const section = document.createElement('details');
        section.className = 'r13d-box';
        section.dataset.evidence = 'historical';
        const summary = document.createElement('summary');
        summary.textContent = 'Match-specific historical computation';
        section.append(summary);
        const evidence = document.createElement('p');
        const fmt = value => value.toFixed(4);
        evidence.textContent = `Player APP ${fmt(actual)} · EPP ${fmt(expected)} · SAE ${fmt(sae)} PP. ` +
          `Collective APP ${fmt(rows.reduce((n, r) => n + r[0], 0))} PP · ` +
          `Collective EPP ${fmt(rows.reduce((n, r) => n + r[1], 0))} PP · ${sample.routes} eligible routes.`;
        section.append(evidence);
        if (r13dBasis === 'danger' && sample.positive_mass > 0) {
          const support = document.createElement('p');
          support.textContent = `${sample.supported_routes} value-supported routes · ` +
            `${fmt(100 * sample.restricted_mass / sample.positive_mass)}% restricted positive value mass.`;
          section.append(support);
        }
        root.append(section);
        return;
      }
    }""".lstrip("\n"))
    js = once(js, "  document.documentElement.dataset.match = match;", """
  if (meta.qualification === 'Historical only') {
    const label = document.createElement('p');
    label.id = 'fpedq-coverage';
    label.textContent = (match === '1996435' ? 'Repeat holdout' : 'Frozen-model evaluation') +
      ' · Historical only. Anticipatory, spatial and moving-ball measurements are unavailable.';
    $('heading').after(label);
    $('pl-match-provenance').textContent = `${meta.frames.toLocaleString()} source tracking frames. ` +
      'Mechanical and danger-weighted results cover certified historical defending intervals.';
  }
  document.documentElement.dataset.match = match;""".lstrip("\n"))
    adapter.write_text(js)


def release(args):
    original = args.base.resolve()
    output = args.output.resolve()
    require(not output.exists(), "Choose a new private application directory")
    require(not any((p / ".git").exists() for p in (output, *output.parents)), "Private data belongs outside Git")
    require(digest(original / "MANIFEST.sha256") == "0f39b0ad5cecdecaa752f90e1f10213e10d1cc85542bb0493126bc3dcf3383af",
            "Finalized application checkpoint differs")
    subprocess.run(["shasum", "-a", "256", "-c", "--quiet", "MANIFEST.sha256"], cwd=original, check=True)
    sys.path.insert(0, str(original / "dashboard_source"))
    from build_dashboard import manifest_release
    from verify_science import PHASES
    sys.path.insert(0, str(original / "adapter_source"))
    import build as viewer

    subprocess.run(["/bin/cp", "-cR", str(original), str(output)], check=True)
    subprocess.run(["chflags", "-R", "nouchg", str(output)], check=True)
    site = output / "site"
    data = site / "data"
    meta, all_reg, all_explain = (read(data / x) for x in ("matches.json", "index.json", "explain_index.json"))
    population = {key: dict(native=[], matched=[], sequences=[], explanations={}, matches={}, reference=[])
                  for key in ("evaluation", "repeat")}
    profile = dict(fields=FIELDS, matches={})
    report = {}
    for mid in sorted(AUTHORIZED):
        source = args.matches / str(mid)
        qualified = read(source / "qualification.json")
        category = "repeat" if mid in REPEAT else "evaluation"
        payload = population[category]
        m, phases, keys, context = match_context(data, args.source, mid, source, viewer)
        meta[str(mid)] = payload["matches"][str(mid)] = m
        pair, registries = {}, {}
        for basis in FRAMEWORKS:
            origin = source / f"historical_{basis}.json.gz"
            filename = f"{mid}_historical_{basis}.json.gz"
            (data / filename).write_bytes(origin.read_bytes())
            rows = read(origin)
            registries[basis] = rows
            census = qualified["frameworks"][basis]
            require(all(tuple(map(int, key.split("|"))) in keys for key in rows) and
                    len(rows) == census["context_consistent_frames"] and
                    sum(r["edge"] for r in rows.values()) == census["candidate_edges"],
                    f"Browser registry disagrees with historical qualification: {mid} {basis}")
            pair[basis] = dict(file=filename, sha256=digest(data / filename), status="available",
                               frames=len(rows), edges=census["candidate_edges"], provenance="Frozen historical inference")
        require(set(registries["danger"]) <= set(registries["mechanical"]), "Historical framework support differs")
        all_reg["matches"][str(mid)] = dict(complete={b: False for b in FRAMEWORKS}, channels=dict(historical=pair))
        aggregate, profile["matches"][str(mid)], seq, error = analytics(mid, m, phases, registries, source, PHASES)
        for basis in aggregate:
            payload[basis].extend(aggregate[basis])
        payload["sequences"].extend(seq)
        all_explain[str(mid)], payload["explanations"][str(mid)] = explanations(mid, registries, source, data)
        report[str(mid)] = dict(**context, **pair, dashboard_error_pp_seconds=error, tactical_examples=len(seq),
                                explanations=len(payload["explanations"][str(mid)]))
        print(mid, report[str(mid)], flush=True)
    for kind, payload in population.items():
        compress(data, f"dashboard_historical_{kind}.json.gz", payload)
    compress(data, "dashboard_historical_profile.json.gz", profile)
    write_json(data / "matches.json", meta)
    write_json(data / "index.json", all_reg)
    write_json(data / "explain_index.json", all_explain)
    routes(site, meta)
    evidence = output / "evidence/fpedq"
    evidence.mkdir()
    write_json(evidence / "integration.json", report)
    manifest_release(output)
    print(output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--matches", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    release(parser.parse_args())
