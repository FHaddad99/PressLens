#!/usr/bin/env python3
"""Private D4 deployment replay qualification. Independent reference ridge diagnostic; no logistic refit or production modification."""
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
 p.add_argument('--archive',type=Path);p.add_argument('--repo',type=Path,default=repo);p.add_argument('--target',type=Path);p.add_argument('--routes',type=Path);p.add_argument('--identity',type=Path);p.add_argument('--output',type=Path,default=home/'Downloads/PressLens_R69F22_Deployment_Parity.json');a=p.parse_args()
 base=a.repo/'results/oas_sae_a23';target=a.target or base/'player_frame_target.csv.gz';routes=a.routes or base/'input_links/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip';identity=a.identity or base/'input_links/jf8dg109df3db12r2a_upload_packet.zip'
 if a.output.exists():raise FileExistsError(f'Output exists: {a.output}; specify a new --output')
 archive=find_archive([a.repo,home/'Downloads',home/'Documents'],a.archive or (a.repo/'notebooks/PressLens_D4_Frozen_SAE_Development_Models.zip' if (a.repo/'notebooks/PressLens_D4_Frozen_SAE_Development_Models.zip').is_file() else None));print('Authenticated D4 archive:',archive,flush=True)
 receipt={'status':'PREFLIGHT_ONLY','archive_sha256':ARCH,'archive_path':str(archive),'source_sha256':{},'input_sha256':{},'branches':{},'limitations':['Private evidence; no production changes.','Uses authenticated candidate contextual table, not raw-source regeneration of every contextual field.','Regenerates reference positions from frozen coefficients and independently solves full-development ridge; no logistic refit or independent crossfit exposure reconstruction.','Tolerance 1e-10 PP is diagnostic, not an approval of new equivalence scope.']}
 with zipfile.ZipFile(archive) as z:
  blobs={n:z.read(n) for n in NAMES}; receipt['source_sha256']={n:bsha(b) for n,b in blobs.items()}
  try:
   import numpy as np,pandas as pd
   receipt['versions']={'numpy':np.__version__,'pandas':pd.__version__}
   for k,path in [('target',target),('routes',routes),('identity',identity)]:receipt['input_sha256'][k]=authenticated(path,k)
   cols=['match','period','frame','player','suppression_pp','routes','actor','team','ball_x_attack','ball_y_attack','ball_x_fraction','ball_y_fraction','pitch_length','pitch_width','opponent_x_mean','opponent_y_mean','opponent_x_span','opponent_y_span','opponent_count','attack_phase','defend_phase']
   d=pd.read_csv(target,usecols=cols+['role','defender_x_attack','defender_y_attack']).sort_values(cols[:4]).reset_index(drop=True);keys=d[cols[:4]].to_numpy(dtype=np.int64);m=keys[:,0];ids=np.unique(m)
   if len(d)!=894828 or set(ids)!={1899585,1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461} or d.duplicated(cols[:4]).any() or not (d.groupby(cols[:3]).size()==11).all():raise ValueError('Population mismatch')
   for col in cols[5:]:
    if not d[col].reset_index(drop=True).equals(d[col].iloc[::11].repeat(11).reset_index(drop=True)):raise ValueError('Frame context mismatch: '+col)
   refs={};exps={};archived={};models={};contexts={};fresh_exposure={};
   manifest=json.loads(blobs['manifest.json']); ns={};
   for n,b in blobs.items():
    if n!='manifest.json' and bsha(b)!=manifest[n]:raise ValueError('Manifest mismatch: '+n)
   exec(compile(blobs['inference.py'],'authenticated_inference.py','exec'),ns)
   roles=d.role.to_numpy();scale=d[['pitch_length','pitch_width']].to_numpy()/2;Y=d[['defender_x_attack','defender_y_attack']].to_numpy()/scale;frame={k:d[k].to_numpy()[::11] for k in cols[10:]};
   receipt['rows']=len(d);receipt['frames']=len(d)//11;receipt['matches']=ids.tolist()
   for branch in ['aware','free']:
    payload=z.read(branch+'/deployment_replay.npz');assert bsha(payload)==manifest[branch+'/deployment_replay.npz']
    with np.load(io.BytesIO(payload),allow_pickle=False) as v:
     if not np.array_equal(v['keys'],keys):raise ValueError(branch+' key mismatch')
     if not np.allclose(v['actual'],d.suppression_pp.to_numpy(),atol=TOL,rtol=0):raise ValueError(branch+' target mismatch')
     archived[branch]={k:v[k] for k in ['reference_positions','exposure','raw_expected','guarded_expected','guard_factor','models','actual']};refs[branch]=v['reference_positions'];exps[branch]=v['exposure'];
     if refs[branch].shape!=(len(d),2) or exps[branch].shape!=(len(d),) or not np.isfinite(refs[branch]).all() or not np.isfinite(exps[branch]).all():raise ValueError(branch+' invalid archived context')
    receipt['branches'][branch]={'matches':{},'max_error':0.,'outside_tolerance':0,'conservation_max_error':0.}
    model=models[branch]=json.loads(blobs[branch+'/model.json']);ref,ctx=ns['features'](model,frame);contexts[branch]=ctx
    fresh=np.empty_like(refs[branch]);ridge=np.full_like(fresh,np.nan)
    for start in range(0,len(ref),4096):
     stop=min(start+4096,len(ref));sl=slice(start*11,stop*11);fresh[sl]=ns['reference_positions'](model,np.repeat(ref[start:stop],11,axis=0),roles[sl],scale[sl])
    for role,entry in model['reference'].items():
     mask=roles==role;ix=np.flatnonzero(mask);assert entry['level']=='role' and len(ix)==entry['rows'];stats=[]
     for mid in np.unique(m[ix]):
      j=ix[m[ix]==mid];A=np.c_[np.ones(len(j)),ref[j//11]];stats.append((len(j),A.T@A/len(j),A.T@Y[j]/len(j)))
     n=sum(t[0] for t in stats);G=sum(t[1] for t in stats)*n/len(stats);H=sum(t[2] for t in stats)*n/len(stats);G[1:,1:]+=100*np.eye(G.shape[0]-1);beta=np.linalg.solve(G,H);ridge[ix]=np.clip(np.c_[np.ones(len(ix)),ref[ix//11]]@beta,-1,1)*scale[ix]
    def compare(a,b,tol):
     if a.shape!=b.shape or not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('invalid comparison')
     e=np.abs(a-b);return {'max_error':float(e.max()),'outside_tolerance':int((e>tol).sum()),'exact_count':int((e==0).sum()),'tolerance':tol}
    r=receipt['branches'][branch];r['reference_positions']=compare(fresh,refs[branch],1e-8);r['independent_ridge_positions']=compare(ridge,fresh,1e-8);refs[branch]=fresh;fresh_exposure[branch]=np.empty(len(d))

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
      out=exposure_numpy(loc,b,v,norm,refs[branch][mask].reshape(-1,11,2),nr,np);fresh_exposure[branch][mask]=out;err=np.abs(out-exps[branch][mask]);mx=float(err.max());count=int((err>TOL).sum());cons=float(np.max(np.abs(out.reshape(-1,11).sum(1)-100)))
      r=receipt['branches'][branch];r['matches'][str(mid)]={'rows':int(mask.sum()),'routes':len(g),'max_error':mx,'outside_tolerance':count,'conservation_max_error':cons};r['max_error']=max(r['max_error'],mx);r['outside_tolerance']+=count;r['conservation_max_error']=max(r['conservation_max_error'],cons)
     print('Exposure diagnostic',mid,flush=True)
   assert all(sum(v['routes'] for v in r['matches'].values())==11918795 for r in receipt['branches'].values())
   for branch,model in models.items():
    r=receipt['branches'][branch];old=archived[branch];ctx=contexts[branch];e=fresh_exposure[branch];raw=np.empty((len(d),2));guarded=np.empty_like(raw);factor=np.empty((len(d)//11,2));assert list(old['models'])==['NF-5a','NF-5']
    for j,spec in enumerate(['NF-5a','NF-5']):
     for start in range(0,len(ctx),4096):
      stop=min(start+4096,len(ctx));sl=slice(start*11,stop*11);raw[sl,j]=ns['raw_expectation'](model,np.repeat(ctx[start:stop],11,axis=0),roles[sl],e[sl],d.ball_x_fraction.to_numpy()[sl],d.ball_y_fraction.to_numpy()[sl],spec)
     g,fac=ns['guard'](raw[:,j].reshape(-1,11));guarded[:,j]=g.ravel();factor[:,j]=fac
    for name,new in [('raw_expected',raw),('guarded_expected',guarded),('guard_factor',factor),('sae',d.suppression_pp.to_numpy()[:,None]-guarded)]:
     previous=old['actual'][:,None]-old['guarded_expected'] if name=='sae' else old[name];r[name]=compare(new,previous,TOL)
    r['guard_mask_equal']=bool(np.array_equal(factor<1,old['guard_factor']<1));r['guarded_team_max']=float(guarded.reshape(-1,11,2).sum(1).max());r['guarded_frames']=(factor<1).sum(0).tolist()
   receipt['status']='PASS_D4_FROZEN_DEPLOYMENT_NUMERICAL_PARITY' if all(r['outside_tolerance']==0 and r['conservation_max_error']<1e-9 and r['guard_mask_equal'] and r['guarded_team_max']<=100+1e-9 and all(r[k]['outside_tolerance']==0 for k in ['reference_positions','independent_ridge_positions','raw_expected','guarded_expected','guard_factor','sae']) for r in receipt['branches'].values()) else 'DEPLOYMENT_DIAGNOSTIC_DISAGREEMENT'

  except Exception as e:
   receipt['status']='INCOMPLETE_DEPLOYMENT_DIAGNOSTIC';receipt['error']=repr(e)
 a.output.parent.mkdir(parents=True,exist_ok=True)
 with a.output.open('x') as o:json.dump(receipt,o,indent=2,allow_nan=False)
 print(json.dumps({k:v for k,v in receipt.items() if k!='branches'},indent=2));print('Evidence:',a.output)
if __name__=='__main__':main()
