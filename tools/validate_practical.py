#!/usr/bin/env python3
"""Read-only exploratory external criterion validation, frozen R66V6."""
import argparse, csv, gzip, hashlib, json, math
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.stats import spearmanr, pearsonr
MANIFEST='51927374e914c611d28aa59df00e6435cd77d15faea48121449b52a9f059f99b'
BASES=('mechanical','danger'); CHANNELS=('historical','anticipatory','spatial')
WINDOWS=((-30,-20),(-20,-10),(-10,0)); METRICS=('APP','EPP','SAE')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def require(x,msg):
    if not x: raise ValueError(msg)
def number(x):
    try:
        x=float(x); return x if math.isfinite(x) else None
    except (TypeError,ValueError): return None
def association(rows,x,y):
    pairs=[(r[x],r[y]) for r in rows if r.get(x) is not None and r.get(y) is not None]
    a=np.asarray(pairs); n=len(a)
    if n<4 or np.ptp(a[:,0])==0 or np.ptp(a[:,1])==0: return dict(n=n,pearson=None,spearman=None)
    return dict(n=n,pearson=float(pearsonr(*a.T).statistic),spearman=float(spearmanr(*a.T).statistic))
def paired(rows,x,y):
    groups=defaultdict(list)
    for r in rows:
        if r.get(x) is not None and r.get(y) is not None: groups[r['match']].append(r)
    pairs=[(g[0][x]-g[1][x],g[0][y]-g[1][y]) for g in groups.values() if len(g)==2]
    if len(pairs)<4:return dict(n_matches=len(pairs),p_sign_flip=None)
    a=np.array(pairs); z=a[:,0]*a[:,1]; obs=abs(z.sum()); rng=np.random.default_rng(20261217)
    sims=np.abs(rng.choice([-1,1],size=(20000,len(z)))@z)
    den=np.linalg.norm(a[:,0])*np.linalg.norm(a[:,1]); return dict(n_matches=len(z),within_match_centered_r=float(z.sum()/den) if den else None,p_sign_flip=float((1+(sims>=obs-1e-12).sum())/20001) if den else None)
def windows(edges,anchor):
    out=[]
    for lo,hi in WINDOWS:
        # Edge endpoint strictly before anchor; require both endpoints in interval.
        vals=[edges[f] for f in range(anchor+lo*10+1,anchor+hi*10) if f in edges]
        s=len(vals)*.1
        out.append(dict(seconds=s,APP=float(np.mean([v[0] for v in vals])) if s else None,EPP=float(np.mean([v[1] for v in vals])) if s else None,SAE=float(np.mean([v[0]-v[1] for v in vals])) if s else None))
    return out
def summarize_goals(events):
    out={}
    for b in BASES:
        g=[e for e in events if e['basis']==b and e['control'] is not None]
        out[b]=dict(eligible_goals=len(g),matches=len({e['match'] for e in g}),bins=[])
        for i,w in enumerate(WINDOWS):
            out[b]['bins'].append(dict(window=w,**{m:{'goal_mean':float(np.mean([e['windows'][i][m] for e in g])) if g else None,'control_mean':float(np.mean([e['control'][i][m] for e in g])) if g else None} for m in METRICS}))
        for m in ('APP','SAE'):
            ds=defaultdict(list)
            for e in g:ds[e['match']].append((e['windows'][2][m]-e['windows'][0][m])-(e['control'][2][m]-e['control'][0][m]))
            v=np.array([np.mean(x) for x in ds.values()]); rng=np.random.default_rng(20261217)
            out[b][m+'_change_difference']=dict(match_equal_mean=float(v.mean()) if len(v) else None,bootstrap_95=list(map(float,np.quantile(rng.choice(v,(4000,len(v)),replace=True).mean(axis=1),[.025,.975]))) if len(v)>=4 else None)
    return out
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,default=Path.home()/'Documents/PressLens_R69F28B_Verification/private_release');p.add_argument('--raw',type=Path,default=Path.home()/'Documents/GitHub/PressLens-Cup-2026/SkillCorner_opendata_soccer/data');p.add_argument('--output',type=Path,default=Path.home()/'Downloads/PressLens_R69F32V_Validation.json');a=p.parse_args()
    require(not a.output.exists(),'Output exists; choose a new --output');root=a.release;data=root/'site/data';require(sha(root/'MANIFEST.sha256')==MANIFEST,'Frozen manifest mismatch');pins=dict((n,h) for h,n in (l.split('  ',1) for l in (root/'MANIFEST.sha256').read_text().splitlines()))
    def checked(path):
        require(sha(path)==pins.get(str(path.relative_to(root))),f'Frozen payload mismatch: {path}');return read(path)
    meta=checked(data/'matches.json'); idx=checked(data/'index.json')['matches']; team=checked(data/'team_r66.json.gz'); rows=[]; events=[]; excluded=[]; raw_audit={}
    files=defaultdict(list)
    if a.raw.exists():
        for path in a.raw.rglob('*_dynamic_events.csv'):files[path.name.split('_')[0]].append(path)
    for mid,m in meta.items():
        print('Match',mid,flush=True); outcome=checked(data/m['outcomes']['file']); final=outcome['final']; goals=[g for g in outcome['goals'] if isinstance(g.get('frame'),int) and isinstance(g.get('period'),int) and g.get('team') in (0,1)]; require(len({(g['period'],g['frame'],g['team']) for g in goals})==len(goals),'Duplicate goal anchors')
        ids=[str(m['home_id']),str(m['away_id'])]; raw_audit[mid]={'goal_anchors':len(goals),'final':final,'unanchored_goal_count':sum(final)-len(goals)}
        benchmarks=[{},{}]; candidates=files[mid]; overlay=data/(mid+'_viewer.json.gz'); expected=None
        if overlay.exists():expected=checked(overlay).get('source',{}).get('dynamic_events')
        selected=next((f for f in candidates if expected and sha(f)==expected),None)
        raw_audit[mid]['dynamic_events']='hash_matched' if selected else 'unavailable_or_unverified'
        if selected:
            with selected.open(encoding='utf-8-sig',newline='') as f:
                reader=csv.DictReader(f); fields=reader.fieldnames or []; raw_audit[mid]['benchmark_columns']=[x for x in fields if 'epv' in x.lower() or 'xg' in x.lower() or 'threat' in x.lower() or 'expected_goal' in x.lower()]; possessions=[r for r in reader if r.get('event_type')=='player_possession']
            require(len({(r['period'],r['event_id']) for r in possessions})==len(possessions),'Duplicate possession IDs')
            for t in (0,1):
                opp=[r for r in possessions if r.get('team_id')==ids[1-t]]; shots=[r for r in opp if r.get('end_type')=='shot']; b=benchmarks[t]; b.update(opponent_player_possessions=len(opp),shots_against=len(shots),shots_per_100_player_possessions=100*len(shots)/len(opp) if opp else None)
                for field in ('possession_epv_for_start','possession_epv_for_end','possession_epv_delta_for'):
                    v=[number(r.get(field)) for r in opp]; v=[x for x in v if x is not None]; b[field+'_n']=len(v); b[field+'_mean']=float(np.mean(v)) if v else None
        regs=defaultdict(dict)
        for ch,co in idx[mid]['channels'].items():
            if ch not in CHANNELS:continue
            rgs={b:checked(data/co[b]['file']) for b in BASES if co.get(b,{}).get('status')=='available'}
            for b,reg in rgs.items():
                for key,r in reg.items():
                    if not r['edge']:continue
                    period,frame=map(int,key.split('|'));prev=reg[f'{period}|{frame-1}'];require(prev['team']==r['team'] and prev['players']==r['players'] and prev['channel']==r['channel']==ch,'Edge continuity');require(len(r['players'])==len(set(r['players']))==len(r['instant'])==len(prev['instant'])==11,'Roster mismatch')
                    other=rgs.get('danger' if b=='mechanical' else 'mechanical',{});o=other.get(key);op=other.get(f'{period}|{frame-1}');matched=bool(o and o['edge']);
                    if matched:require(op and o['team']==r['team'] and o['players']==r['players'] and op['players']==prev['players'] and op['team']==prev['team'],'Matched support mismatch')
                    v=tuple(.5*math.fsum(x[j] for z in (prev,r) for x in z['instant']) for j in (0,1));require(all(math.isfinite(x) for x in v),'Nonfinite edge')
                    for support in ('native','matched') if matched else ('native',):
                        dest=regs[(b,support,r['team'],period)];require(frame not in dest,'Duplicate edge');dest[frame]=v
        for t in (0,1):
            for support in ('native','matched'):
                row=dict(match=mid,team=ids[t],population=m['population'],support=support,goals_against=final[1-t],**benchmarks[t]); valid=True
                for b in BASES:
                    v=[v for (bb,ss,tt,pp),d in regs.items() if (bb,ss,tt)==(b,support,t) for v in d.values()]; sec=len(v)*.1; row[b+'_seconds']=sec
                    reference=[r for r in team['rows'] if list(map(str,r['key']))==[mid,ids[t],b,support] and r['phase']=='All phases'];require(len(reference)==bool(sec),'Aggregate cohort mismatch')
                    if sec:
                        rr=reference[0]; sums=np.sum(v,axis=0)*.1;require(abs(rr['seconds']-sec)<1e-7 and abs(rr['app']-sums[0])<1e-6 and abs(rr['epp']-sums[1])<1e-6,'Frozen team aggregation mismatch');row.update({b+'_APP':float(sums[0]/sec),b+'_EPP':float(sums[1]/sec),b+'_SAE':float((sums[0]-sums[1])/sec)})
                    else:valid=False
                if valid:rows.append(row)
        # Matched framework edges only; pre-goal window coverage >=2s per bin.
        for g in goals:
            t=1-g['team'];period=g['period'];anchor=g['frame']; kind=str(g.get('goal_type',g.get('type',g.get('source_action','unknown')))).lower()
            if any(x in kind for x in ('penalty','own_goal','own goal','disallowed','missed')):excluded.append(dict(match=mid,frame=anchor,reason=kind));continue
            ed=regs[('mechanical','matched',t,period)]; dw=regs[('danger','matched',t,period)]; require(set(ed)==set(dw),'Matched frame sets differ'); w=windows(ed,anchor)
            if min(x['seconds'] for x in w)<2:excluded.append(dict(match=mid,frame=anchor,reason='insufficient matched pre-goal exposure',seconds=[x['seconds'] for x in w]));continue
            # Deterministic non-overlapping 30s grid, same team/period; all goals excluded +/-60s.
            candidates=[]
            for c in range(min(ed)+300,max(ed)+1,300):
                if any(h['period']==period and abs(h['frame']-c)<600 for h in goals):continue
                cw=windows(ed,c)
                if min(x['seconds'] for x in cw)<2:continue
                dist=sum(abs(x['seconds']-y['seconds']) for x,y in zip(w,cw));
                if max(abs(x['seconds']-y['seconds']) for x,y in zip(w,cw))<=2:candidates.append((dist,c))
            control=min(candidates)[1] if candidates else None
            for b,d in zip(BASES,(ed,dw)):events.append(dict(match=mid,population=m['population'],basis=b,period=period,frame=anchor,kind=kind,windows=windows(d,anchor),control_frame=control,control=windows(d,control) if control is not None else None))
    outcomes=['goals_against','shots_against','shots_per_100_player_possessions','possession_epv_for_end_mean','possession_epv_delta_for_mean']; results={}
    for support in ('matched','native'):
        for scope in ('all','development','evaluation','repeat'):
            sub=[r for r in rows if r['support']==support and (scope=='all' or r['population']=={'development':'all','evaluation':'evaluation','repeat':'repeat'}[scope])]; results[support+'_'+scope]={}
            for b in BASES:
                for m in ('APP','SAE'):
                    for y in outcomes:
                        x=b+'_'+m;results[support+'_'+scope][x+'__'+y]=dict(**association(sub,x,y),paired=paired(sub,x,y))
    report=dict(status='EXPLORATORY_VALIDATION_COMPLETE',manifest=MANIFEST,team_rows=rows,associations=results,goal_events=events,goal_exclusions=excluded,goal_summary=summarize_goals(events),raw_audit=raw_audit,limitations=['Whole-match outcomes vs qualified defensive subsets, not causal or full coverage.','EPV is not xG or xT; player-possession events are not team possessions. No verified xG/xT fields assumed.','EPV may share information with danger valuation, not independent proof.','Within-match sign-flip p values exploratory, assume exchangeability, repeated teams and multiple tests limit inference.','Goal control matches exposure only, not location, phase or score state; annotation may not identify all penalties/own goals. No post-goal inference.','No refit or production modifications.'])
    with a.output.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
    print('Saved',a.output,flush=True)
if __name__=='__main__':main()
