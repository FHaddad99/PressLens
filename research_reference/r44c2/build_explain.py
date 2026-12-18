import os,sys,json,gzip,hashlib
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np
base=Path(sys.argv[1]); root=Path(sys.argv[2]); evidence=Path(sys.argv[3]); engine=Path(sys.argv[4]); w=root/'restored_workspace';os.environ['PRESSLENS_ROOT']=str(w/'r14c_work');sys.path[:0]=[str(w/'r14d_next'),str(engine/'src')]
from population import Population
from presslens.final_danger import load
model,_=load(w); mod=model['channels']['spatial']; names=['Intercept','Ball x / pitch length','Ball y / pitch width','Attacking mean x / length','Attacking mean y / width','Attacking x span / length','Attacking y span / width','Attacker count adjustment']; names=names+[n+' squared' for n in names[1:]]+['Ball x × mean x','Ball y × mean y','x span × y span']+model['phase_columns'];assert len(names)==38
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
manifest={n:h for h,n in (s.split('  ',1) for s in (evidence/'MANIFEST.sha256').read_text().splitlines())}
for mid in map(int,sys.argv[5:]):
 p=evidence/'saved'/f'{mid}.candidate.npz';assert sha(p)==manifest[str(p.relative_to(evidence))];z=np.load(p);r=Population(mid);out=[]
 regs={b:json.loads(gzip.decompress((base/'site/data'/f'{mid}_spatial_{b}.json.gz').read_bytes())) for b in ['mechanical','danger']}
 for i in np.linspace(0,len(z['index'])-1,3,dtype=int):
  k=int(z['index'][i]);key=f'{z["period"][i]}|{z["frame"][i]}';item=r.expanded_frame(k,'spatial',audit=True);assert item is not None;origins,players,mechanical,_,team,prior=item; assert np.array_equal(players,z['player'][i]);assert team==z['team'][i];
  r.cached={(k,'spatial'):item}; block=r.block([(k,'spatial')],True,True); route=block['route_data']; mm=block['metrics'][0]; denm=sum(p for _,p,*_ in origins); dend=mm[6]; components=[]
  for j,(org,prob,keys,mask,features) in enumerate(origins):
   v,g=r.value.evaluate(features);weights=np.maximum(0,v)*g;alloc=r.alloc[mask]; m=100*prob*alloc.mean(0)/denm; d=100*prob*(weights@alloc)/weights.sum()/dend if weights.sum()>0 else np.zeros(11); components.append(dict(origin=int(r.ids[org]),prob=float(prob),routes=len(mask),restricted=int((mask>0).sum()),positive_mass=float(weights.sum()),mechanical=m.tolist(),danger=d.tolist(),sole_mechanical=(100*prob*(alloc*(np.array([int(x).bit_count()==1 for x in mask])[:,None])).mean(0)/denm).tolist()))
  ma=np.sum([c['mechanical'] for c in components],0);da=np.sum([c['danger'] for c in components],0);x=z['features'][i]; roles=z['roles'][i]; terms=np.stack([x[:mod['n']]*np.array(mod['coefficients'].get(str(role),mod['fallback'])) for role in roles]); raw=np.maximum(terms.sum(1),0); tt=x[:mod['team_n']]*np.array(mod['team_coef']);total=np.clip(tt.sum(),0,100);expected=raw/raw.sum()*total if raw.sum()>0 else np.full(11,total/11); errs=[]
  for b,a in [('mechanical',ma),('danger',da)]:
   row=regs[b][key]; assert row['players']==players.tolist() and row['team']==team;errs.append(float(np.max(abs(a-np.array(row['instant'])[:,0]))));
  errs.append(float(np.max(abs(expected-np.array(regs['danger'][key]['instant'])[:,1]))));assert max(errs)<1e-10,errs
  out.append(dict(match=mid,period=int(z['period'][i]),frame=int(z['frame'][i]),players=players.tolist(),team=int(team),routes=int(mm[0]),origins=components,mechanical=ma.tolist(),danger=da.tolist(),expected=expected.tolist(),roles=roles.tolist(),terms=terms.tolist(),team_terms=tt.tolist(),feature_names=names,raw=raw.tolist(),collective=float(total),max_error=max(errs)))
 path=base/'site/data'/f'explain_{mid}.json';path.write_text(json.dumps(out,separators=(',',':'),allow_nan=False));print(mid,len(out),sum(q['routes'] for q in out),max(q['max_error'] for q in out),flush=True)
