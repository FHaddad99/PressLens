from pathlib import Path
import zipfile,hashlib,json,csv
import numpy as np
from scipy.stats import spearmanr
from collections import defaultdict
root=Path('/mnt/data'); out=Path(__file__).parent
zpath=root/'PressLens_R5B4B_Four_Match_Historical_Evaluation.zip'
def met(a,e):
 d=a-e; v=np.var(e);s=np.mean((a-a.mean())*(e-e.mean()))/v if v else None
 return dict(mae=float(abs(d).mean()),rmse=float(np.sqrt(np.mean(d*d))),bias=float(d.mean()),slope=float(s) if s is not None else None,intercept=float(a.mean()-s*e.mean()) if s is not None else None)
records=[]; rank=[];players=[];compar=[]
with zipfile.ZipFile(zpath) as z:
 manifest=z.read('MANIFEST.sha256').decode().splitlines();assert z.testzip() is None
 for line in manifest:
  h,p=line.split('  ',1);assert hashlib.sha256(z.read(p)).hexdigest()==h,p
 for mid in (1874553,1886347,2007721,2010085):
  pre=str(mid)+'/';rows=sum([json.loads(z.read(p)) for p in sorted(z.namelist()) if p.startswith(pre+'batch_') and p.endswith('.json')],[])
  import io
  c=np.load(io.BytesIO(z.read(pre+'context.npz')));edges=np.load(io.BytesIO(z.read(pre+'edge_masks.npz')));idx=np.array([r['index'] for r in rows]);assert np.array_equal(idx,edges['index']);ctx=c['regenerated'][idx]==1-np.array([r['team'] for r in rows]);ids=np.array([r['player'] for r in rows]);order=np.argsort(ids,axis=1);ids=np.take_along_axis(ids,order,axis=1)
  a,e,f,d,g=[np.take_along_axis(np.array([r[k] for r in rows]),order,axis=1) for k in ('mechanical','expected','free_expected','danger','danger_expected')];common=ctx&np.isfinite(np.stack([a,e,d,g])).all((0,2));cmp=common&np.isfinite(f).all(1);native=ctx&np.isfinite(np.stack([a,e,f])).all((0,2));
  for scope,mask in [('context_consistent_mechanical',native),('dual_matched',cmp)]:
   for name,pred in [('aware',e),('free',f)]:
    for level,aa,ee in [('individual',a[mask],pred[mask]),('collective',a[mask].sum(1),pred[mask].sum(1))]:compar.append(dict(match=mid,support=scope,model=name,level=level,frames=int(mask.sum()),**met(aa,ee)))
  for name,aa,ee in [('mechanical',a,e),('danger',d,g)]:
   for level,x,y in [('individual',aa[common],ee[common]),('collective',aa[common].sum(1),ee[common].sum(1))]:records.append(dict(match=mid,framework=name,level=level,frames=int(common.sum()),**met(x,y)))
  ix=np.flatnonzero(edges['danger_edge']&edges['mechanical_edge']);assert np.all(ids[ix]==ids[ix-1]);assert np.all(common[ix]&common[ix-1]);acc=defaultdict(lambda:np.zeros(5));
  for j in ix:
   vals=.05*np.stack([a[j]+a[j-1],e[j]+e[j-1],d[j]+d[j-1],g[j]+g[j-1]])
   for k,p in enumerate(ids[j]):acc[int(p)]+=np.r_[vals[:,k],.1]
  for p,v in acc.items():players.append(dict(match=mid,player=p,exposure_s=v[4],mechanical_sae=(v[0]-v[1])/v[4],danger_sae=(v[2]-v[3])/v[4]))
  for threshold in (0,50,180):
   v=np.array([x for x in acc.values() if x[4]+1e-8>=threshold]);m=(v[:,0]-v[:,1])/v[:,4] if len(v) else np.array([]);d=(v[:,2]-v[:,3])/v[:,4] if len(v) else np.array([]);rank.append(dict(match=mid,min_exposure_s=threshold,players=len(v),spearman=float(spearmanr(m,d).statistic) if len(v)>1 else None,**{f'reversals_{t}':int(((m*d<0)&(abs(m)>=t)&(abs(d)>=t)).sum()) for t in (.1,.5,1)}))
for name,data in [('matched_metrics',records),('mechanical_comparator',compar),('matched_player_profiles',players),('rank_sensitivity',rank)]:
 with (out/(name+'.csv')).open('w') as f:w=csv.DictWriter(f,fieldnames=list(data[0]));w.writeheader();w.writerows(data)
summary={'verified_payloads':len(manifest),'source_sha256':hashlib.sha256(zpath.read_bytes()).hexdigest(),'matched_frames':sum(r['frames'] for r in records if r['framework']=='mechanical' and r['level']=='individual'),'matched_metrics':{},'comparator':{},'rank_sensitivity':rank}
for b in ('mechanical','danger'):
 for l in ('individual','collective'):
  rr=[r for r in records if r['framework']==b and r['level']==l];summary['matched_metrics'][b+'_'+l]={k:float(np.mean([r[k] for r in rr])) for k in ('mae','rmse','bias','slope','intercept')}
for l in ('individual','collective'):
 rr=[r for r in compar if r['support']=='context_consistent_mechanical' and r['level']==l];summary['comparator'][l]={}
 for k in ('mae','rmse','bias','slope','intercept'):
  av=np.array([r[k] for r in rr if r['model']=='aware']);fv=np.array([r[k] for r in rr if r['model']=='free']);delta=av-fv;boot=np.mean(delta[np.array(list(__import__('itertools').product(range(4),repeat=4)))],axis=1);summary['comparator'][l][k]={'aware':float(av.mean()),'free':float(fv.mean()),'delta':float(delta.mean()),'exploratory_95pct_match_bootstrap':np.quantile(boot,[.025,.975]).tolist(),'relative_delta':float(delta.mean()/fv.mean()) if fv.mean()!=0 else None}
(out/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
