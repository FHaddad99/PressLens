#!/usr/bin/env python3
"""Stage the recovered final PressLens UX, preserve data and run its browser tests.
Run on the Mac holding the private release. Never writes to the source release.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ASSETS = ('guide.html', 'experience.css', 'guide.js', 'player-popover.js')
OBSOLETE = ('Green/red triangle: net creation/reopening over the previous certified 0.1 s edge. '
            'Blue bar: maintained restriction at its destination. No indicator when unavailable.')
VIEWER_PIN = 'ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201'

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def require(condition, message):
    if not condition:
        raise ValueError(message)

def verify_manifest(root):
    rows = {}
    for line in (root / 'MANIFEST.sha256').read_text().splitlines():
        sha, name = line.split('  ', 1)
        rel = Path(name)
        require(re.fullmatch(r'[0-9a-f]{64}', sha) and not rel.is_absolute() and '..' not in rel.parts and name not in rows, 'Invalid manifest entry: ' + name)
        p = root / rel
        require(p.is_file() and p.resolve().is_relative_to(root) and digest(p) == sha, 'Manifest mismatch: ' + name)
        rows[name] = sha
    require(rows, 'Empty manifest')
    return rows

def snapshot_data(root):
    data = root / 'site/data'
    require(data.is_dir(), 'Private site/data directory missing')
    return {str(p.relative_to(data)): digest(p) for p in sorted(data.rglob('*')) if p.is_file()}

def verify_ui(root):
    site = root / 'site'
    viewer = (site / 'viewer/match.html').read_text()
    dashboard = (site / 'analytics.html').read_text()
    home = (site / 'index.html').read_text()
    for name in ASSETS:
        require((site / name).is_file(), 'Missing shared UX asset: ' + name)
    for label, page in [('home', home), ('viewer', viewer), ('analytics', dashboard)]:
        require('/guide.js' in page and '/experience.css' in page, 'Guide is not connected to ' + label)
    require(OBSOLETE not in viewer, 'Obsolete pitch legend still present in shared viewer')
    require('/player-popover.js' in viewer and 'plPickMeasurementPlayer' in viewer, 'Measurement-table popover not wired')
    require('Suppression Intensity vs. Outperformance' in dashboard, 'Dashboard title was not updated')
    require('presslensAnalyticsHref' in (site / 'navigation.js').read_text(), 'Player navigation not wired')
    require(digest(site / 'viewer/PressLens_R21B_Viewer.html') == VIEWER_PIN, 'Original viewer reference changed')
    matches = json.loads((site / 'data/matches.json').read_text())
    require(len(matches) == 20, 'Expected exactly 20 matches in the unified catalogue')
    return sorted(matches)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path.home()/'Documents/PressLens_20_Match_Private')
    parser.add_argument('--source', type=Path, default=Path.home()/'Documents/GitHub/PressLens-Cup-2026/tools/fpedq/experience')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--stage-only', action='store_true', help='Skip browser tests; output remains unqualified')
    args = parser.parse_args()
    base, source, output = [p.expanduser().resolve() for p in (args.base, args.source, args.output)]
    require(base.is_dir() and source.is_dir(), 'Base or source directory does not exist')
    require(not output.exists() and not output.is_relative_to(base), 'Choose a new output directory outside the base')
    require(not any((p/'.git').exists() for p in (output, *output.parents)), 'Keep the private release outside Git')
    require(all((source / n).is_file() for n in (*ASSETS, 'build.py', 'verify.py')), 'Recovered experience source is incomplete')
    manifest_before = digest(base/'MANIFEST.sha256')
    base_rows = verify_manifest(base)
    before = snapshot_data(base)
    assets = [(base/'site'/n).is_file() for n in ASSETS]
    require(all(assets) or not any(assets), 'Partial UX detected; do not patch automatically. Report this result.')
    output.parent.mkdir(parents=True, exist_ok=True)
    if all(assets):
        verify_ui(base)
        # APFS clone where possible. Copying is private and does not edit the source release.
        if sys.platform == 'darwin':
            subprocess.run(['/bin/cp','-cR',str(base),str(output)],check=True)
            subprocess.run(['chflags','-R','nouchg',str(output)],check=True)
        else:
            shutil.copytree(base,output)
        action = 'existing UX copied; no reinjection'
    else:
        # The recovered builder checks the exact original 20-match manifest pin.
        subprocess.run([sys.executable,str(source/'build.py'),'--base',str(base),'--output',str(output)],check=True)
        action = 'recovered UX builder applied'
    # Include the source used for this build in the private reproduction release.
    destination = output/'unified_source/fpedq/experience'
    shutil.copytree(source,destination,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__','.DS_Store'))
    shutil.copy2(Path(__file__).resolve(),output/'final_acceptance.py')
    matches = verify_ui(output)
    require(all(digest(output/'site'/n)==digest(source/n) for n in ASSETS), 'Installed UX assets differ from the recovered source')
    after = snapshot_data(output)
    require(before == after, 'Scientific data files changed during UX staging')
    require(digest(base/'MANIFEST.sha256') == manifest_before, 'Base manifest changed')
    report = dict(status='STAGED_BROWSER_PENDING', action=action, base_manifest_sha256=manifest_before,
                  base_manifest_entries=len(base_rows), scientific_data_files_identical=len(before),
                  match_ids=matches, static_ui_checks='PASS', original_viewer_reference='PASS')
    receipt = output/'FINAL_ACCEPTANCE.json'
    def save():
        receipt.write_text(json.dumps(report,indent=2)+'\n')
    save()
    if not args.stage_only:
        try:
            subprocess.run([sys.executable,str(destination/'verify.py'),str(output)],check=True)
            evidence = output/'evidence/experience/browser.json'
            require(evidence.is_file(), 'Browser evidence missing')
            browser = json.loads(evidence.read_text())
            require(all(k in browser for k in ('guide','popovers','matches','historical_populations','dashboard_filters','mobile_home')), 'Incomplete browser evidence')
            require(len(browser['matches']) == 20, 'Browser evidence does not cover 20 matches')
            require(all(digest(output/'site'/name)==sha for name,sha in browser['runtime'].items()), 'Runtime changed after browser verification')
            report.update(status='PASS_UI_AND_DATA_PRESERVATION',browser_evidence=str(evidence.relative_to(output)),browser_evidence_sha256=digest(evidence))
        except Exception as e:
            report.update(status='BROWSER_VERIFICATION_FAILED',error=str(e));save()
            raise
    require(before == snapshot_data(output), 'Scientific data changed during browser testing')
    save()
    # Seal only after staging and any requested browser verification have completed.
    sys.path.insert(0,str(output/'dashboard_source'))
    from build_dashboard import manifest_release
    manifest_release(output)
    rows = verify_manifest(output)
    print(json.dumps(report,indent=2))
    print('Verified release manifest:',len(rows),'entries')
    print('Receipt:',receipt)
    print('Launch from:',output)

if __name__ == '__main__':
    main()
