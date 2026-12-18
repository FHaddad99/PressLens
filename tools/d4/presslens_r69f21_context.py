#!/usr/bin/env python3
"""Private diagnostic only. No fitting, production modification or publication."""
import argparse, hashlib, io, json, os, pathlib, zipfile, tempfile, shutil
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
from pathlib import Path
ARCH='6efcefb005f10b3b73fb5d06939d6fd57285eb8e31f1e13f1ca784e785b2ec02'
EXPECTED={'target':'a83f86300d5cf865cd130d1edac87a7fec3bdfd1d43f883df0cc1401a10125e1','routes':'ea60f465c9d336bedd1ded4fe5222ac9c0c37f826657f3aaee9c3d03dac0ae33','identity':'c6378aa7522b8d63c5bfbe220770a6576ad6d3559a48ba2f1acc83388bc93d66'}
TOL=1e-10
NAMES=['fit.py','inference.py','verify.py','package.py','RESTORE_D4.md','D4_Research_Contract.md','verification.json','Approved_Scientific_Freeze.md','manifest.json','aware/model.json','free/model.json']
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def bsha(b):return hashlib.sha256(b).hexdigest()
def find_archive(roots, explicit=None):
 if explicit:
  if sha(explicit)!=ARCH:raise ValueError('D4 archive hash mismatch')
  return explicit
 # Exact inventory compressed payload total is 148542840; ordinary ZIP overhead is small.
 candidates=[];seen=set()
 for root in roots:
  for p in root.rglob('*.zip'):
   try:
    s=p.stat(); key=(s.st_dev,s.st_ino)
    if key in seen:continue
    seen.add(key)
    if 148542840<=s.st_size<=149000000:candidates.append(p)
   except OSError:continue
 for p in candidates:
  if sha(p)==ARCH:return p
 raise FileNotFoundError('Exact D4 archive not found directly. Supply --archive with the archive used for R69F20; nested ZIPs are not searched.')
def authenticated(p,k):
 h=sha(p)
 if h!=EXPECTED[k]:raise ValueError(f'{k} SHA mismatch: {h}')
 return h

def exposure_numpy(loc,b,v,norm,ref,nr,np):
 sums=np.zeros((len(nr),11),dtype=np.float64)
 for start in range(0,len(loc),20000):
  sl=slice(start,start+20000); k=loc[sl]; delta=ref[k]-b[sl,None,:]; vv=v[sl,None,:]
  t=np.clip((delta*vv).sum(2)/norm[sl,None],0.,1.)
  q=-((delta-t[:,:,None]*vv)**2).sum(2)/200.; q=np.exp(q-q.max(1,keepdims=True));q/=q.sum(1,keepdims=True)
  np.add.at(sums,k,q)
 return (100*sums/nr[:,None]).ravel()

def main():
 p=argparse.ArgumentParser();home=Path.home();repo=home/'Documents/GitHub/PressLens-Cup-2026';base=repo/'results/oas_sae_a23'
 p.add_argument('--archive',type=Path);p.add_argument('--repo',type=Path,default=repo);p.add_argument('--target',type=Path);p.add_argument('--routes',type=Path);p.add_argument('--identity',type=Path);p.add_argument('--output',type=Path,default=home/'Downloads/PressLens_R69F21_Private_Context_Review.zip');a=p.parse_args()
 base=a.repo/'results/oas_sae_a23';target=a.target or base/'player_frame_target.csv.gz';routes=a.routes or base/'input_links/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip';identity=a.identity or base/'input_links/jf8dg109df3db12r2a_upload_packet.zip'
 if a.output.exists():raise FileExistsError(f'Output exists: {a.output}; specify a new --output')
 archive=find_archive([a.repo,home/'Downloads',home/'Documents'],a.archive);print('Authenticated D4 archive:',archive,flush=True)
 receipt={'status':'PREFLIGHT_ONLY','archive_sha256':ARCH,'archive_path':str(archive),'source_sha256':{},'input_sha256':{},'branches':{},'limitations':['Private evidence; no production changes.','Exposure diagnostic uses archived deployment reference positions and the authenticated candidate contextual table; not independent regeneration of positions or full contextual inputs.','NumPy exposure reproduces recovered research kernel mathematics; deployment source is separately exported for review.','Tolerance 1e-10 PP is diagnostic, not an approval of new equivalence scope.']}
 with zipfile.ZipFile(archive) as z:
  blobs={n:z.read(n) for n in NAMES}; receipt['source_sha256']={n:bsha(b) for n,b in blobs.items()}
  try:
   import numpy as np,pandas as pd
   receipt['versions']={'numpy':np.__version__,'pandas':pd.__version__}
   for k,path in [('target',target),('routes',routes),('identity',identity)]:receipt['input_sha256'][k]=authenticated(path,k)
   cols=['match','period','frame','player','suppression_pp','routes','actor','team','ball_x_attack','ball_y_attack']
   d=pd.read_csv(target,usecols=cols).sort_values(cols[:4]).reset_index(drop=True);keys=d[cols[:4]].to_numpy(dtype=np.int64);m=keys[:,0];ids=np.unique(m)
   if len(d)!=894828 or len(ids)!=13 or d.duplicated(cols[:4]).any() or not (d.groupby(cols[:3]).size()==11).all():raise ValueError('Population mismatch')
   for col in cols[5:]:
    if not np.array_equal(d[col].to_numpy(),np.repeat(d[col].to_numpy()[::11],11)):raise ValueError('Frame context mismatch: '+col)
   refs={};exps={};receipt['rows']=len(d);receipt['frames']=len(d)//11;receipt['matches']=ids.tolist()
   for branch in ['aware','free']:
    with np.load(io.BytesIO(z.read(branch+'/deployment_replay.npz')),allow_pickle=False) as v:
     if not np.array_equal(v['keys'],keys):raise ValueError(branch+' key mismatch')
     if not np.allclose(v['actual'],d.suppression_pp.to_numpy(),atol=TOL,rtol=0):raise ValueError(branch+' target mismatch')
     refs[branch]=v['reference_positions'];exps[branch]=v['exposure'];
     if refs[branch].shape!=(len(d),2) or exps[branch].shape!=(len(d),) or not np.isfinite(refs[branch]).all() or not np.isfinite(exps[branch]).all():raise ValueError(branch+' invalid archived context')
    receipt['branches'][branch]={'matches':{},'max_error':0.,'outside_tolerance':0,'conservation_max_error':0.}
   with zipfile.ZipFile(routes) as ez,zipfile.ZipFile(identity) as sz:
    man=json.loads(ez.read('AR8G7E/manifest.json'))
    for mid in ids:
     mask=m==mid;f=d.loc[mask].iloc[::11];raw=ez.read(f'AR8G7E/{mid}_routes.csv.gz')
     if bsha(raw)!=man[f'{mid}_routes.csv.gz']:raise ValueError('route member hash mismatch')
     g=pd.read_csv(io.BytesIO(raw),compression='gzip',usecols=['period','frame','actor','x','y']);loc=pd.MultiIndex.from_frame(f[['period','frame']]).get_indexer(pd.MultiIndex.from_frame(g[['period','frame']]));g=g.loc[loc>=0];loc=loc[loc>=0];nr=f.routes.to_numpy()
     if not np.array_equal(np.bincount(loc,minlength=len(f)),nr) or not np.array_equal(g.actor.to_numpy(),f.actor.to_numpy()[loc]) or not (nr>0).all():raise ValueError('Route counts/actors mismatch')
     I=json.loads(sz.read(f'{mid}/identity.json'));sign=np.array([1 if I['attacking_side_reference'][str((int(p),1-int(t)))][0]=='left_to_right' else -1 for p,t in zip(f.period,f.team)])
     b=f[['ball_x_attack','ball_y_attack']].to_numpy()[loc];v=g[['x','y']].to_numpy()*sign[loc,None]-b;norm=(v*v).sum(1)
     if not np.isfinite(norm).all() or not (norm>0).all():raise ValueError('Invalid route geometry')
     for branch in refs:
      out=exposure_numpy(loc,b,v,norm,refs[branch][mask].reshape(-1,11,2),nr,np);err=np.abs(out-exps[branch][mask]);mx=float(err.max());count=int((err>TOL).sum());cons=float(np.max(np.abs(out.reshape(-1,11).sum(1)-100)))
      r=receipt['branches'][branch];r['matches'][str(mid)]={'rows':int(mask.sum()),'routes':len(g),'max_error':mx,'outside_tolerance':count,'conservation_max_error':cons};r['max_error']=max(r['max_error'],mx);r['outside_tolerance']+=count;r['conservation_max_error']=max(r['conservation_max_error'],cons)
     print('Exposure diagnostic',mid,flush=True)
   receipt['status']='PASS_ARCHIVED_REFERENCE_EXPOSURE_DIAGNOSTIC' if all(r['outside_tolerance']==0 and r['conservation_max_error']<1e-9 for r in receipt['branches'].values()) else 'EXPOSURE_DIAGNOSTIC_DISAGREEMENT'
  except Exception as e:
   receipt['status']='INCOMPLETE_CONTEXT_DIAGNOSTIC';receipt['error']=repr(e)
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(a.output,'x',compression=zipfile.ZIP_DEFLATED) as o:
  for n,b in blobs.items():o.writestr('private_d4/'+n,b)
  o.writestr('receipt.json',json.dumps(receipt,indent=2,allow_nan=False))
 print(json.dumps({k:v for k,v in receipt.items() if k!='branches'},indent=2));print('Evidence:',a.output)
if __name__=='__main__':main()
