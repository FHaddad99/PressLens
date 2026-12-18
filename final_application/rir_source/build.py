"""Build a private PressLens candidate with additive reachability payloads."""
import argparse
from pathlib import Path
import subprocess

from restore import PINS, atomic, hash_file, manifest, need, write_json

SOURCE = Path(__file__).parent.resolve()
PATCHES = ("site/viewer/adapter.mjs", "site/viewer/match.html", "site/defensive-profile.mjs", "site/guide.html")
VIEWER_CARD = """function r13dReachability(root,r,id){
 const key=keyOf(r),diagnostic=PLFULL.rir.current(key,id,r13dBasis);
 const {channel,point,comparator}=diagnostic,recent=point?PLFULL.rir.recent(key,id,r13dBasis):null;
 const percent=value=>value>0&&value<.005?'<0.01%':r13dFmt(value)+'%';
 let rank=plMissing();
 if(point&&r13dCohort===0){
  const peers=point.entries.filter((_,i)=>i!==point.slot);
  const value=peers.reduce((a,p)=>a+(Math.abs(p-point.value)<1e-9?.5:p<point.value?1:0),0)/peers.length*100;
  rank=[value,value,peers.length,peers.length,'available'];
 }
 return r13dItem(root,'reachability',PLFULL.rirLabel,point?percent(point.value):'—',rank,
  point?(point.value===0?'No eligible trajectory met all four assumptions for this defender.':PLFULL.rirOrigins[channel]):diagnostic.reason,p=>{
   r13dNote(p,PLFULL.rirDefinition);
   if(point){
    r13dLine(p,'Qualified channel',channel);
    r13dNote(p,PLFULL.rirOrigins[channel]);
    r13dLine(p,'Eligible constructed trajectories',String(point.routes));
    if(recent)r13dLine(p,'Past 2 s · '+recent.seconds.toFixed(1)+' s qualified',percent(recent.value));
    if(r13dCohort===0)r13dRankDetails(p,rank,'Other defending teammates · same frame, channel and support','larger robust reachability ranks higher');
    else r13dNote(p,'Reachability percentiles are available for same-frame teammates.');
   }
   if(comparator){
    r13dLine(p,'Moving-ball comparator',percent(comparator.value));
    r13dNote(p,PLFULL.rirOrigins.moving_ball+' The comparator is reported separately from match averages.');
   }
   r13dNote(p,'APP credits collective restriction. Different defenders can cover a route under different assumptions, so a defender can earn APP with zero individual reachability.');
  });
}
"""
GUIDE = """        <details><summary>Robust Interception Reachability and collective coverage</summary>
          <p>Robust Interception Reachability is the percentage of eligible constructed passing trajectories that the defender can individually reach under all four frozen physical assumptions. The Match Viewer shows the selected frame. Where the preceding two seconds contain certified edges for the current channel, the card also shows the average and qualified exposure. Player Analytics averages the selected player’s qualified defending intervals and lists channel exposure.</p>
          <p>Historical routes start at the tracked ball during eligible carrier possession. Anticipatory routes use the archived probabilities of potential reception origins. Spatial routes use a weighted set of hypothetical attacking locations. The moving-ball comparator, where available, uses the tracked ball position with constructed delivery timing and appears separately on the frame card.</p>
          <p>Defensive coverage describes a player’s involvement in routes the team robustly restricts. Different defenders can cover a route under different physical assumptions. A defender can therefore earn positive APP even when they never meet all four assumptions individually. Reachability describes constructed scenarios. Estimating real interception probabilities or causal effects requires separate evidence.</p>
        </details>
"""


def once(text, old, new):
    need(text.count(old) == 1, f"Approved patch anchor changed: {old[:100]}")
    return text.replace(old, new, 1)


def patch_adapter(text):
    text = once(text, "import {loadPrimary}", "import {createReachability, RIR_LABEL, RIR_DEFINITION, RIR_ORIGINS} from '../rir-viewer.mjs';\nimport {loadPrimary}")
    text = once(text, "const [overlay, tracking, mechanical, danger, samples]", "const [overlay, tracking, mechanical, danger, samples, rirInput]")
    text = once(text, "    explanation ? get(explanation.file).then(r => r.json()) : [],",
        """    explanation ? get(explanation.file).then(r => r.json()) : [],
    get('rir_index.json').then(r => r.json()).then(async index => {
      if (index.schema !== 'presslens.rir.v1' || !index.matches[match]) throw Error('Invalid RIR index');
      const meta = index.matches[match];
      const payload = meta.file ? await compressed(meta.file, meta.sha256).then(r => r.json()) : null;
      if (payload && payload.match !== match) throw Error('Reachability match identity mismatch');
      return {meta: meta.channels, payload};
    }).catch(() => ({meta: {}, payload: null})),""")
    return once(text, "    ...diagnostics,", """    ...diagnostics,
    rir: createReachability(rirInput.payload, rirInput.meta, mechanical.registry, danger.registry, primary),
    rirLabel: RIR_LABEL, rirDefinition: RIR_DEFINITION, rirOrigins: RIR_ORIGINS,""")


def patch_viewer(text):
    text = once(text, "function r13dActual(root", VIEWER_CARD + "function r13dActual(root")
    text = once(text, "Experimental reachability is not the scoring gate.",
                "Robust Interception Reachability describes individual physical reach across the four assumptions.")
    text = once(text, "r13dActualFormula(root,r,id,z,null);return;", "r13dReachability(root,r,id);r13dActualFormula(root,r,id,z,null);return;")
    start = text.index(" raw=v[3]==null?")
    stop = text.index(" const cov=v[4]", start)
    text = text[:start] + text[stop:]
    old = "for(let a of cards)r13dItem(root,a.id,a.label,a.raw,a.rank,a.desc,p=>{a.drill(p);r13dRankDetails(p,a.rank,r13dReferenceFull(x,ci,a.id),a.dir);if(['coverage','reachability'].includes(a.id))r13dNote(p,'A raw zero can rank above zero because other observations are also zero. Equal values receive midpoint ranks.');});"
    new = """for(let a of cards){
  if(a.id==='coverage')r13dReachability(root,r,id);
  r13dItem(root,a.id,a.label,a.raw,a.rank,a.desc,p=>{a.drill(p);r13dRankDetails(p,a.rank,r13dReferenceFull(x,ci,a.id),a.dir);if(a.id==='coverage')r13dNote(p,'A raw zero can rank above zero because other observations are also zero. Equal values receive midpoint ranks.');});
 }"""
    text = once(text, old, new)
    text = once(text, "'Interception reachability','Defensive coverage'", "PLFULL.rirLabel,'Defensive coverage'")
    return once(text, "for(const label of cards)r13dItem(root,label,label,'—',null,'Qualified measurement unavailable for this player and frame.',()=>{});",
                """for(const label of cards){
   if(label===PLFULL.rirLabel)r13dReachability(root,r,id);
   else r13dItem(root,label,label,'—',null,'Qualified measurement unavailable for this player and frame.',()=>{});
  }""")


def patch_dashboard(text):
    text = once(text, "const ACTUAL = [", """import {RIR_LABEL, RIR_DEFINITION, RIR_ORIGINS} from './rir-viewer.mjs';

const ACTUAL = [""")
    text = once(text, """['reachability', 'Interception reachability', '%', 1,
    'Average share of constructed interception trajectories reachable under the viewer’s experimental assumptions. Larger shares rank higher.']""",
      """['reachability', RIR_LABEL, '%', 1, RIR_DEFINITION]""")
    start, stop = text.index("async function load()"), text.index("function percentile(")
    text = text[:start] + """async function load() {
  const base = new URL('data/', location.href);
  async function request(file) {
    const response = await fetch(new URL(file, base));
    if (!response.ok) throw new Error('Defensive profile data unavailable');
    return response;
  }
  async function unzip(response) {
    return new Response(response.body.pipeThrough(new DecompressionStream('gzip'))).json();
  }
  const [original, rir] = await Promise.all([
    request('dashboard_defensive_profile.json.gz').then(unzip),
    request('rir_index.json').then(r => r.json()).then(async index => {
      if (index.schema !== 'presslens.rir.v1') throw Error('Invalid RIR index');
      const response = await request(index.player.file);
      const bytes = await response.arrayBuffer();
      const digest = [...new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))]
        .map(b => b.toString(16).padStart(2, '0')).join('');
      if (digest !== index.player.sha256) throw Error('Invalid RIR player data');
      return unzip(new Response(bytes));
    }).catch(() => ({matches: {}, channels: {}})),
  ]);
  return {...original, rir};
}

function aggregate(data, appearances, support) {
  const totals = data.fields.map(() => ({total: 0, ticks: 0}));
  const reachability = {total: 0, ticks: 0, channels: {}};
  for (const row of appearances) {
    const prefix = [support, row.framework, row.phase];
    const key = [...prefix, row.player_id].join('|');
    data.matches[row.match]?.[key]?.forEach(([total, ticks], i) => {
      totals[i].total += total;
      totals[i].ticks += ticks;
    });
    const profile = data.rir.matches[row.match]?.[key];
    if (!profile) continue;
    reachability.total += profile[0];
    reachability.ticks += profile[1];
    for (const channel of ['historical', 'anticipatory', 'spatial']) {
      const values = data.rir.channels[row.match]?.[[...prefix, channel, row.player_id].join('|')];
      if (!values) continue;
      const part = reachability.channels[channel] ??= {total: 0, ticks: 0};
      part.total += values[0];
      part.ticks += values[1];
    }
  }
  const results = Object.fromEntries(totals.map(({total, ticks}, i) =>
    [data.fields[i], {value: ticks ? total / ticks : null, ticks}]));
  const {total, ticks, channels} = reachability;
  results.reachability = {value: ticks ? total / ticks : null, ticks, channels};
  return results;
}

""" + text[stop:]
    text = once(text, """  const {value, ticks} = result;
  const reference = peers.map(peer => peer[id].value).filter(v => v != null);""",
        """  const {value, ticks, channels = {}} = result;
  const weights = Object.entries(channels).filter(([, part]) => part.ticks > 0);
  const reference = id === 'reachability'
    ? peers.map(peer => standardizedRIR(peer[id], weights)).filter(v => v != null)
    : peers.map(peer => peer[id].value).filter(v => v != null);""")
    text = once(text, "  return card;\n}", """  if (id === 'reachability' && ticks) {
    card.append(element('p', 'Percentiles compare eligible peers using the selected player’s channel exposure weights. Peers must have qualified evidence in every channel represented in the selected average. Extra peer channels are excluded. Phase and support filters still apply. The displayed average is unchanged; this is a descriptive, channel-standardized comparison.', 'note'));
    const list = element('ul');
    for (const [channel, {total, ticks}] of Object.entries(channels)) {
      const label = channel[0].toUpperCase() + channel.slice(1);
      list.append(element('li', `${label} · ${valueLabel(total / ticks, '%')} · ${(ticks / 10).toFixed(1)} s. ${RIR_ORIGINS[channel]}`));
    }
    card.append(list);
  }
  return card;
}""")
    text = once(text, "function percentile(", 'function standardizedRIR(peer, weights) {\n  if (!peer || !weights.length) return null;\n  let total = 0, ticks = 0;\n  for (const [channel, selected] of weights) {\n    const part = peer.channels?.[channel];\n    if (!part || !(part.ticks > 0) || !Number.isFinite(part.total)) return null;\n    total += selected.ticks * part.total / part.ticks;\n    ticks += selected.ticks;\n  }\n  return ticks ? total / ticks : null;\n}\n\n' + "function percentile(")
    text = once(text, "  let active, lastBasis, support, request, renderedPlayer;", """  for (const option of cohort.options) option.defaultSelected = option.value === 'all';
  cohort.value = 'all';
  let active, lastBasis, support, request, renderedPlayer;""")
    return once(text, "measurement.append(element('strong', valueLabel(value, unit, id === 'closing'))," ,
                "measurement.append(element('strong', id === 'reachability' && value > 0 && value < .00005 ? '<0.01%' : valueLabel(value, unit, id === 'closing')),")


def patch_guide(text):
    return once(text, '        <details><summary>What the evidence can support</summary>', GUIDE +
                '        <details><summary>What the evidence can support</summary>')


def apply(approved, target, evidence):
    need(approved != target and target.parent != approved, "Candidate must be separate from the approved release")
    need(not target.exists(), "Choose a new candidate name")
    need(not any((p / ".git").exists() for p in (target, *target.parents)), "Candidate data belong outside Git")
    need(not evidence.is_relative_to(target), "Use an independent scientific output directory")
    original = manifest((approved / "MANIFEST.sha256").read_bytes())
    need(all(hash_file(approved / entry) == digest for entry, digest in original.items()), "Approved manifest differs")
    subprocess.run(["cp", "-cR", str(approved), str(target)], check=True)
    for relative, patch in zip(PATCHES, (patch_adapter, patch_viewer, patch_dashboard, patch_guide), strict=True):
        base = (approved / relative).read_text()
        atomic(target / relative, patch(base).encode())
    atomic(target / "site/rir-viewer.mjs", (SOURCE / "rir-viewer.mjs").read_bytes())
    for path in (evidence / "data").glob("*"):
        subprocess.run(["cp", "-c", str(path), str(target / "site/data" / path.name)], check=True)
    for path in sorted(evidence.iterdir()):
        if path.is_file():
            atomic(target / "evidence/r65c" / path.name, path.read_bytes())
    for path in sorted(SOURCE.iterdir()):
        if path.is_file() and path.suffix in {".py", ".mjs", ".md", ".cpp"}:
            atomic(target / "rir_source" / path.name, path.read_bytes())
    preserve(approved, target)
    seal(target)
    print(target)


def preserve(approved, target):
    original = manifest((approved / "MANIFEST.sha256").read_bytes())
    allowed = set(PATCHES)
    changed = [entry for entry, digest in original.items() if hash_file(target / entry) != digest]
    need(set(changed) == allowed, f"Original release file differences: {changed}")
    data = [key for key in original if key.startswith("site/data/")]
    anchor = "site/viewer/PressLens_R21B_Viewer.html"
    need(original[anchor] == "ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201", "Canonical viewer differs")
    report = dict(approved_manifest_sha256=hash_file(approved / "MANIFEST.sha256"), approved_zip_sha256=PINS["approved"],
                  preserved_original_members=len(original) - len(changed), modified_original_members=changed,
                  preserved_data_members=len(data), canonical_viewer_sha256=original[anchor])
    write_json(target / "evidence/r65c/preservation.json", report)
    return report


def seal(target):
    files = sorted(path for path in target.rglob("*")
                   if path.is_file() and path.name not in {"MANIFEST.sha256", ".DS_Store"} and "__pycache__" not in path.parts)
    body = "".join(f"{hash_file(path)}  {path.relative_to(target)}\n" for path in files).encode()
    atomic(target / "MANIFEST.sha256", body)
    return hash_file(target / "MANIFEST.sha256")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--approved", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--science", type=Path, required=True)
    options = parser.parse_args()
    apply(options.approved.resolve(), options.candidate.resolve(), options.science.resolve())
