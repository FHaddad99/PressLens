#!/usr/bin/env python3
"""Exploratory frozen PressLens lagged player-possession validation; no model refit."""
import argparse,csv,gzip,hashlib,json,math
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
from scipy.stats import t as student_t
MANIFEST='51927374e914c611d28aa59df00e6435cd77d15faea48121449b52a9f059f99b'
BASES=('mechanical','danger'); CHANNELS=('historical','anticipatory','spatial')
METRICS=('mechanical_APP','danger_APP','mechanical_SAE','danger_SAE')
Y=('epv_delta','shot_5s','shot_10s','team_change_5s','team_change_10s')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def req(ok,msg):
    if not ok:raise ValueError(msg)
def num(x):
    try:
        x=float(x);return x if math.isfinite(x) else None
    except (ValueError,TypeError):return None
def integer(x):
    v=num(x);return int(v) if v is not None and v.is_integer() else None
def read(p):return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def prefix(edges,start):
    # Edge endpoints strictly earlier than the landmark. Require >= 1 s of 1.9 s.
    vv=[edges[f] for f in range(start-19,start) if f in edges]
    if len(vv)<10:return None
    a=np.mean(vv,axis=0);return (len(vv)*.1,*map(float,a))
def future(seq,i,h):
    """Shot or observed opponent change before horizon, censor unknown gaps.
    Stop after shot/team change; competing event is known zero for other endpoint.
    Shot timestamp is the provider possession end frame proxy.
    """
    t=seq[i]['start']+h*10; team=seq[i]['team']
    for j in range(i,len(seq)):
        r=seq[j]
        if r['team']!=team:return (0,1)
        if r['end']>t:return (0,0)
        if r['end_type']=='shot':return (1,0)
        if r['end']==t:return (0,0)
        if j+1==len(seq):return (None,None)
        n=seq[j+1]
        if n['start']<r['end'] or n['start']-r['end']>10:return (None,None)
        if n['start']>t:return (None,None)
        # Do not bridge restart types other than explicitly ordinary play.
        if n['start_type'] not in ('pass','carry','dribble','reception','ball_recovery','interception','tackle','duel','loose_ball','receive','recovery','touch','control','received_pass','pass_reception',''):
            return (None,None)
        if n['team']!=team:return (0,1)
    return (None,None)
def design(rows,phase_levels):
    # Coordinates in provider convention; team/period fixed effects for inference.
    return np.array([[1,r['epv_start'],r['x'],r['y'],r['x']**2,r['y']**2,r['coverage'],*[float(r['phase']==p) for p in phase_levels[1:]]] for r in rows],float)
def fit(X,y):return np.linalg.lstsq(X,y,rcond=1e-10)[0]
def estimate(rows,outcome,metrics):
    rr=[r for r in rows if all(r.get(k) is not None for k in (outcome,'epv_start','x','y')) and r['phase']!='']
    groups=sorted({r['match'] for r in rr}); n=len(rr); G=len(groups)
    out={'n':n,'matches':G,'outcome_mean':float(np.mean([r[outcome] for r in rr])) if n else None}
    if n<50 or G<5:return dict(out,status='insufficient_support')
    y=np.array([r[outcome] for r in rr]);
    if np.ptp(y)==0:return dict(out,status='constant_outcome')
    phases=sorted({r['phase'] for r in rr}); X=design(rr,phases); V=np.array([[r[k]/10 for k in metrics] for r in rr]); ids=np.array([r['match'] for r in rr]);
    # Fixed effects for match x defending team x period; eliminate by within transformation.
    cells=defaultdict(list)
    for i,r in enumerate(rr):cells[(r['match'],r['team'],r['period'])].append(i)
    W=np.column_stack([X[:,1:],V]); z=y.copy()
    W = W.astype(float, copy=True)
    z = z.astype(float, copy=True)
    for ix in cells.values():W[ix]-=W[ix].mean(axis=0);z[ix]-=z[ix].mean()
    coef=fit(W,z); rank=int(np.linalg.matrix_rank(W)); residual=z-W@coef; df=n-len(cells)-rank
    if df<=0:return dict(out,status='insufficient_residual_df')
    bread=np.linalg.pinv(W.T@W,rcond=1e-10); scores=np.array([W[ids==g].T@residual[ids==g] for g in groups]); cov=bread@(scores.T@scores)@bread*(G/(G-1))*((n-1)/df)
    est={}; crit=student_t.ppf(.975,G-1)
    for j,m in enumerate(metrics,start=W.shape[1]-len(metrics)):
        # Check estimability in singular designs.
        unit=np.eye(W.shape[1])[j]; estimable=np.linalg.norm(unit-bread@(W.T@W)@unit)<1e-5
        se=float(np.sqrt(max(0,cov[j,j]))); b=float(coef[j]); est[m]=dict(beta_per_10pp=b,se=se,ci95=[b-crit*se,b+crit*se],p=float(2*student_t.sf(abs(b/se),G-1)) if se>0 else None) if estimable else {'status':'not_estimable'}
    # Truly held-match predictions use no match/team dummy, train-derived phase columns and scaling.
    folds=[]
    for g in groups:
        tr=ids!=g; te=~tr; train=[r for r,k in zip(rr,tr) if k]; test=[r for r,k in zip(rr,te) if k]; ph=sorted({r['phase'] for r in train}); A=design(train,ph); B=design(test,ph)
        # Standardize continuous covariates on training only; no tuning.
        mu=A[:,1:7].mean(0); sd=A[:,1:7].std(0);sd[sd<1e-10]=1;A[:,1:7]=(A[:,1:7]-mu)/sd; B[:,1:7]=(B[:,1:7]-mu)/sd
        a=B@fit(A,y[tr]); b=np.column_stack([B,V[te]])@fit(np.column_stack([A,V[tr]]),y[tr]);
        if outcome!='epv_delta':a=np.clip(a,0,1);b=np.clip(b,0,1)
        folds.append(dict(match=g,n=int(te.sum()),baseline_mse=float(np.mean((y[te]-a)**2)),augmented_mse=float(np.mean((y[te]-b)**2))))
    return dict(out,status='exploratory',coefficients=est,rank=rank,fixed_effect_cells=len(cells),held_match_folds=folds,match_equal_baseline_mse=float(np.mean([f['baseline_mse'] for f in folds])),match_equal_augmented_mse=float(np.mean([f['augmented_mse'] for f in folds])))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--release',type=Path,default=Path.home()/'Documents/PressLens_R69F28B_Verification/private_release');p.add_argument('--raw',type=Path,default=Path.home()/'Documents/GitHub/PressLens-Cup-2026/SkillCorner_opendata_soccer/data');p.add_argument('--output',type=Path,default=Path.home()/'Downloads/PressLens_R69F32V2_Possessions.json');a=p.parse_args();req(not a.output.exists(),'Choose unused output');root=a.release; data=root/'site/data';req(sha(root/'MANIFEST.sha256')==MANIFEST,'Manifest mismatch');pins={n:h for h,n in (l.split('  ',1) for l in (root/'MANIFEST.sha256').read_text().splitlines())}
    def checked(path):req(sha(path)==pins.get(str(path.relative_to(root))),f'Payload mismatch {path}');return read(path)
    meta=checked(data/'matches.json'); idx=checked(data/'index.json')['matches']; files=defaultdict(list)
    for path in a.raw.rglob('*_dynamic_events.csv'):files[path.name.split('_')[0]].append(path)
    rows=[]; audit={}
    for mid,m in meta.items():
        print('Match',mid,flush=True); overlay=data/(mid+'_viewer.json.gz'); expected=checked(overlay).get('source',{}).get('dynamic_events') if overlay.exists() else None; selected=next((f for f in files[mid] if expected and sha(f)==expected),None); au=audit[mid]={'population':m['population'],'dynamic_events_sha256':expected,'status':'unverified_or_unavailable'}
        if not selected:continue
        with selected.open(encoding='utf-8-sig',newline='') as f:reader=csv.DictReader(f); fields=reader.fieldnames or []; raw=list(reader)
        needed={'event_type','event_id','team_id','period','frame_start','frame_end','end_type','x_start','y_start','team_out_of_possession_phase_type','possession_epv_for_start'}; au['missing_fields']=sorted(needed-set(fields));
        au['xthreat_field_coverage']={k:dict(Counter(r['event_type'] for r in raw if num(r.get(k)) is not None)) for k in ('xthreat','player_targeted_xthreat','affected_line_breaking_passing_option_xthreat')}
        if au['missing_fields']:au['status']='schema_unqualified';continue
        ids=[str(m['home_id']),str(m['away_id'])]; seqs=defaultdict(list); counts=Counter(); pp=[r for r in raw if r['event_type']=='player_possession'];req(len({(r['period'],r['event_id']) for r in pp})==len(pp),'Duplicate possession IDs')
        for r in pp:
            st,en,period=map(integer,(r['frame_start'],r['frame_end'],r['period']));
            if st is None or en is None or en<st or period is None or r['team_id'] not in ids:counts['invalid_event']+=1;continue
            seqs[period].append(dict(start=st,end=en,team=ids.index(r['team_id']),period=period,event_id=r['event_id'],end_type=r['end_type'].lower(),start_type=r.get('start_type','').lower(),phase=r['team_out_of_possession_phase_type'],x=num(r['x_start']),y=num(r['y_start']),epv_start=num(r['possession_epv_for_start']),epv_end=num(r.get('possession_epv_for_end'))))
        au['start_types']=dict(Counter(r['start_type'] for q in seqs.values() for r in q));au['end_types']=dict(Counter(r['end_type'] for q in seqs.values() for r in q)); edges=defaultdict(dict)
        for ch,co in idx[mid]['channels'].items():
            if ch not in CHANNELS or not all(co.get(b,{}).get('status')=='available' for b in BASES):continue
            mech,dang=[checked(data/co[b]['file']) for b in BASES]
            for key,r in mech.items():
                o=dang.get(key)
                if not r['edge'] or not o or not o['edge']:continue
                period,frame=map(int,key.split('|')); pk=f'{period}|{frame-1}'; prev=mech[pk]; op=dang[pk];req(all(z['team']==r['team'] and z['players']==r['players'] and z['channel']==ch and len(z['instant'])==len(set(z['players']))==11 for z in (r,o,prev,op)),'Matched edge identity')
                v=[]
                for q,s in ((r,prev),(o,op)):
                    app,epp=[.5*math.fsum(x[j] for z in (q,s) for x in z['instant']) for j in (0,1)];v.extend([app,app-epp])
                req(all(math.isfinite(x) for x in v),'Nonfinite'); dest=edges[(period,r['team'])];req(frame not in dest,'Duplicate edge');dest[frame]=(v[0],v[2],v[1],v[3])
        # Reconcile matched edge totals against authenticated team analytics.
        team=checked(data/'team_r66.json.gz');
        for t in (0,1):
            vals=[v for (per,tt),d in edges.items() if tt==t for v in d.values()];
            for b,k in zip(BASES,(0,1)):
                refs=[r for r in team['rows'] if list(map(str,r['key']))==[mid,ids[t],b,'matched'] and r['phase']=='All phases'];req(len(refs)==bool(vals),'Aggregate cohort mismatch')
                if vals:
                    q=refs[0]; app=math.fsum(v[k] for v in vals)*.1;sae=math.fsum(v[k+2] for v in vals)*.1;req(abs(q['seconds']-len(vals)*.1)<1e-7 and abs(q['app']-app)<1e-6 and abs(q['epp']-(app-sae))<1e-6,'Aggregate mismatch')
        for period,seq in seqs.items():
            seq.sort(key=lambda r:(r['start'],r['end'],r['event_id']))
            for i,r in enumerate(seq):
                counts['valid_event']+=1; st=r['start'];t=1-r['team']; v=prefix(edges[(period,t)],st)
                if v is None:counts['low_prior_coverage']+=1;continue
                # Prior window must lie in the same attacking team's immediately preceding player possession(s),
                # with no intervening opposing event or unsupported gap >1s. Do not infer continuity across restarts.
                if i==0 or seq[i-1]['team']!=r['team'] or not 0<=st-seq[i-1]['end']<=10 or seq[i-1]['start']>st-20 or seq[i-1]['end_type']=='shot':counts['prior_continuity_unqualified']+=1;continue
                epv=(r['epv_end']-r['epv_start']) if r['epv_start'] is not None and r['epv_end'] is not None and r['end']<=st+100 else None
                s5,c5=future(seq,i,5);s10,c10=future(seq,i,10)
                rows.append(dict(match=mid,team=ids[t],population=m['population'],period=period,coverage=v[0],**dict(zip(METRICS,v[1:])),epv_start=r['epv_start'],x=r['x'],y=r['y'],phase=r['phase'],epv_delta=epv,shot_5s=s5,shot_10s=s10,team_change_5s=c5,team_change_10s=c10));counts['eligible']+=1
        au.update(status='processed',counts=dict(counts),outcome_counts={y:sum(r[y] is not None for r in rows if r['match']==mid) for y in Y})
    results={}
    for scope in ('development','evaluation','repeat','all'):
        rr=[r for r in rows if scope=='all' or r['population']=={'development':'all','evaluation':'evaluation','repeat':'repeat'}[scope]];results[scope]={}
        for y in Y:
            results[scope][y]={m:estimate(rr,y,[m]) for m in METRICS};results[scope][y]['joint_APP']=estimate(rr,y,list(METRICS[:2]));results[scope][y]['joint_SAE']=estimate(rr,y,list(METRICS[2:]))
    report=dict(status='EXPLORATORY_LAGGED_VALIDATION_COMPLETE' if rows else 'NO_QUALIFIED_ROWS',manifest=MANIFEST,audit=audit,eligible_rows=len(rows),results=results,limitations=['Player-possession landmarks, not independent team possessions; prior window in immediately preceding same-team event; stringent selection.','Shot time uses possession end proxy. Team change is observed next opposing possession, not verified turnover; unknown gaps/restarts censored, competing shot/team-change endpoint stops follow-up.','EPV change over current event ending within 10s; not fixed-horizon EPV; EPV shares potential inputs with danger valuation.','Complete-case starting EPV/location/phase required for all adjusted analyses; missing values not imputed.','Raw x/y provider coordinates with match-team-period fixed effects for association; cross-match prediction uses raw coordinate convention and no team/period effects.','Cluster robust t intervals approximate with few matches; multiple exploratory comparisons not confirmatory. Leave-one-match-out validation of outcome regressions, not independent evaluation of frozen suppression models.','xthreat field coverage only; no verified realized xT aggregation; xG and directional progression not inferred.','No frozen model refit or application changes.'])
    with a.output.open('x') as f:json.dump(report,f,indent=2,allow_nan=False)
    print('Saved',a.output,flush=True)
if __name__=='__main__':main()
