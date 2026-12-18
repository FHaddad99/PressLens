from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd,json,hashlib,zipfile,io
from sklearn.linear_model import Ridge
O=Path(__file__).resolve().parent;R=O.parent
P=R/'PressLens_OAS_SAE_A23_Validated/player_frame_target.csv.gz';E=R/'PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip';S=R/'jf8dg109df3db12r2a_upload_packet.zip'
def sha(p):
 h=hashlib.sha256()
 with open(p,'rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
assert sha(P)=='ccef582e8d41591ed8ac8b2227b8af67d8e1d6b7fb1396daca74ed790e433865';assert sha(E)=='ea60f465c9d336bedd1ded4fe5222ac9c0c37f826657f3aaee9c3d03dac0ae33';assert sha(S)=='c6378aa7522b8d63c5bfbe220770a6576ad6d3559a48ba2f1acc83388bc93d66'
d=pd.read_csv(P,usecols=["match","period","frame","player","suppression_pp","role","role_group","ball_x_fraction","ball_y_fraction","pitch_length","pitch_width","defender_x_attack","defender_y_attack","opponent_x_mean","opponent_y_mean","opponent_x_span","opponent_y_span","opponent_count","attack_phase","defend_phase","routes","actor","team","ball_x_attack","ball_y_attack","cohort","defender_detected"]);d=d.sort_values(['match','period','frame','player']).reset_index(drop=True);m=d.match.to_numpy();ids=np.unique(m);assert len(ids)==13 and not set(ids)&{1925299,1996435,1927964};assert (d.groupby(['match','period','frame']).size()==11).all();assert not d.duplicated(['match','period','frame','player']).any()
y=d.suppression_pp.to_numpy();roles=d.role.to_numpy();groups=d.role_group.to_numpy();x=d.ball_x_fraction.to_numpy();z=d.ball_y_fraction.to_numpy();L=d.pitch_length.to_numpy();W=d.pitch_width.to_numpy();scale=np.c_[L/2,W/2];Y=d[['defender_x_attack','defender_y_attack']].to_numpy()/scale
f=d.iloc[::11];xx=f.ball_x_fraction.to_numpy();zz=f.ball_y_fraction.to_numpy();geo=np.c_[xx,zz,xx*xx,xx*zz,zz*zz];opp=np.c_[f.opponent_x_mean*2/f.pitch_length,f.opponent_y_mean*2/f.pitch_width,f.opponent_x_span/f.pitch_length,f.opponent_y_span/f.pitch_width,(f.opponent_count-10)/2];phase=pd.get_dummies(f[['attack_phase','defend_phase']].fillna('unavailable'),dtype=float).to_numpy();A=np.c_[geo,opp,phase];spatial=np.c_[geo,xx**3,xx*xx*zz,xx*zz*zz,zz**3,opp,xx[:,None]*opp,zz[:,None]*opp,opp**2];X=np.c_[spatial,phase,xx[:,None]*phase,zz[:,None]*phase];assert np.isfinite(X).all()
for col in ['ball_x_fraction','ball_y_fraction','pitch_length','pitch_width','opponent_x_mean','opponent_y_mean','opponent_x_span','opponent_y_span','opponent_count','attack_phase','defend_phase','actor','routes','team','ball_x_attack','ball_y_attack']:
 assert (d[col].fillna('__missing__').to_numpy()==np.repeat(f[col].fillna('__missing__').to_numpy(),11)).all(),col
# Numeric role codes avoid repeated object-string comparisons.
role_labels,roles=np.unique(roles,return_inverse=True);group_labels,groups=np.unique(groups,return_inverse=True)
def weights(a):
 _,inv,cnt=np.unique(m[a],return_inverse=True,return_counts=True);w=1/cnt[inv];return w*len(w)/w.sum()
def design(a,F):
 ix=np.flatnonzero(a);base=F[0][ix//11];e=F[1];mode=F[2]
 if mode==0:return base
 u=e[ix]/10
 if mode==1:return np.c_[base,u]
 return np.c_[base,u,u*u,u*x[ix],u*z[ix]]
def fit_predict(train,test,F,target,clip):
 out=np.empty((test.sum(),)+target.shape[1:]);
 for r in np.unique(roles[test]):
  b=test&(roles==r);a=train&(roles==r);g=groups[np.flatnonzero(b)[0]]
  if len(np.unique(m[a]))<2:a=train&(groups==g)
  if len(np.unique(m[a]))<2:a=train
  assert not (a&test).any();out[roles[test]==r]=np.clip(Ridge(alpha=100).fit(design(a,F),target[a],sample_weight=weights(a)).predict(design(b,F)),*clip)
 return out
# Full-population fractional-logistic sensitivity. Identical penalty and objective to the initial attempt;
# transform parameter coordinates with the Hessian at the intercept-only start.
from scipy.linalg import cholesky,solve_triangular
from scipy.special import expit
from scipy.optimize import minimize
from threadpoolctl import threadpool_limits
threadpool_limits(limits=2)
C=O/'primary';B=O/'bounded';B.mkdir(exist_ok=True);finger=sha(Path(__file__));primary_code=sha(O/'run_primary.py');kernel=sha(O/'exposure.cpp');source=sha(P)
# free unused reference design data; shared frame-level X remains.
del A,geo,opp,phase,spatial,Y,scale

def bounded_fit(train,test,F):
 out=np.empty(test.sum());details=[];models=[]
 for r in np.unique(roles[test]):
  b=test&(roles==r);a=train&(roles==r);g=groups[np.flatnonzero(b)[0]];level='role'
  if len(np.unique(m[a]))<2:a=train&(groups==g);level='group'
  if len(np.unique(m[a]))<2:a=train;level='all'
  assert not (a&test).any()
  A=np.c_[np.ones(a.sum()),design(a,F)];T=np.c_[np.ones(b.sum()),design(b,F)];v=y[a]/100;w=weights(a)
  mu=np.average(v,weights=w);assert 0<mu<1;intercept=float(np.log(mu/(1-mu)));start=np.zeros(A.shape[1]);start[0]=intercept
  # Objective L = sum w*(log(1+exp(eta))-y*eta) + .5*sum(beta[1:]^2).
  H=(A.T@(w[:,None]*A))*(mu*(1-mu));H[1:,1:]+=np.eye(H.shape[0]-1);L=cholesky(H,lower=True);invL=solve_triangular(L,np.eye(len(L)),lower=True);Q=invL[:,1:]@invL[:,1:].T;Z=A@invL.T
  def fun(theta):
   eta=intercept+Z@theta;loss=np.dot(w,np.logaddexp(0,eta)-v*eta)+.5*np.dot(theta,Q@theta);grad=Z.T@(w*(expit(eta)-v))+Q@theta;return loss,grad
  result=minimize(fun,np.zeros(A.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':300,'ftol':1e-13,'gtol':1e-7,'maxls':40});theta=result.x;beta=start+invL.T@theta;value,grad=fun(theta);norm=float(np.max(abs(grad)))
  raw=T@beta;out[roles[test]==r]=100*expit(raw)
  # independently verify transformed objective and gradient against original coefficients.
  eta=A@beta;loss2=float(np.dot(w,np.logaddexp(0,eta)-v*eta)+.5*np.dot(beta[1:],beta[1:]));g2=A.T@(w*(expit(eta)-v));g2[1:]+=beta[1:];grad_error=float(np.max(abs(invL@g2-grad)));assert abs(value-loss2)<1e-7 and grad_error<1e-8
  accepted=bool(result.success and norm<=1e-4);details.append(dict(role=str(role_labels[r]),level=level,n=int(a.sum()),test_rows=int(b.sum()),converged=bool(result.success),accepted=accepted,iterations=int(result.nit),objective=float(value),preconditioned_gradient_inf=norm,objective_parity=float(abs(value-loss2)),gradient_parity=grad_error));models.append(dict(role=str(role_labels[r]),beta=beta.tolist()))
 return out,details,models
for outer in ids:
 te=m==outer;tr=~te;path=B/f'{outer}.npz';meta=B/f'{outer}.json';ep=C/f'{outer}_exposure.npy';em=C/f'{outer}_exposure.json';ec=json.loads(em.read_text());assert ec['code']==primary_code and ec['kernel']==kernel and ec['output']==sha(ep);assert len(ec['lineage'])==13
 for row in ec['lineage']:assert row['outer']==outer and set(row['training'])==set(ids)-{outer,row['target']}
 if meta.exists():
  q=json.loads(meta.read_text());assert q['code']==finger and q['source']==source and q['exposure']==ec['output'] and q['output']==sha(path);continue
 e=np.load(ep);assert np.isfinite(e).all() and len(e)==len(d);out=[];diag={};models={}
 for name,mode in [('NF-5a',0),('NF-5',2)]:
  pred,info,beta=bounded_fit(tr,te,(X,e,mode));assert np.isfinite(pred).all() and ((pred>=0)&(pred<=100)).all();out.append(pred);diag[name]=info;models[name]=beta
 pp=np.column_stack(out);tmp=B/f'{outer}.tmp.npz';np.savez_compressed(tmp,pred=pp,keys=d.loc[te,['match','period','frame','player']].to_numpy());tmp.replace(path);q=dict(code=finger,source=source,exposure=ec['output'],output=sha(path),details=diag,models=models);tmp=meta.with_suffix('.tmp');tmp.write_text(json.dumps(q));tmp.replace(meta);print('bounded fold',outer,np.abs(y[te,None]-pp).mean(0),'accepted',sum(x['accepted'] for g in diag.values() for x in g),'/',sum(len(g) for g in diag.values()),'maxiter',max(x['iterations'] for g in diag.values() for x in g),flush=True)
