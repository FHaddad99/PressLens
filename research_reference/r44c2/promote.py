import json,hashlib,gzip,sys
from pathlib import Path
import numpy as np
from collections import defaultdict
R=Path(__file__).parent; D=R/'site/data'; E=Path(sys.argv[1]); H=lambda b:hashlib.sha256(b).hexdigest()
idx=json.loads((D/'index.json').read_text()); summary=json.loads((E/'summary.json').read_text()); totals=json.loads((D/'totals.json').read_text()); lookup={(r['match'],r['framework'],r['player_id']):r for r in totals}; provenance=[]
assert summary['cohorts']==10 and summary['above_1e_10']==0 and summary['hash_matches']==0
for a in summary['rows']:
 mid=str(a['match']); print(mid,flush=True); c=idx['matches'][mid]['channels']['spatial']; info=c['danger']; assert info['status']=='withheld_hash_mismatch'; path=D/info['file']; assert H((Path('/mnt/data/r44/site/data')/info['file']).read_bytes())==info['sha256']; mr=json.loads(gzip.decompress((D/c['mechanical']['file']).read_bytes())); f=E/'saved'/f'{mid}.candidate.npz'; rows={}; acc=defaultdict(lambda:[0.,0.,0]);
 with np.load(f,allow_pickle=False) as z:
  p,q,app,players,edge=[z[k] for k in ('epp','epp_independent','app','player','edge')]; assert H(np.ascontiguousarray(p).tobytes())==a['computed_hash'];assert np.max(abs(p-q))<=1e-10;assert np.isfinite(p).all() and np.isfinite(app).all() and (p>=0).all(); assert len(p)==len(mr)==a['frames'];
  inst=np.stack([app,p],axis=2).tolist(); roster=players.tolist(); teams=z['team'].tolist(); keys=list(zip(z['period'].tolist(),z['frame'].tolist())); edges=edge.tolist();
  for i,(period,frame) in enumerate(keys):
   key=f'{period}|{frame}'; m=mr[key]; assert m['players']==roster[i] and m['team']==teams[i]; assert not edge[i] or m['edge']; rows[key]=dict(channel='spatial',team=m['team'],players=m['players'],instant=inst[i],edge=edges[i])
   if edge[i]:
    prev=rows[f'{period}|{frame-1}'];assert prev['players']==m['players'] and prev['team']==m['team'];
    for pl,aa,ee in zip(players[i],.05*(app[i]+app[i-1]),.05*(p[i]+p[i-1])):
     v=acc[str(pl)];v[0]+=float(aa);v[1]+=float(ee);v[2]+=1
  assert len(rows)==a['frames'] and int(edge.sum())==a['edges']
 raw=gzip.compress(json.dumps(rows,separators=(',',':'),allow_nan=False).encode(),mtime=0,compresslevel=4);path.write_bytes(raw); info.update(sha256=H(raw),frames=len(rows),edges=a['edges'],status='available',provenance='R18G tolerance-qualified reconstruction; historical prediction hash mismatch retained',historical_hash_match=False,qualification='owner_approved_retrospective_numerical_equivalence',candidate_sha256=H(f.read_bytes()));idx['matches'][mid]['complete']['danger']=True
 for pl,(aa,ee,n) in acc.items():
  r=lookup[mid,'danger',pl];A=float(r['app_pp_seconds'])+aa;B=float(r['epp_pp_seconds'])+ee;T=float(r['exposure_seconds'])+n/10;r.update(app_pp_seconds=str(A),epp_pp_seconds=str(B),sae_pp_seconds=str(A-B),exposure_seconds=str(T),avg_app=str(A/T),avg_epp=str(B/T),avg_sae=str((A-B)/T))
 for r in totals:
  if r['match']==mid and r['framework']=='danger':r['complete_archived_support']='True'
 provenance.append({'match':mid,'frames':len(rows),'edges':a['edges'],'historical_hash_match':False,'candidate_sha256':info['candidate_sha256'],'max_epp_error':a['max_epp_error'],'historical_aggregate_errors':a['historical_aggregate_errors']})
 # invalidate only affected checkpoints
 for folder in ['checkpoints','matched_checkpoints']:(R/folder/f'{mid}.json').unlink(missing_ok=True)
for b in ['mechanical','danger']:
 idx['totals'][b]={k:sum(c[b][k] for m in idx['matches'].values() for c in m['channels'].values()) for k in ['frames','edges']}
assert idx['totals']['danger']=={'frames':341905,'edges':318568};idx['scope']='Private retrospective archived eligible population; ten spatial cohorts tolerance-qualified, not historical byte-identical. No fresh full-match APP or eligibility.';idx['qualification']={'date':'2026-12-15','owner_approved':True,'frame_tolerance_pp':1e-10,'aggregate_tolerance_pp_seconds':1e-8,'historical_hash_gate':'separate; 0/10','cohorts':provenance}
(D/'index.json').write_text(json.dumps(idx,indent=2));(D/'totals.json').write_text(json.dumps(totals,separators=(',',':')));(D/'qualification.json').write_text(json.dumps(idx['qualification'],indent=2)); print(idx['totals'])
