import json, numpy as np, csv
from pathlib import Path
from collections import defaultdict
p=Path(__file__).parent
reports=[]; totals=[]
for mid in (1874553,1886347,2007721,2010085):
 d=p/str(mid); c=np.load(d/'context.npz');q=np.load(d/'queue.npy');assert np.array_equal(q,np.flatnonzero(c['window']&np.isfinite(c['actor'])));rows=[]
 for i in range(0,len(q),256):
  rr=json.loads((d/f'batch_{i:05}.json').read_text());keys=[x['index'] for x in rr];assert keys==sorted(set(keys)) and set(keys)<=set(q[i:i+256]);rows+=rr
 idx=np.array([x['index'] for x in rows]);assert np.all(np.diff(idx)>0);f=c['frame'][idx];period=c['period'][idx];t=np.array([x['team'] for x in rows]);players=np.array([x['player'] for x in rows]);assert np.array_equal(f,[x['frame'] for x in rows]) and np.array_equal(period,[x['period'] for x in rows]);ctxok=c['regenerated'][idx]==1-t;order=np.argsort(players,axis=1);roster=np.take_along_axis(players,order,axis=1);assert np.all(np.diff(roster,axis=1)>0)
 rep=dict(match=mid,keyed_frames=len(c['frame']),candidates=len(q),physical_supported=len(rows),physical_rejected=len(q)-len(rows),routes=sum(x['routes'] for x in rows),context_disagreement=int((~ctxok).sum()),frameworks={});masks={}
 for b,fields in [('mechanical',('mechanical','expected','sae')),('danger',('danger','danger_expected','danger_sae'))]:
  v=np.array([[x[k] for k in fields] for x in rows]);finite=np.isfinite(v).all((1,2));A,E,S=v[finite].transpose(1,0,2);err=float(np.max(abs(A-E-S)));assert err<1e-10 and A.min()>=0 and E.min()>=0 and A.sum(1).max()<=100+1e-10 and E.sum(1).max()<=100+1e-10
  def met(a,e):
   z=a-e; slope=np.cov(e.ravel(),a.ravel(),ddof=0)[0,1]/np.var(e);return dict(mae=float(abs(z).mean()),rmse=float(np.sqrt((z*z).mean())),bias=float(z.mean()),slope=float(slope),intercept=float(a.mean()-slope*e.mean()))
  e=np.r_[False,(np.diff(idx)==1)&(np.diff(f)==1)&(np.diff(period)==0)&(np.diff(t)==0)&np.all(roster[1:]==roster[:-1],axis=1)&finite[1:]&finite[:-1]&ctxok[1:]&ctxok[:-1]];ix=np.flatnonzero(e);v=np.take_along_axis(v,order[:,None,:],axis=2);areas=.05*(v[ix]+v[ix-1]);acc=defaultdict(lambda:np.zeros(4))
  for j,ar in zip(ix,areas):
   for k,pid in enumerate(roster[j]):acc[int(pid)]+=np.r_[ar[:,k],.1]
  expected=areas.sum((0,2));assert np.max(abs(np.sum(list(acc.values()),axis=0)[:3]-expected))<1e-8
  for pid,vals in sorted(acc.items()):totals.append(dict(match=mid,framework=b,player_id=pid,app_pp_s=vals[0],epp_pp_s=vals[1],sae_pp_s=vals[2],exposure_s=vals[3],average_sae_pp=vals[2]/vals[3]))
  rep['frameworks'][b]=dict(frames=int(finite.sum()),individual_predictions=A.size,context_inconsistent_finite_frames=int((finite&~ctxok).sum()),context_consistent_individual=met(v[finite&ctxok,0],v[finite&ctxok,1]),individual=met(A,E),collective=met(A.sum(1),E.sum(1)),max_reconciliation=err,candidate_edges=len(ix),team_seconds=len(ix)*.1,app_pp_s=float(expected[0]),epp_pp_s=float(expected[1]),sae_pp_s=float(expected[2]));masks[b+'_edge']=e
 assert np.all(~masks['danger_edge']|masks['mechanical_edge']);np.savez_compressed(d/'edge_masks.npz',index=idx,**masks);reports.append(rep)
(p/'audit.json').write_text(json.dumps(reports,indent=2));print(json.dumps(reports,indent=2))
with (p/'player_duration.csv').open('w') as fh:
 w=csv.DictWriter(fh,fieldnames=list(totals[0]));w.writeheader();w.writerows(totals)
