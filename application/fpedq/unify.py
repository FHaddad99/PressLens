"""Build a private 20-match release on the shared canonical frontend."""

import argparse
import html
from pathlib import Path
import shutil
import subprocess
import sys

from anchor import REFERENCE, VIEWER_SHA, load_anchor
from integrate import EVALUATION, GROUPS, REPEAT, HERE, compress, once, provider_context, read
from prepare import digest, require, sha, write_json


PLAYBACK = (1925299, 1927964)
CHANNELS = ("historical", "anticipatory", "spatial", "moving_ball")
POPS = {
    "all": dict(label="All development matches", group="Development matches"),
    "evaluation": dict(label="Frozen-model evaluation", group="Frozen-model evaluation matches", requiresMatched=True,
                       description="Frozen-model evaluation · matched historical support"),
    "repeat": dict(label="Repeat holdout", group="Repeat holdout", requiresMatched=True,
                   description="Repeat holdout · matched historical support"),
    "other": dict(label="Additional matches", group="Additional matches", pooled=False),
}


class ProviderFiles:
    def __init__(self, root):
        self.root = root

    def open(self, member):
        return (self.root / "data" / member).open("rb")

    def read(self, member):
        with self.open(member) as stream:
            return stream.read()


def authenticate_provider(root, inventory, mid):
    pins = {}
    for file in inventory["provider_files"].values():
        name, blob = file["path"], file["git_blob"]
        require(Path(name).parent == Path(f"data/matches/{mid}") and blob, "Provider source manifest identity differs")
        committed = subprocess.check_output(["git", "-C", str(root), "cat-file", "blob", blob])
        actual = digest(root / name)
        if committed.startswith(b"version https://git-lfs.github.com/spec/v1\n"):
            values = dict(line.split(" ", 1) for line in committed.decode().splitlines())
            require(values["oid"] == "sha256:" + actual and int(values["size"]) == (root / name).stat().st_size,
                    f"Provider Git LFS verification failed: {name}")
        else:
            require(sha(committed) == actual, f"Provider Git object verification failed: {name}")
        pins[str(Path(name).relative_to("data"))] = actual
    return pins


def availability(match_id, registry):
    coverage = {}
    for channel in CHANNELS:
        pair = registry["channels"].setdefault(channel, {})
        coverage[channel] = {}
        for basis in ("mechanical", "danger"):
            info = pair.setdefault(basis, dict(status="unavailable", frames=0, edges=0,
                                               provenance="Qualified channel measurements unavailable"))
            coverage[channel][basis] = info["status"]
    qualified = any(status == "available" for c in coverage.values() for status in c.values())
    if match_id in EVALUATION:
        return dict(population="evaluation", measurements="partial", coverage=coverage, measurementScope="historical support",
                    provenance="Frozen-model evaluation · historical suppression only. Anticipatory, spatial and "
                               "moving-ball measurements are unavailable. Prior P1–P3 research exposure.")
    if match_id in REPEAT:
        return dict(population="repeat", measurements="partial", coverage=coverage, measurementScope="historical support",
                    provenance="Repeat holdout · historical suppression only. Anticipatory, spatial and moving-ball "
                               "measurements are unavailable. Previously inspected match.")
    if not qualified:
        research = ("Prior scoped pose research." if match_id == 1925299 else "Prior prototype and transfer research.")
        return dict(population="other", measurements="unavailable", coverage=coverage, measurementScope="qualified suppression unavailable",
                    provenance="Additional match · source playback and actions verified. Qualified suppression "
                               "measurements are unavailable. " + research)
    return dict(population="all", measurements="qualified", coverage=coverage)


def combine(site, meta):
    data = site / "data"
    dashboard = read(data / "dashboard_r21b.json.gz")
    for name in ("evaluation", "repeat"):
        path = data / f"dashboard_historical_{name}.json.gz"
        cohort = read(path)
        for key in ("native", "matched", "sequences"):
            dashboard[key].extend(cohort[key])
        dashboard["explanations"].update(cohort["explanations"])
        path.unlink()
    dashboard.update(matches=meta, populations=POPS, sharedViewer=True)
    compress(data, "dashboard_r21b.json.gz", dashboard)
    profile = read(data / "dashboard_defensive_profile.json.gz")
    previous = data / "dashboard_historical_profile.json.gz"
    extra = read(previous)
    require(extra["fields"] == profile["fields"] and
            not (extra["matches"].keys() & profile["matches"].keys()), "Comparative profile data contract differs")
    profile["matches"].update(extra["matches"])
    compress(data, "dashboard_defensive_profile.json.gz", profile)
    previous.unlink()


def landing(site, base, records):
    origin = (base / "site/index.html").read_text()
    intro = origin.split("<h2>Development matches</h2>", 1)[0]
    require(intro != origin, "Canonical landing styling differs")
    matches = []
    for mid, record in records.items():
        label = html.escape(record["home"]) + " vs " + html.escape(record["away"])
        status = {"partial": " · Historical only", "unavailable": " · Suppression unavailable"}.get(record["measurements"], "")
        matches.append(f'<li><a href="viewer/match.html?match={mid}">{label}</a>'
                       f'<small> · {html.escape(POPS[record["population"]]["group"])}{status}</small></li>')
    router = """
<script type="module">
const query=new URLSearchParams(location.search);
const match=query.get('match');
if([...document.querySelectorAll('li a')].some(a=>new URL(a.href).searchParams.get('match')===match)){
  location.replace('viewer/match.html?'+query+location.hash);
}
</script></html>
"""
    (site / "index.html").write_text(intro + '<h2>Matches</h2>\n<ul>' + "\n".join(matches) + '</ul>' + router)


def routes(output, base):
    site = output / "site"
    path = site / "registry.mjs"
    js = (base / "site/registry.mjs").read_text()
    js = once(js, "if(info.status==='withheld_hash_mismatch')",
              "if(['withheld_hash_mismatch','unavailable'].includes(info.status))")
    js = once(js, "if(key in primary||row.channel!==channel)throw Error('Invalid primary channel');primary[key]=channel;",
              "if(row.channel!==channel || (info.role!=='comparator' && key in primary)) "
              "throw Error('Invalid channel allocation: '+key);if(info.role!=='comparator')primary[key]=channel;")
    path.write_text(js)
    server = output / "serve_presslens.py"
    src = server.read_text()
    src = once(src, "from urllib.parse import urlsplit",
               "from urllib.parse import parse_qsl, urlencode, urlsplit")
    src = once(src, "    def do_GET(self):", """
    def redirect_reference(self):
        route = urlsplit(self.path)
        if route.path != '/viewer/PressLens_R21B_Viewer.html':
            return False
        params = [(k, v) for k, v in parse_qsl(route.query) if k != 'match']
        self.send_response(302)
        self.send_header('Location', '/viewer/match.html?' + urlencode([('match', '1899585'), *params]))
        self.end_headers()
        return True

    def do_GET(self):
        if self.redirect_reference():
            return""".lstrip("\n"))
    src = once(src, "    def do_HEAD(self):", "    def do_HEAD(self):\n        if self.redirect_reference():\n            return")
    server.write_text(src)


def release(args):
    baseline, previous, output = (p.resolve() for p in (args.base, args.previous, args.output))
    require(not output.exists() and not any((p / ".git").exists() for p in (output, *output.parents)),
            "Use a fresh private output directory outside Git")
    for source in (baseline, previous):
        subprocess.run(["shasum", "-a", "256", "-c", "--quiet", "MANIFEST.sha256"], cwd=source, check=True)
    inventory = read(previous / "evidence/fpedq/source_inventory.json")
    head = subprocess.check_output(["git", "-C", str(args.provider), "rev-parse", "HEAD"]).decode().strip()
    require(head == inventory["catalogue_checkout"] and digest(args.provider / "data/matches.json") == inventory["catalogue_sha256"],
            "Provider checkout differs from the verified catalogue")
    require(inventory["rollback_manifest_sha256"] == digest(baseline / "MANIFEST.sha256"), "Reference release differs")
    boot = HERE.parent
    sys.path.insert(0, str(boot / "r21b_dashboard"))
    from build_dashboard import adapt, DASHBOARD, manifest_release
    sys.path.insert(0, str(boot / "r21b_viewer"))
    import build as viewer

    subprocess.run(["/bin/cp", "-cR", str(previous), str(output)], check=True)
    subprocess.run(["chflags", "-R", "nouchg", str(output)], check=True)
    site, data = output / "site", output / "site/data"
    meta, index = read(data / "matches.json"), read(data / "index.json")
    by_id = {int(row["id"]): row for row in inventory["entries"]}
    reports = {}
    source = ProviderFiles(args.provider)
    for mid in PLAYBACK:
        proof = authenticate_provider(args.provider, by_id[mid], mid)
        record, _, _, report = provider_context(data, source, mid, proof, viewer)
        meta[str(mid)] = record
        index["matches"][str(mid)] = dict(complete=dict(mechanical=False, danger=False), channels={})
        reports[str(mid)] = dict(**report, source_pins=proof, authorization="Playback and source verification")
        print(mid, report, flush=True)
    original = baseline / "site/viewer/PressLens_R21B_Viewer.html"
    anchor = load_anchor(data, original, meta[REFERENCE], index["matches"][REFERENCE])
    require(set(meta) == set(index["matches"]) == set(map(str, by_id)) and len(meta) == 20,
            "Unified match catalogue differs")
    for mid, match in meta.items():
        match.update(availability(int(mid), index["matches"][mid]))
        for player in match["players"].values():
            player.setdefault("group", GROUPS.get(player["role"], "Unresolved"))
    write_json(data / "matches.json", meta)
    write_json(data / "index.json", index)
    combine(site, meta)
    landing(site, baseline, meta)
    routes(output, baseline)
    require(digest(site / "viewer/PressLens_R21B_Viewer.html") == VIEWER_SHA, "Archived reference bytes differ")
    (site / "viewer/match.html").write_text(viewer.shared_viewer(original))
    shutil.copyfile(boot / "r21b_viewer/adapter.mjs", site / "viewer/adapter.mjs")
    for name in ("dashboard.mjs", "defensive-profile.mjs"):
        shutil.copyfile(boot / "r21b_dashboard" / name, site / name)
    (site / "analytics.html").write_text(adapt((baseline / "site" / DASHBOARD).read_text()))
    evidence = output / "evidence/unified"
    evidence.mkdir()
    write_json(evidence / "source_verification.json", dict(
        anchor=anchor, playback=reports, baseline_manifest_sha256=digest(baseline / "MANIFEST.sha256"),
        previous_manifest_sha256=digest(previous / "MANIFEST.sha256"), catalogue=sorted(by_id)))
    manifest_release(output)
    print(output, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "previous", "provider", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    release(parser.parse_args())
