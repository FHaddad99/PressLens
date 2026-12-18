import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
import sys,json,csv,hashlib,gzip
from pathlib import Path
import numpy as np
from presslens.engine import DEVELOPMENT
from presslens.final_danger import load,predict
import presslens.final_danger as fd
root=Path(sys.argv[1]); w=root/'restored_workspace'; out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
os.environ['PRESSLENS_ROOT']=str(w/'r14c_work');sys.path.insert(0,str(w/'r14d_next'))
from population import Population
sha=lambda b:hashlib.sha256(b).hexdigest()
manifest=json.loads((root/'SHA256.json').read_text()); refs={(int(x['match']),x['channel']):x for x in csv.DictReader(Path(fd.__file__).with_name('deployment_audit.csv').open())}
model,original=load(w)
def infer(x,rr,m):return original(np.array(x,order='C',copy=True),rr,m)
channels=('historical','anticipatory','spatial')
def export(mid):
 mp=root/'r15b/results'/f'{mid}_masks.npz';assert sha(mp.read_bytes())==manifest[str(mp.relative_to(root))];m=np.load(mp);r=Population(mid); result={}; keys=set(); d=w/('r14d' if mid in (1953632,1959846) else 'r14d_next')/f'population_{mid}'
 for c in channels:
  fields=['index','period','frame','team','player','mechanical','expected','danger','danger_expected']; chunks=[]
  for f in sorted(d.glob(c+'_*.npz')):
   receipt=json.loads(f.with_suffix('.json').read_text());assert sha(f.read_bytes())==receipt['sha256'],str(f)
   with np.load(f,allow_pickle=False) as z:chunks.append({k:z[k] for k in fields})
  v={k:np.concatenate([b[k] for b in chunks]) for k in fields}; order=np.argsort(v['index']);v={k:a[order] for k,a in v.items()};idx=v['index'];assert np.array_equal(idx,m[c+'__index']),(mid,c,'mask membership');assert np.array_equal(np.sort(v['player'],axis=1),np.sort(m[c+'__player'],axis=1)); kk=set(zip(v['period'].tolist(),v['frame'].tolist()));assert len(kk)==len(idx) and not keys.intersection(kk);keys.update(kk)
  ok=np.isfinite(v['danger']).all(1); accepted=True;h=None
  if c!='historical':
   p,t,fb,zero=predict(r,idx[ok],v['player'][ok],c,model,infer);h=sha(np.ascontiguousarray(p).tobytes());accepted=h==refs[mid,c]['prediction_sha256'] and len(p)==int(refs[mid,c]['frames']);v['danger_expected'][ok]=p
  report=dict(frames=len(idx),blocks=len(chunks),danger_hash_match=accepted if c!='historical' else None,computed_hash=h,reference_hash=refs[mid,c]['prediction_sha256'] if c!='historical' else None)
  for basis,ak,ek in [('mechanical','mechanical','expected'),('danger','danger','danger_expected')]:
   edge=m[c+'__'+basis+'__edge'].copy(); good=np.isfinite(v[ak]).all(1)&np.isfinite(v[ek]).all(1)
   if basis=='danger' and not accepted:good[:]=False;edge[:]=False
   assert not edge[0];j=np.flatnonzero(edge);assert np.all(good[j]&good[j-1]);assert np.all(v['period'][j]==v['period'][j-1]);assert np.all(v['frame'][j]==v['frame'][j-1]+1);assert np.all(v['team'][j]==v['team'][j-1]);assert np.array_equal(v['player'][j],v['player'][j-1]);
   rows={};tot={}
   for i in np.flatnonzero(good):
    key=f'{v["period"][i]}|{v["frame"][i]}'; rows[key]=dict(channel=c,team=int(v['team'][i]),players=v['player'][i].tolist(),instant=np.stack([v[ak][i],v[ek][i]],axis=1).tolist(),edge=bool(edge[i]))
   for i in j:
    for pl,a,e in zip(v['player'][i],.05*(v[ak][i]+v[ak][i-1]),.05*(v[ek][i]+v[ek][i-1])):
     z=tot.setdefault(int(pl),[0.,0.,0]);z[0]+=float(a);z[1]+=float(e);z[2]+=1
   dest=out/f'{mid}_{c}_{basis}.json.gz';dest.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':'),allow_nan=False).encode(),mtime=0,compresslevel=4));report[basis]=dict(frames=len(rows),edges=len(j),sha256=sha(dest.read_bytes()),totals=tot)
  result[c]=report
 (out/f'{mid}.audit.json').write_text(json.dumps(result,indent=2));print(mid,[(c,result[c]['mechanical']['frames'],result[c]['danger']['frames'],result[c]['danger_hash_match']) for c in channels],flush=True)
for mid in map(int,sys.argv[3:]):
 assert mid in DEVELOPMENT
 try:export(mid)
 except Exception as e:print('FAILED',mid,repr(e),flush=True)
