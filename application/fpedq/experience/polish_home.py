#!/usr/bin/env python3
"""PressLens home-only polish. Run after the final UX build; no science changes."""
import argparse, hashlib, html, json, re, shutil, tempfile
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, parse_qs

MARK='presslens-home-polish-v1'
GROUPS=[('all','Development matches','Full existing qualified populations','Qualified suppression'),('evaluation','Frozen-model evaluation','Additional matches evaluated without refitting','Historical only'),('repeat','Repeat holdout','Separately evaluated historical population','Historical only'),('other','Additional matches','Tracking and tactical playback; suppression unavailable','Playback only')]
CSS='''
/* PressLens home only — canonical viewer and analytics are untouched. */
body{margin:0!important;max-width:none!important;padding:0!important;background:radial-gradient(ellipse at 85% 0%,#1b3639 0%,transparent 42%),#111c24!important;color:#e5edf0;font:16px/1.5 system-ui,-apple-system,BlinkMacSystemFont,sans-serif;min-height:100vh}
.pl-home{max-width:1180px;margin:auto;padding:42px 28px 56px;box-sizing:border-box}.pl-home *{box-sizing:border-box}.pl-home a{text-decoration:none}.pl-home a:focus-visible{outline:2px solid #8bd8b5;outline-offset:4px}.pl-home .mast{display:flex;align-items:center;justify-content:space-between;gap:16px;margin-bottom:26px}.pl-home .brand{display:flex;align-items:center;gap:11px;font-weight:750;font-size:21px;letter-spacing:-.6px}.pl-home .mark{display:grid;place-items:center;width:35px;height:35px;border:1px solid #4d8c79;background:#213c39;border-radius:9px;color:#a2e7c8}.pl-home .mast-note{font-size:11px;letter-spacing:1.8px;color:#9bb1b7;text-transform:uppercase}.pl-home .hero{position:relative;overflow:hidden;border:1px solid #35534f;border-radius:19px;background:linear-gradient(115deg,#1b3235,#14272f 70%);padding:32px;display:grid;grid-template-columns:minmax(0,1fr) 230px;gap:25px;align-items:center}.pl-home .eyebrow{font-size:11px;font-weight:700;letter-spacing:1.7px;text-transform:uppercase;color:#8bd8b5}.pl-home h1{font-size:clamp(32px,4.3vw,53px);line-height:1.04;letter-spacing:-1.8px;margin:12px 0;color:#eef7f3;max-width:650px}.pl-home .hero p{color:#b6c7cb;margin:0 0 20px;max-width:590px;font-size:15px}.pl-home .primary{display:inline-flex;align-items:center;gap:10px;padding:11px 16px;background:#8bd8b5;color:#142b28;font-weight:750;border-radius:8px}.pl-home .primary:hover{background:#a9edce}.pl-home .pitch{width:100%;opacity:.83}.pl-home .stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:15px 0 32px}.pl-home .stat{padding:15px 18px;border:1px solid #30464e;border-radius:11px;background:#17262f}.pl-home .stat strong{font-size:25px;color:#e7f4ef;display:block;line-height:1.2;font-variant-numeric:tabular-nums}.pl-home .stat span{font-size:12px;color:#a9bec4}.pl-home section{margin-top:28px}.pl-home .section-head{display:flex;align-items:baseline;gap:12px;justify-content:space-between;margin-bottom:10px}.pl-home h2{font-size:19px;letter-spacing:-.25px;margin:0}.pl-home .section-head small{color:#8faab2;font-size:12px}.pl-home .section-note{color:#a6bbc2;font-size:13px;margin:0 0 14px}.pl-home .matches{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,255px),1fr));gap:12px}.pl-home .matches li{margin:0;min-width:0}.pl-home .match{height:100%;display:flex;flex-direction:column;gap:13px;min-height:145px;padding:16px 17px;background:#192a33;border:1px solid #344b54;border-radius:12px;color:#e6f0f2;transition:background .15s,border-color .15s,transform .15s}.pl-home .match:hover{background:#223941;border-color:#70b59e;transform:translateY(-2px)}.pl-home .match-top,.pl-home .match-bottom{display:flex;align-items:center;justify-content:space-between;gap:8px}.pl-home .match-top{font-size:10px;letter-spacing:.8px;color:#94aab1;text-transform:uppercase}.pl-home .status{font-size:10px;letter-spacing:0;text-transform:none;white-space:nowrap;padding:3px 7px;border:1px solid #486860;border-radius:5px;color:#a6ddc4;background:#203a37}.pl-home [data-pop=evaluation] .status,.pl-home [data-pop=repeat] .status{border-color:#666042;background:#383426;color:#e6d39f}.pl-home [data-pop=other] .status{border-color:#50616a;background:#273640;color:#becbd0}.pl-home .teams{font-size:16px;font-weight:650;line-height:1.5;overflow-wrap:anywhere}.pl-home .versus{color:#8da5ad;font-size:11px;font-weight:500;margin:0 4px}.pl-home .match-bottom{margin-top:auto;color:#8bd8b5;font-size:12px;font-weight:650;border-top:1px solid #30464e;padding-top:10px}.pl-home .arrow{font-size:17px;line-height:1}.pl-home footer{margin-top:32px;padding-top:18px;border-top:1px solid #344950;color:#9ab1b8;font-size:12px}.pl-home footer a{color:#a5dfc6}.pl-home .mast-note{padding-right:0}#presslens-guide-open{top:12px;right:16px;min-height:30px;padding:4px 10px}
@media(max-width:650px){.pl-home{padding:52px 16px 32px}.pl-home .mast-note{display:none}.pl-home .hero{grid-template-columns:1fr;padding:22px}.pl-home .pitch{display:none}.pl-home .stats{gap:6px}.pl-home .stat{padding:12px 9px}.pl-home .stat strong{font-size:22px}.pl-home .stat span{font-size:11px}.pl-home .section-head{align-items:center}.pl-home h2{font-size:17px}.pl-home .matches{grid-template-columns:1fr 1fr}.pl-home .match{padding:12px;min-height:156px}.pl-home .match-top{flex-wrap:wrap}.pl-home .teams{font-size:14px}}@media(max-width:380px){.pl-home .matches{grid-template-columns:1fr}}@media(prefers-reduced-motion:reduce){.pl-home .match{transition:none}.pl-home .match:hover{transform:none}}
'''
PITCH='''<svg class="pitch" viewBox="0 0 240 155" aria-hidden="true"><rect x="5" y="5" width="230" height="145" rx="8" fill="#1a3938" stroke="#507c72"/><g stroke="#71978b" stroke-opacity=".65" fill="none"><path d="M15 15H225V140H15ZM120 15V140"/><circle cx="120" cy="77.5" r="22"/><path d="M15 47H48V108H15M225 47H192V108H225"/></g><g stroke="#a2dabe" stroke-width="1.6" stroke-dasharray="5 4" opacity=".8"><path d="M47 78L169 35M47 78L180 78M47 78L160 123"/></g><g fill="#e1c787"><circle cx="47" cy="78" r="6"/><circle cx="169" cy="35" r="5"/><circle cx="180" cy="78" r="5"/><circle cx="160" cy="123" r="5"/></g><g fill="#8bd8b5"><circle cx="91" cy="57" r="6"/><circle cx="115" cy="78" r="6"/><circle cx="100" cy="105" r="6"/></g><g fill="none" stroke="#8bd8b5" opacity=".35"><circle cx="91" cy="57" r="15"/><circle cx="115" cy="78" r="15"/><circle cx="100" cy="105" r="15"/></g></svg>'''
def req(ok,msg):
    if not ok: raise ValueError(msg)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()
def atomic(p,text):
    with tempfile.NamedTemporaryFile('w',encoding='utf-8',dir=p.parent,delete=False) as f:
        f.write(text); tmp=Path(f.name)
    tmp.chmod(0o644); tmp.replace(p)
def manifest(root):
    rows={}
    for line in (root/'MANIFEST.sha256').read_text().splitlines():
        h,n=line.split('  ',1); p=root/n
        req(re.fullmatch('[0-9a-f]{64}',h) and n not in rows and p.resolve().is_relative_to(root) and p.is_file() and digest(p)==h,'Manifest mismatch: '+n)
        rows[n]=h
    req(rows,'Empty manifest'); return rows
def render(source, records):
    req(MARK not in source,'Already polished')
    req(len(records)==20,'Expected 20-match catalogue')
    anchor=re.search(r'<h1>PressLens</h1>\s*<nav>.*?</nav>\s*<h2>Matches</h2>\s*<ul>(.*?)</ul>',source,re.S)
    req(anchor is not None,'Unexpected landing structure; no changes made')
    entries={}
    for href,label in re.findall(r'<li>\s*<a href="([^"]+)">(.*?)</a>.*?</li>',anchor.group(1),re.S):
        mid=parse_qs(urlsplit(html.unescape(href)).query).get('match',[None])[0]
        req(mid in records and mid not in entries and urlsplit(href).path=='viewer/match.html','Invalid/duplicate match link')
        r=records[mid]; req(html.unescape(label)==r['home']+' vs '+r['away'],'Team label mismatch: '+mid)
        entries[mid]=href
    req(set(entries)==set(records),'Missing match links')
    counts={g:sum(r['population']==g for r in records.values()) for g,*_ in GROUPS}
    req(counts=={'all':13,'evaluation':4,'repeat':1,'other':2},'Unexpected population breakdown')
    for mid,r in records.items(): req(r['measurements']=={'all':'qualified','evaluation':'partial','repeat':'partial','other':'unavailable'}[r['population']], 'Unexpected scientific status: '+mid)
    e=html.escape
    parts=['<main class="pl-home"><header class="mast"><div class="brand"><span class="mark" aria-hidden="true">PL</span>PressLens</div><span class="mast-note">Football defensive analytics</span></header>', '<div class="hero"><div><div class="eyebrow">Beyond the defensive event</div><h1>See the opportunities defenders take away.</h1><p>Explore how positioning, movement and collective coverage restrict passing options — from tactical replay to individual player evaluation.</p><nav><a class="primary" href="analytics.html">Player Analytics <span aria-hidden="true">↗</span></a></nav></div>'+PITCH+'</div>', '<div class="stats"><div class="stat"><strong>20</strong><span>Match viewers</span></div><div class="stat"><strong>18</strong><span>Matches with suppression data</span></div><div class="stat"><strong>2</strong><span>Suppression frameworks</span></div></div>']
    for pop,title,note,status in GROUPS:
        parts.append(f'<section data-pop="{pop}" aria-labelledby="home-{pop}"><div class="section-head"><h2 id="home-{pop}">{title}</h2><small>{counts[pop]} {"match" if counts[pop]==1 else "matches"}</small></div><p class="section-note">{note}</p><ul class="matches">')
        for mid,href in entries.items():
            r=records[mid]
            if r['population']!=pop: continue
            label=e(r['home']+' vs '+r['away'],quote=True)
            parts.append(f'<li><a class="match" href="{href}" aria-label="{label}"><span class="match-top"><span>Match {mid}</span><span class="status">{status}</span></span><span class="teams">{e(r["home"])}<span class="versus"> vs </span>{e(r["away"])}</span><span class="match-bottom">Open Match Viewer <span class="arrow" aria-hidden="true">→</span></span></a></li>')
        parts.append('</ul></section>')
    parts.append('<footer>PressLens · SkillCorner Analytics Cup 2.0<br>Measurement availability varies by match. Playback-only matches do not contain qualified suppression values.</footer></main>')
    result=source[:anchor.start()]+'\n'.join(parts)+source[anchor.end():]
    req(result.count('</style>')==1,'Unexpected home style structure')
    return result.replace('</style>','\n/* '+MARK+' */\n'+CSS+'</style>',1)
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,required=True);args=p.parse_args();root=args.release.expanduser().resolve();req(not any((x/'.git').exists() for x in (root,*root.parents)),'Keep private release outside Git')
    rows=manifest(root); home=root/'site/index.html'; old=home.read_text(); records=json.loads((root/'site/data/matches.json').read_text()); new=render(old,records)
    req('site/index.html' in rows,'Home not authenticated'); req('/guide.js' in new and '/experience.css' in new,'Final UX assets missing'); req('query=new URLSearchParams' in new,'Original routing missing')
    dest=root/'unified_source/fpedq/experience/polish_home.py'; receipt=root/'HOME_POLISH.json'; req(not dest.exists() and not receipt.exists(),'Polish already staged')
    backup=root.parent/(root.name+'_home_backup_'+datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S_%f')); backup.mkdir(); shutil.copy2(home,backup/'index.html'); shutil.copy2(root/'MANIFEST.sha256',backup/'MANIFEST.sha256')
    dest.parent.mkdir(parents=True,exist_ok=True)
    try:
        atomic(home,new); shutil.copy2(Path(__file__).resolve(),dest)
        for n,h in rows.items():
            if n!='site/index.html': req(digest(root/n)==h,'Unexpected file change: '+n)
        report={'status':'PASS_HOME_STATIC_BROWSER_PENDING','matches':20,'unchanged_manifest_payloads':len(rows)-1,'old_home_sha256':rows['site/index.html'],'new_home_sha256':digest(home),'backup':str(backup),'prior_browser_evidence':'Historical only; home changed and requires retest','rebuild_step':'Run this script after the experience build and sealing.'}
        atomic(receipt,json.dumps(report,indent=2)+'\n'); rows['site/index.html']=digest(home);rows[str(dest.relative_to(root))]=digest(dest);rows[receipt.name]=digest(receipt)
        atomic(root/'MANIFEST.sha256',''.join(f'{h}  {n}\n' for n,h in sorted(rows.items())))
        manifest(root)
    except Exception:
        shutil.copy2(backup/'index.html',home);shutil.copy2(backup/'MANIFEST.sha256',root/'MANIFEST.sha256');dest.unlink(missing_ok=True);receipt.unlink(missing_ok=True);raise
    print(json.dumps(report,indent=2));print('Refresh your existing local home page.')
if __name__=='__main__': main()
