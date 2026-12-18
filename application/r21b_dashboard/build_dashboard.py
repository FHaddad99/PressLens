"""Build the private dashboard release from the approved viewer rollback and R21B artifacts."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile


HERE = Path(__file__).resolve().parent
DASHBOARD = "PressLens_R21B_Player_Analytics.html"
DASHBOARD_SHA = "b9574dc972e078bd8f493549b740ac94380ee45ca4311ef01aae24af91560afd"
R44_SHA = "9208284d78486f2c956ada46a8f7fc5a752c5bf86d3cbb1871a0a45971be7661"
MATCHES = ("1899585", "1953632", "1959846", "1986691", "1996436", "2006229", "2006363",
           "2007448", "2011166", "2013725", "2015213", "2016236", "2017461")
VIEWERS = ("viewer/PressLens_R21B_Viewer.html", "viewer/match.html", "viewer/adapter.mjs", "index.html")
DASHBOARD_ASSETS = ("dashboard.mjs", "defensive-profile.mjs", "navigation.js", "dashboard-navigation.css")
STYLE = re.compile(r"<style\b[^>]*>.*?</style>", re.S)

DEFENSIVE_PROFILE = """
<details id="defensive-profile" class="panel">
  <summary><span>Comparative Defensive Profile</span>
    <small id="defensive-player"></small>
  </summary>
  <div class="defensive-body">
    <p id="defensive-scope" class="note"></p>
    <label>Framework
      <select id="defensive-framework"><option value="mechanical">Mechanical</option><option value="danger">Danger</option></select>
    </label>
    <div id="defensive-kpis" class="defensive-kpis"></div>
    <div id="defensive-view" role="group" aria-label="Profile view">
      <button type="button" value="expected" aria-pressed="false">Expected profile</button>
      <button type="button" value="actual" aria-pressed="true">Actual profile</button>
    </div>
    <label>Compare with
      <select id="defensive-cohort">
        <option value="team">Defending teammates</option>
        <option value="position">Same position</option>
        <option value="group">Same position group</option>
        <option value="all">All eligible defenders</option>
      </select>
    </label>
    <p id="defensive-status" class="note" role="status"></p>
    <div id="defensive-cards"></div>
  </div>
</details>
"""


def require(value, why):
    if not value:
        raise ValueError(why)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024**2), b""):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def write_json(path, content):
    path.write_text(json.dumps(content, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")


def manifest(raw):
    rows = {}
    for line in raw.decode().splitlines():
        sha, path = line.split("  ", 1)
        require(len(sha) == 64 and path not in rows and not Path(path).is_absolute()
                and ".." not in Path(path).parts, f"Invalid manifest entry {path}")
        rows[path] = sha
    return rows


def manifest_release(root):
    lines = [f"{digest(p)}  {p.relative_to(root)}" for p in sorted(root.rglob("*"))
             if p.is_file() and p.name not in {"MANIFEST.sha256", ".DS_Store"} and "__pycache__" not in p.parts]
    temporary = root / ".release-manifest.new"
    temporary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    temporary.replace(root / "MANIFEST.sha256")


def one(text, old, new):
    require(text.count(old) == 1, f"Canonical source anchor changed: {old[:130]}")
    return text.replace(old, new)


def segment(text, first, after, replacement):
    start = text.index(first)
    end = text.index(after, start)
    return text[:start] + replacement + text[end:]


def adapt(source):
    # Keep the canonical renderer and CSS. The adapter supplies indexed data, filters and routing.
    s = one(source, '</title><style>', '</title><link rel="stylesheet" href="./dashboard-navigation.css">'
            '<script defer src="./navigation.js"></script><style>')
    s = one(s, '<p class="muted">Auckland FC vs Wellington Phoenix FC', '<p class="muted" id="dashboard-context">Auckland FC vs Wellington Phoenix FC')
    controls = ('<div class="controls dashboard-scope-controls"><label>Match<select id="dashboard-match"></select></label>'
                '<label>Support<select id="dashboard-support"><option value="native">Native</option>'
                '<option value="matched">Matched</option></select></label></div>')
    s = one(s, '<nav aria-label="PressLens modules">', controls + '<nav aria-label="PressLens modules">')
    s = one(s, 'class="legend"><span>', 'class="legend" id="dashboard-legend"><span>')
    s = one(s, '<p><a id="player-viewer" href="viewer/PressLens_R21B_Viewer.html">View selected player in match →</a></p></section>',
            '<div class="dashboard-profile-links"><a id="player-viewer" href="viewer/PressLens_R21B_Viewer.html">View selected player in match →</a>'
            '<a id="defensive-profile-link" href="#defensive-profile">Comparative Defensive Profile ↓</a>'
            '<details id="dashboard-contextual" hidden><summary>Match appearances and tactical replays</summary>'
            '<div id="dashboard-evidence" class="note"></div></details></div></section>')
    s = one(s, '<p class="note">Only players with positive certified exposure in both frameworks are plotted.',
            '<p class="note" id="dashboard-dual-note">Only players with positive certified exposure in both frameworks are plotted.')
    s = one(s, '<footer class="note"', DEFENSIVE_PROFILE + '<footer id="dashboard-footer" class="note"')
    s, n = re.subn(r'<script id="data" type="application/json">.*?</script>', '', s, flags=re.S)
    require(n == 1, "Canonical embedded row input")
    s = one(s, '<script>\n\'use strict\';const rows=JSON.parse(document.getElementById(\'data\').textContent);',
            '<script type="module">\nimport {createDashboard} from "./dashboard.mjs";\n')
    s = one(s, "$('phase').replaceChildren(...phases.map(p=>new Option(p,p)));",
            "$('phase').replaceChildren(...phases.map(p=>new Option(p,p)));\n"
            "const dashboard=await createDashboard($);let selected=dashboard.selected;")
    s = segment(s, "const positionData=", "function tile(",
                """const lookup=(id,b,p)=>dashboard.lookup(id,b,p);
const positionOptions=()=>dashboard.positionOptions();
const selectedRows=()=>dashboard.selectedRows();
function benchmark(d,active){
  $('player-viewer').hidden=!active;
  $('player-viewer').href=active?dashboard.viewerLink(active):'#';
  if(!d){$('benchmark').textContent='';return;}
  function stat(label,result){
    if(!result)return `<div class="tile"><small>${esc(label)}</small><div class="big">—</div><small>Percentile unavailable</small></div>`;
    const {rank,count,percentile}=result;
    return `<div class="tile"><small>${esc(label)}</small><div class="big">${rank} / ${count}</div><small>${percentile==null?'Percentile unavailable · singleton':fmt(percentile,0)+'th percentile (midrank)'}</small></div>`;
  }
  $('benchmark').innerHTML=`<h3 style="margin-top:16px">Positional benchmarking</h3><p class="note">${esc(d.position)} · ${esc(d.group)} · Average SAE; same framework, phase, team and exposure filters. ${dashboard.isSingle()?'One match, not league-wide.':'Development population.'}</p><div class="profiletiles">${stat(d.group,dashboard.benchmark(d,'group'))}${stat(d.position,dashboard.benchmark(d,'position'))}</div>`;
}
""")
    s = one(s, "· full loaded match</div>", "· ${esc(dashboard.profileScope())}</div>")
    s = one(s, "fill:d.team==='Auckland FC'?'#8bd8b5':'#8eb8e2'", "fill:dashboard.teamColor(d.teamId)")
    s = one(s, "if(!d.some(r=>r.player_id===selected))selected=d[0]?.player_id??null;",
            "const selectable=d.length?d:dashboard.rosterRows();"
            "if(!selectable.some(r=>r.player_id===selected)&&!dashboard.keepIncoming(selected))selected=selectable[0]?.player_id??null;")
    s = one(s, "$('leader').innerHTML=d.map", "$('leader').innerHTML=selectable.map")
    s = one(s, "const team=$('team').value;", "const team=dashboard.teamLabel();")
    s = one(s, "${team==='all'?'Both teams':team} · full loaded match", "${team} · ${dashboard.profileScope()}")
    s = one(s, "positionData[r.player_id].position", "r.position")
    s = one(s, "profile(d.find(r=>r.player_id===selected));benchmark(d.find(r=>r.player_id===selected));",
            "const ranked=d.find(r=>r.player_id===selected),active=selectable.find(r=>r.player_id===selected)||dashboard.incomingProfile(selected);"
            "profile(active);benchmark(ranked,active);dashboard.contextual(active,selected);dashboard.defensiveProfile(active);")
    s = one(s, "name:r.player,team:r.team,x:r.avg_app", "name:r.player,teamId:r.teamId,x:r.avg_app")
    s = one(s, "name:m.player,team:m.team,x:m.avg_sae", "name:m.player,teamId:m.teamId,x:m.avg_sae")
    s = one(s, "for(let id of ['basis','phase','team','min','sort','position'])$(id).addEventListener('change',render);",
            "for(let id of ['basis','phase','team','min','sort','position'])$(id).addEventListener('change',()=>{dashboard.releaseIncoming();render()});"
            "for(const id of ['dashboard-match','dashboard-support'])$(id).addEventListener('change',()=>{dashboard.changeScope();render()});")
    s = one(s, "$('group').addEventListener('change',()=>{positionOptions();render()});",
            "$('group').addEventListener('change',()=>{dashboard.releaseIncoming();positionOptions();render()});")
    s = one(s, "$('reset').onclick=()=>{$('basis').value='danger';", "$('reset').onclick=()=>{dashboard.releaseIncoming();$('basis').value='danger';")
    s = one(s, "render()};render();", "render()};render();document.documentElement.dataset.analyticsReady='true';")
    require(STYLE.findall(s) == STYLE.findall(source), "Canonical CSS changed")
    return s


def release(rollback, target, original, continuation, r44):
    require(not target.exists(), "Choose a fresh private release path. The rollback stays in place.")
    require(not any((p / ".git").exists() for p in (target, *target.parents)), "Private data belongs outside Git")
    require(digest(original) == DASHBOARD_SHA, "R21B dashboard SHA-256 does not match")
    with zipfile.ZipFile(continuation) as z:
        pin = manifest(z.read("MANIFEST.sha256"))[DASHBOARD]
        require(pin == DASHBOARD_SHA and hashlib.sha256(z.read(DASHBOARD)).hexdigest() == pin,
                "R21B archive dashboard pin or member differs")
    require(digest(r44) == R44_SHA, "R4.4C.2 ZIP does not match the release pin")
    with zipfile.ZipFile(r44) as z:
        qualified = manifest(z.read("MANIFEST.sha256"))
    source_manifest = manifest((rollback / "MANIFEST.sha256").read_bytes())
    for rel, sha in source_manifest.items():
        p = rollback / rel
        require(not p.is_symlink() and digest(p) == sha, f"Rollback manifest mismatch: {rel}")
    for file in ("analytics.json", "matched_analytics.json", "index.json", "matches.json", "totals.json", "explain_index.json"):
        rel = "site/data/" + file
        require(source_manifest[rel] == qualified[rel], f"Qualified registry mismatch: {rel}")
    native = read_json(rollback / "site/data/analytics.json")
    matched = read_json(rollback / "site/data/matched_analytics.json")
    matches = read_json(rollback / "site/data/matches.json")
    index = read_json(rollback / "site/data/index.json")
    require(set(matches) == set(MATCHES) == set(index["matches"]), "Unexpected development population")
    source = original.read_text(encoding="utf-8")
    reference = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', source, re.S)[1])
    explanation_index = read_json(rollback / "site/data/explain_index.json")
    explanations = {}
    for mid, fields in explanation_index.items():
        rel = "site/data/" + fields["file"]
        require(fields["sha256"] == source_manifest[rel] == qualified[rel], f"Explanation source mismatch: {mid}")
        entries = read_json(rollback / rel)
        require(len(entries) == fields["frames"] and all(str(r["match"]) == mid for r in entries), "Explanation identity mismatch")
        explanations[mid] = [{k: r[k] for k in ("period", "frame", "players", "max_error")} for r in entries]
    # Keep the original position semantics for the anchor. Roles/team/coverage for other matches are R4's.
    payload = dict(native=native["rows"], matched=matched["rows"], sequences=native["sequences"], explanations=explanations,
                   matches={mid: matches[mid] for mid in MATCHES}, reference=reference)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".presslens-dashboard-", dir=target.parent) as temp:
        staging = Path(temp) / "release"
        subprocess.run(["/bin/cp", "-cR", str(rollback), str(staging)], check=True)
        site = staging / "site"
        (site / "analytics.html").write_text(adapt(source), encoding="utf-8")
        require(digest(site / DASHBOARD) == DASHBOARD_SHA, "Inherited reference dashboard changed")
        (site / DASHBOARD).chmod(0o444)
        (site / "data/dashboard_r21b.json.gz").write_bytes(gzip.compress(
            json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode(), mtime=0))
        for name in DASHBOARD_ASSETS:
            shutil.copyfile(HERE / name, site / name)
        for name in ("serve_presslens.py", "launch_presslens.sh", "DASHBOARD_SOURCE.md"):
            shutil.copyfile(HERE / name, staging / name)
        (staging / "launch_presslens.sh").chmod(0o755)
        shutil.copyfile(HERE / "README.md", staging / "README.md")
        evidence = staging / "evidence/dashboard"
        evidence.mkdir()
        write_json(evidence / "source.json", {
            "original_path": str(original), "bytes": original.stat().st_size, "sha256": DASHBOARD_SHA,
            "continuation_path": str(continuation), "continuation_member": DASHBOARD,
            "continuation_member_sha256": pin, "r44_sha256": R44_SHA,
            "rollback": str(rollback), "rollback_sha256_manifest": digest(rollback / "MANIFEST.sha256"),
            "viewer_originals": {rel: source_manifest["site/" + rel] for rel in VIEWERS},
        })
        require(all(digest(site / rel) == source_manifest["site/" + rel] for rel in VIEWERS),
                "Qualified viewer or match-selector bytes changed")
        code = staging / "dashboard_source"
        code.mkdir()
        for file in HERE.iterdir():
            if file.is_file() and file.suffix in {".md", ".py", ".mjs", ".js", ".css", ".sh"}:
                shutil.copyfile(file, code / file.name)
        manifest_release(staging)
        staging.rename(target)
    print(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("rollback", "target", "original", "continuation", "r44"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    release(*(getattr(args, k).resolve() for k in ("rollback", "target", "original", "continuation", "r44")))


if __name__ == "__main__":
    main()
