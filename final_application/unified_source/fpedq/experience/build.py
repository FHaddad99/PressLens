"""Apply the shared PressLens UX to a verified private 20-match release."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
import sys


HERE = Path(__file__).resolve().parent
BASE_PIN = "96e978f1f360d985606777ed3861b9eb0cc2991cb6a800bbca2b402d18a11bee"
OBSOLETE = ("Green/red triangle: net creation/reopening over the previous certified 0.1 s edge. "
            "Blue bar: maintained restriction at its destination. No indicator when unavailable.")
ASSETS = ("guide.html", "experience.css", "guide.js", "player-popover.js")
GUIDE_TAGS = ('<link rel="stylesheet" href="/experience.css"><script defer src="/guide.js"></script>')


def once(value, old, new):
    if value.count(old) != 1:
        raise ValueError(f"Canonical UI anchor differs: {old[:100]}")
    return value.replace(old, new)


def inject(value, tags=GUIDE_TAGS):
    return once(value, "</title>", "</title>" + tags)


def help_button(topic, label):
    return (f'<button type="button" class="pl-topic-help" data-guide-topic="{topic}" '
            f'aria-label="{label}" aria-haspopup="dialog">?</button>')


def adapt_viewer(source):
    ui = inject(source, GUIDE_TAGS + '<script defer src="/player-popover.js"></script>')
    ui = once(ui, " " + OBSOLETE, "")
    ui = once(ui, 'Visualization legend</strong>',
              'Visualization legend</strong>' + help_button("frameworks", "Help with the suppression frameworks"))
    ui = once(ui, '<h3 id="dw-history-title">Pressing Points over match time</h3>',
              '<h3 id="dw-history-title">Pressing Points over match time' +
              help_button("time", "Help with rolling values and qualified exposure") + '</h3>')
    ui = once(ui, '<h2>Defensive suppression</h2>',
              '<h2>Defensive suppression' + help_button("metrics", "Help with APP, EPP and SAE") + '</h2>')

    ui = once(ui, "if(b)togglePlayerSelection(b.dataset.playerId,e.metaKey||e.ctrlKey);", "if(b)plPickMeasurementPlayer(b,e);")
    ui = once(ui, 'function plMarkSelectedRow(tr,id){', 'function plMarkSelectedRow(tr,id){tr.tabIndex=0;')
    ui = once(ui, 'plMarkSelectedRow(tr,id);tr.append(name);', 'tr.dataset.playerId=id;plMarkSelectedRow(tr,id);tr.append(name);')
    ui = once(ui, "for(const p of plPhaseKeys){const tr=document.createElement('tr');qcell(tr,selectionLabel(id));",
              "for(const p of plPhaseKeys){const tr=document.createElement('tr');"
              "tr.dataset.playerId=id;tr.dataset.measurementPhase=p;plMarkSelectedRow(tr,id);qcell(tr,selectionLabel(id));")
    selection = ('for(const bodyId of ["sae-body","lr-detail-body"]){$(bodyId).addEventListener("click",'
                 'e=>{const row=e.target.closest("tr[data-player-id]");if(row&&$(bodyId).contains(row))'
                 'togglePlayerSelection(row.dataset.playerId,e.metaKey||e.ctrlKey)})}')
    ui = once(ui, selection, '''function plPickMeasurementPlayer(row,event,select=true){
 const id=String(row.dataset.playerId),table=row.closest('#rank-rows,tbody').id,phase=row.dataset.measurementPhase;
 if(select)togglePlayerSelection(id,event.metaKey||event.ctrlKey);
 const team=plDisplayTeam(id);
 window.presslensOpenPlayerPopover?.({id,table,phase,name:names[id]||id,team:team===0?D.home:team===1?D.away:'',
   position:playerRoles[id]?.name||playerRoles[id]?.acronym,keyboard:event.type==='keydown'||event.detail===0});
}
for(const id of ['sae-body','lr-detail-body','live-three-body','pl-phase-body']){
 const table=$(id);
 if(!table)continue;
 const pick=e=>{const row=e.target.closest('tr[data-player-id]');if(row&&table.contains(row))plPickMeasurementPlayer(row,e,id!=='pl-phase-body');};
 table.addEventListener('click',pick);
 table.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&!e.repeat&&e.target.matches('tr[data-player-id]')){e.preventDefault();pick(e);}});
}''')
    ui = once(ui, 'function clearPlayerSelection(){selectedPlayers.clear();',
              'function clearPlayerSelection(){window.presslensClosePlayerPopover?.();selectedPlayers.clear();')
    return once(ui, 'function togglePlayerSelection(id,multi=false){id=String(id);',
                'function togglePlayerSelection(id,multi=false){window.presslensClosePlayerPopover?.();id=String(id);')


def adapt_dashboard(source):
    ui = inject(source)
    ui = once(ui, "<h2>Suppression volume vs outperformance</h2>",
              "<h2>Suppression Intensity vs. Outperformance" +
              help_button("analytics", "Help with Average APP and Average SAE") + "</h2>")
    return once(ui, "<h2>Mechanical vs danger-weighted SAE</h2>",
                "<h2>Mechanical vs danger-weighted SAE" +
                help_button("support", "Help with native and matched support") + "</h2>")


def adapt_navigation(source):
    ui = once(source, "    document.addEventListener('click', event => {",
              '''    function analyticsDestination(state, preferred) {
      const dest = new URL('analytics.html', home);
      const players = preferred ? [preferred, ...state.players.filter(id => id !== preferred)] : state.players;
      dest.search = new URLSearchParams({match, period: state.period, frame: state.frame, players: players.join(',')});
      if (preferred) dest.searchParams.set('player', preferred);
      if (state.framework) dest.searchParams.set('framework', state.framework);
      return dest;
    }
    window.presslensAnalyticsHref = preferred => analyticsDestination(saveState(), preferred).href;
    document.addEventListener('click', event => {''')
    ui = once(ui, "#pl-analytics-nav, #pl-player-analytics", "#pl-analytics-nav, #pl-player-analytics, [data-analytics-player]")
    return once(ui, '''      const dest = new URL('analytics.html', home);
      dest.search = new URLSearchParams({match, period: state.period, frame: state.frame, players: state.players.join(',')});
      if (state.framework) dest.searchParams.set('framework', state.framework);''',
                "      const dest = analyticsDestination(state, target.dataset.analyticsPlayer);")


def release(base, target):
    if target.exists() or any((p / ".git").exists() for p in (target, *target.parents)):
        raise ValueError("Use a new private release path outside Git")
    pin = hashlib.sha256((base / "MANIFEST.sha256").read_bytes()).hexdigest()
    if pin != BASE_PIN:
        raise ValueError("Base differs from the approved 20-match release")
    subprocess.run(["shasum", "-a", "256", "-c", "--quiet", "MANIFEST.sha256"], cwd=base, check=True)
    subprocess.run(["/bin/cp", "-cR", str(base), str(target)], check=True)
    subprocess.run(["chflags", "-R", "nouchg", str(target)], check=True)
    site = target / "site"
    for name, change in (("index.html", inject), ("viewer/match.html", adapt_viewer),
                         ("analytics.html", adapt_dashboard), ("navigation.js", adapt_navigation)):
        original = (site / name).read_text(encoding="utf-8")
        result = change(original)
        if name.endswith(".html"):
            styles = re.compile(r"<style\b[^>]*>.*?</style>", re.S)
            if styles.findall(original) != styles.findall(result):
                raise ValueError(f"Canonical rules changed: {name}")
        (site / name).write_text(result, encoding="utf-8")
    for name in ASSETS:
        shutil.copyfile(HERE / name, site / name)
    sys.path.insert(0, str(base / "dashboard_source"))
    from build_dashboard import manifest_release
    manifest_release(target)
    print(target, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    release(args.base.resolve(), args.output.resolve())
