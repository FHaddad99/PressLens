#!/usr/bin/env python3
"""Private D4 targeted optimizer attribution diagnostic, never modifies production. Requires authenticated D4 archive and candidate inputs."""
import argparse, hashlib, json, os, sys, tempfile, zipfile, subprocess, shutil, io
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
ARCH='6efcefb005f10b3b73fb5d06939d6fd57285eb8e31f1e13f1ca784e785b2ec02'
HASH={'target':'a83f86300d5cf865cd130d1edac87a7fec3bdfd1d43f883df0cc1401a10125e1','routes':'ea60f465c9d336bedd1ded4fe5222ac9c0c37f826657f3aaee9c3d03dac0ae33','identity':'c6378aa7522b8d63c5bfbe220770a6576ad6d3559a48ba2f1acc83388bc93d66'}
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def worker(a):
 import numpy as np, pandas as pd, scipy, sklearn
 from scipy.special import expit
 from scipy.optimize import minimize
 from scipy.linalg import cholesky,solve_triangular
 from threadpoolctl import threadpool_limits
 threadpool_limits(limits=2)
 branch=a.branch
 with zipfile.ZipFile(a.archive) as z:
  man=json.loads(z.read('manifest.json'))
  def get(n):
   b=z.read(n)
   if hashlib.sha256(b).hexdigest()!=man[n]:raise ValueError('Manifest mismatch '+n)
   return b
  primary=get('src/'+branch+'/run_primary.py').decode(); fit=get('fit.py').decode(); frozen=json.loads(get(branch+'/model.json'))
  with np.load(io.BytesIO(get(branch+'/training_predictions.npz')),allow_pickle=False) as v: old={k:v[k] for k in v.files}
  with tempfile.TemporaryDirectory(prefix='presslens_r69f23_') as tmp:
   O=Path(tmp); (O/'exposure.cpp').write_bytes(get('src/'+branch+'/exposure.cpp'))
   compiler=shutil.which('clang++') or shutil.which('g++')
   if not compiler:raise RuntimeError('C++ compiler required (macOS: xcode-select --install)')
   subprocess.run([compiler,'-O3','-std=c++17','-shared','-fPIC',str(O/'exposure.cpp'),'-o',str(O/'exposure.so')],check=True)
   # Execute only historical loading, sufficient statistics and exposure functions, not historical fitting loops.
   prefix=primary.split('def pooled(train,test,F):')[0]
   assert 'def exposure(mid,ref):' in prefix
   anchors={"O=Path(__file__).resolve().parent;R=O.parent":"O=Path(__file__).resolve().parent;R=O.parent", "P=R/'PressLens_OAS_SAE_A23_Validated/player_frame_target.csv.gz';E=R/'PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip';S=R/'jf8dg109df3db12r2a_upload_packet.zip'":f'P=Path({str(a.target)!r});E=Path({str(a.routes)!r});S=Path({str(a.identity)!r})', 'ccef582e8d41591ed8ac8b2227b8af67d8e1d6b7fb1396daca74ed790e433865':HASH['target']}
   for x,y in anchors.items():
    if prefix.count(x)!=1:raise ValueError('Unexpected historical source anchor: '+x)
    prefix=prefix.replace(x,y,1)
   ns={'__file__':str(O/'run_primary.py')};exec(compile(prefix,'authenticated_primary_prefix','exec'),ns)
   d=ns['d']; m=ns['m']; ids=ns['ids']; keys=d[['match','period','frame','player']].to_numpy(); y=ns['y']; e=np.empty(len(d)); folds=[]
   assert len(d)==894828 and len(ids)==13 and np.array_equal(keys,old['keys']) and np.max(abs(y-old['actual']))<=1e-10
   for mid in ids:
    test=m==mid; train=[i for i in ids if i!=mid]; ref=ns['ref_predict'](train,test)*ns['scale'][test]; e[test]=ns['exposure'](mid,ref); folds.append({'target':int(mid),'training':list(map(int,train)),'rows':int(test.sum())});print(branch,'crossfit',mid,flush=True)
   if not np.isfinite(e).all():raise ValueError('Nonfinite crossfit exposure')
   # Original frozen D4 fit body, unchanged objective and optimizer; supply freshly regenerated diagonal exposures.
   body=fit.split('# Explicit schema and exact original pandas dummy order.')[1].split("model=dict(branch=branch")[0]
   ns.update(branch=branch,e=e,expit=expit,minimize=minimize,cholesky=cholesky,solve_triangular=solve_triangular)
   # Historical primary prefix deletes frame dataframe and phase; restore frame dataframe for schema naming.
   ns['f']=d.iloc[::11]
   exec(compile(body,'authenticated_fit_body','exec'),ns)
   pred=np.column_stack(ns['train_predictions']); diag=ns['diagnostics']; assert len(diag)==38 and pred.shape==old['predictions'].shape
   def compare(x,y,tol):
    x=np.asarray(x);y=np.asarray(y)
    if x.shape!=y.shape or not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError('Invalid comparison')
    delta=abs(x-y);return {'max_error':float(delta.max()),'rmse':float(np.sqrt(np.mean(delta**2))),'outside_diagnostic_tolerance':int((delta>tol).sum()),'tolerance':tol,'exact_count':int((delta==0).sum())}
   # Preserve the fresh fit, then independently fit the same objective on archived exposures.
   fresh_models=ns['models']; fresh_diag=diag
   ns['e']=old['exposure']; exec(compile(body,'authenticated_fit_archived_exposure','exec'),ns)
   archived_models=ns['models']; archived_diag=ns['diagnostics']
   roles=ns['roles']; labels=ns['role_labels']; X=ns['X']; design=ns['design']
   attribution={}; reconstructed=np.empty_like(old['predictions'])
   for j,(spec,mode) in enumerate([('NF-5a',0),('NF-5',2)]):
    attribution[spec]={}
    for r in np.unique(roles):
     b=roles==r; role=str(labels[r]); frozen_beta=np.asarray(frozen['models'][spec][role]['beta']); fresh_beta=np.asarray(fresh_models[spec][role]['beta']); archived_beta=np.asarray(archived_models[spec][role]['beta'])
     Ta=np.c_[np.ones(b.sum()),design(b,(X,old['exposure'],mode))]; Tf=np.c_[np.ones(b.sum()),design(b,(X,e,mode))]
     baseline=old['predictions'][b,j]; fa=100*expit(Ta@frozen_beta); ff=100*expit(Tf@frozen_beta); ra=100*expit(Ta@archived_beta); rf=100*expit(Tf@fresh_beta)
     reconstructed[b,j]=rf
     attribution[spec][role]={'rows':int(b.sum()),'frozen_archived_vs_reference':compare(fa,baseline,1e-10),'frozen_fresh_vs_frozen_archived':compare(ff,fa,1e-10),'refit_archived_vs_reference':compare(ra,baseline,1e-10),'refit_fresh_vs_reference':compare(rf,baseline,1e-10),'fresh_refit_vs_frozen_fresh':compare(rf,ff,1e-10),'archived_refit_coefficients':compare(archived_beta,frozen_beta,1e-8),'fresh_refit_coefficients':compare(fresh_beta,frozen_beta,1e-8)}
   if not np.array_equal(reconstructed,pred):
    if np.max(abs(reconstructed-pred))>1e-10:raise ValueError('Fresh prediction reconstruction mismatch')
   ns['models']=fresh_models
   coefficients={}
   for spec,roles in ns['models'].items():
    coefficients[spec]={}
    assert set(roles)==set(frozen['models'][spec])
    for role,entry in roles.items():
     prev=frozen['models'][spec][role]
     assert all(entry[k]==prev[k] for k in ['level','rows','matches'])
     coefficients[spec][role]=compare(entry['beta'],prev['beta'],1e-8)
   return {'rows':len(d),'folds':folds,'exposure':compare(e,old['exposure'],1e-10),'training_predictions':compare(pred,old['predictions'],1e-10),'coefficients':coefficients,'fit_diagnostics':diag,'archived_fit_diagnostics':archived_diag,'attribution':attribution,'conservation_error':float(np.max(abs(e.reshape(-1,11).sum(1)-100))),'versions':{'python':sys.version,'numpy':np.__version__,'pandas':pd.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__}}
def main():
 home=Path.home();repo=home/'Documents/GitHub/PressLens-Cup-2026';base=repo/'results/oas_sae_a23';p=argparse.ArgumentParser();p.add_argument('--archive',type=Path,default=repo/'notebooks/PressLens_D4_Frozen_SAE_Development_Models.zip');p.add_argument('--target',type=Path,default=base/'player_frame_target.csv.gz');p.add_argument('--routes',type=Path,default=base/'input_links/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip');p.add_argument('--identity',type=Path,default=base/'input_links/jf8dg109df3db12r2a_upload_packet.zip');p.add_argument('--output',type=Path,default=home/'Downloads/PressLens_R69F24_Optimizer_Attribution.json');p.add_argument('--branch',choices=['aware','free'],default='aware');a=p.parse_args()
 if a.output.exists():raise FileExistsError(a.output)
 if sha(a.archive)!=ARCH:raise ValueError('D4 archive mismatch')
 for k,h in HASH.items():
  if sha(getattr(a,k))!=h:raise ValueError(k+' hash mismatch')
 r={'status':'INCOMPLETE','archive_sha256':ARCH,'input_sha256':HASH,'branches':{},'limitations':['Candidate contextual table, not independently raw-regenerated context.','Regenerates diagonal match-excluded exposures used by D4 full-development fitting, not all nested research folds.','Diagnostic tolerances are not new approved equivalence criteria.','No production modification; fitted coefficients are not deployed.','Archived-exposure refit is a diagnostic, not independent raw reconstruction.']}
 try:
  for b in ([a.branch] if a.branch else ['aware','free']):
   a.branch=b;r['branches'][b]=worker(a)
  r['status']='REFIT_DIAGNOSTIC_COMPLETE' if len(r['branches'])==2 else 'SINGLE_BRANCH_ATTRIBUTION_COMPLETE'
 except Exception as exc:
  import traceback;r['error']=repr(exc);r['traceback']=traceback.format_exc();print(r['traceback'],flush=True)
 with a.output.open('x') as f:json.dump(r,f,indent=2,allow_nan=False)
 print(r['status'],a.output,flush=True)
if __name__=='__main__':main()
