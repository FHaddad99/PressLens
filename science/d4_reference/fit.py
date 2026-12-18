from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd,json,hashlib,zipfile,io,sys
from sklearn.linear_model import Ridge
from scipy.special import expit
from scipy.optimize import minimize
from scipy.linalg import cholesky,solve_triangular
from threadpoolctl import threadpool_limits
threadpool_limits(limits=2)
O=Path(__file__).resolve().parent;R=Path(os.environ.get('PRESSLENS_ROOT',str(O.parent)))
branch=sys.argv[1];assert branch in ['aware','free']
S=O/'src'/branch; out=O/branch;out.mkdir(exist_ok=True)
# Execute authenticated historical loading/design functions, excluding all historical fitting loops.
source=(S/'run_bounded.py').read_text(); prefix=source.split('# Full-population fractional-logistic sensitivity.')[0];prefix=prefix.replace('O=Path(__file__).resolve().parent;R=O.parent','O=Path(__file__).resolve().parent;R=Path(os.environ.get("PRESSLENS_ROOT",str(O.parent)))');exec(prefix)
ids_set={1899585,1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461};assert set(ids)==ids_set and len(d)==894828
assert (y>=0).all() and (y<=100).all() and (y.reshape(-1,11).sum(1)<=100+1e-9).all()
archive=R/('PressLens_OAS_SAE_D2RNF_Full_Nested_Confirmation_Delta.zip' if branch=='aware' else 'PressLens_OAS_SAE_D3B2_Phase_Independent_Delta.zip')
with zipfile.ZipFile(archive) as zz:
 man=json.loads(zz.read('manifest.json'));e=np.empty(len(d));lineage=[]
 for n in ['run_primary.py','run_bounded.py','exposure.cpp']:
  assert sha((O/"src"/branch)/n)==man[n]
 for mid in ids:
  root=f'primary/{mid}_exposure';mb=zz.read(root+'.json');eb=zz.read(root+'.npy');assert hashlib.sha256(mb).hexdigest()==man[root+'.json'];assert hashlib.sha256(eb).hexdigest()==man[root+'.npy'];q=json.loads(mb);assert q['output']==man[root+'.npy'] and q['code']==man['run_primary.py'] and q['kernel']==man['exposure.cpp'];assert len(q['lineage'])==13
  for row in q['lineage']:
   assert row['outer']==mid and set(row['training'])==ids_set-{int(mid),row['target']} and row['rows']==int((m==row['target']).sum())
  row=next(r for r in q['lineage'] if r['target']==mid);a=np.load(io.BytesIO(eb));assert a.shape==(len(d),);e[m==mid]=a[m==mid];lineage.append(dict(**row,exposure_sha=q['output']))
assert np.isfinite(e).all() and np.min(e)>=0 and np.max(abs(e.reshape(-1,11).sum(1)-100))<1e-9
# Explicit schema and exact original pandas dummy order.
phase_names=list(pd.get_dummies(f[['attack_phase','defend_phase']].fillna('unavailable'),dtype=float).columns) if branch=='aware' else []
geo_names=['x','z','x*x','x*z','z*z'];opp_names=['opp_x_mean*2/L','opp_y_mean*2/W','opp_x_span/L','opp_y_span/W','(opp_count-10)/2'];spatial_names=geo_names+['x**3','x*x*z','x*z*z','z**3']+opp_names+['x*'+v for v in opp_names]+['z*'+v for v in opp_names]+[v+'**2' for v in opp_names]
ref_names=geo_names+opp_names+phase_names;feature_names=spatial_names+phase_names+['x*'+v for v in phase_names]+['z*'+v for v in phase_names];assert A.shape[1]==len(ref_names) and X.shape[1]==len(feature_names)
role_group={};ref_models={};models={};diagnostics=[];train_predictions=[];allrows=np.ones(len(d),bool)
for r in np.unique(roles):
 b=roles==r;g=groups[np.flatnonzero(b)[0]];assert (groups[b]==g).all();name=str(role_labels[r]);role_group[name]=str(group_labels[g]);a=b.copy();level='role'
 if len(np.unique(m[a]))<2:a=groups==g;level='group'
 if len(np.unique(m[a]))<2:a=allrows;level='all'
 fit=Ridge(alpha=100).fit(design(a,(A,None,0)),Y[a],sample_weight=weights(a));ref_models[name]=dict(level=level,rows=int(a.sum()),matches=list(map(int,np.unique(m[a]))),beta=np.vstack([fit.intercept_,fit.coef_.T]).tolist())
for name,mode in [('NF-5a',0),('NF-5',2)]:
 pred=np.empty(len(d));models[name]={}
 for r in np.unique(roles):
  b=roles==r;a=b.copy();g=groups[np.flatnonzero(b)[0]];level='role'
  if len(np.unique(m[a]))<2:a=groups==g;level='group'
  if len(np.unique(m[a]))<2:a=allrows;level='all'
  D=np.c_[np.ones(a.sum()),design(a,(X,e,mode))];T=np.c_[np.ones(b.sum()),design(b,(X,e,mode))];v=y[a]/100;w=weights(a);mu=np.average(v,weights=w);assert 0<mu<1;intercept=float(np.log(mu/(1-mu)));start=np.zeros(D.shape[1]);start[0]=intercept
  H=(D.T@(w[:,None]*D))*(mu*(1-mu));H[1:,1:]+=np.eye(H.shape[0]-1);L0=cholesky(H,lower=True);invL=solve_triangular(L0,np.eye(len(L0)),lower=True);Q=invL[:,1:]@invL[:,1:].T;Z=D@invL.T
  def fun(theta):
   eta=intercept+Z@theta;loss=np.dot(w,np.logaddexp(0,eta)-v*eta)+.5*np.dot(theta,Q@theta);grad=Z.T@(w*(expit(eta)-v))+Q@theta;return loss,grad
  res=minimize(fun,np.zeros(D.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':300,'ftol':1e-13,'gtol':1e-7,'maxls':40});beta=start+invL.T@res.x;value,grad=fun(res.x);norm=float(np.max(abs(grad)));eta=D@beta;loss2=float(np.dot(w,np.logaddexp(0,eta)-v*eta)+.5*np.dot(beta[1:],beta[1:]));g2=D.T@(w*(expit(eta)-v));g2[1:]+=beta[1:];gp=float(np.max(abs(invL@g2-grad)));assert res.success and norm<=1e-4 and abs(value-loss2)<1e-7 and gp<1e-8,(name,r,res.message,norm)
  pred[b]=100*expit(T@beta);role=str(role_labels[r]);models[name][role]=dict(beta=beta.tolist(),level=level,rows=int(a.sum()),matches=list(map(int,np.unique(m[a]))));diagnostics.append(dict(branch=branch,model=name,role=role,level=level,rows=int(a.sum()),iterations=int(res.nit),gradient=norm,objective=float(value),objective_parity=abs(value-loss2),gradient_parity=gp));print(branch,name,role,norm,flush=True)
 train_predictions.append(pred)
model=dict(branch=branch,training_ids=sorted(ids_set),training_rows=len(d),reference_features=ref_names,context_features=feature_names,exposure_features=['E/10','(E/10)**2','E/10*x','E/10*z'],phase_columns=phase_names,role_group=role_group,reference=ref_models,models=models,reference_alpha=100,bandwidth_m=10,logistic_slope_penalty=1,intercept_penalty=0,weighting='equal match total within fitted target population, rescaled to row count',coordinate_convention='attack aligned metres; normalized position = metres / half pitch dimension',target_sha=sha(P),archive_sha=sha(archive),source_hashes={n:sha((O/"src"/branch)/n) for n in ['run_primary.py','run_bounded.py','exposure.cpp']},exposure_lineage=lineage)
(out/'model.tmp').write_text(json.dumps(model,indent=2));(out/'model.tmp').replace(out/'model.json');pd.DataFrame(diagnostics).to_csv(out/'fit_diagnostics.csv',index=False);np.savez_compressed(out/'training_predictions.npz',keys=d[['match','period','frame','player']].to_numpy(),actual=y,exposure=e,predictions=np.column_stack(train_predictions));print('FIT COMPLETE',branch,flush=True)
