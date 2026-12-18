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
# Reference fitting sufficient statistics: normalized equal-match weights and unpenalized intercept.
# Cache each match's mean cross-products once; fit each exclusion combination without copying all rows.
AA=np.c_[np.ones(len(A)),A];stats={}
for mid in ids:
 for kind,labels in [('role',roles),('group',groups),('all',np.zeros(len(m),dtype=int))]:
  for r in np.unique(labels[m==mid]):
   ix=np.flatnonzero((m==mid)&(labels==r));F=AA[ix//11];T=Y[ix];stats[(int(mid),kind,int(r))]=(len(ix),F.T@F/len(ix),F.T@T/len(ix))
def ref_predict(train_ids,test):
 out=np.empty((test.sum(),2))
 for r in np.unique(roles[test]):
  b=test&(roles==r);g=groups[np.flatnonzero(b)[0]]
  for kind,label in [('role',r),('group',g),('all',0)]:
   ss=[stats[(int(i),kind,int(label))] for i in train_ids if (int(i),kind,int(label)) in stats]
   if len(ss)>=2 or kind=='all':break
  n=sum(s[0] for s in ss);G=sum(s[1] for s in ss)*n/len(ss);H=sum(s[2] for s in ss)*n/len(ss);G[1:,1:]+=100*np.eye(G.shape[0]-1);beta=np.linalg.solve(G,H);out[roles[test]==r]=np.clip(AA[np.flatnonzero(b)//11]@beta,-1,1)
 return out
routes={};ez=zipfile.ZipFile(E);sz=zipfile.ZipFile(S);man=json.loads(ez.read('AR8G7E/manifest.json'))
for mid in ids:
 f=d[m==mid].iloc[::11];raw=ez.read(f'AR8G7E/{mid}_routes.csv.gz');assert hashlib.sha256(raw).hexdigest()==man[f'{mid}_routes.csv.gz'];g=pd.read_csv(io.BytesIO(raw),compression='gzip',usecols=['period','frame','actor','x','y']);loc=pd.MultiIndex.from_frame(f[['period','frame']]).get_indexer(pd.MultiIndex.from_frame(g[['period','frame']]));g=g.loc[loc>=0];loc=loc[loc>=0];assert np.array_equal(np.bincount(loc,minlength=len(f)),f.routes.to_numpy());assert np.array_equal(g.actor.to_numpy(),f.actor.to_numpy()[loc]);I=json.loads(sz.read(f'{mid}/identity.json'));sign=np.array([1 if I['attacking_side_reference'][str((int(p),1-int(t)))][0]=='left_to_right' else -1 for p,t in zip(f.period,f.team)]);b=f[['ball_x_attack','ball_y_attack']].to_numpy()[loc];v=g[['x','y']].to_numpy()*sign[loc,None]-b;norm=(v*v).sum(1);assert (norm>0).all();routes[mid]=(loc,b,v,norm,f.routes.to_numpy());print('routes',mid,len(g),flush=True)
import ctypes
from scipy.special import expit
from scipy.optimize import minimize
lib=ctypes.CDLL(str(O/'exposure.so')); ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');lib.exposure.argtypes=[ctypes.c_int64,np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')]+[ptr]*5;lib.exposure.restype=None
del f,geo,opp,phase,spatial;
def exposure(mid,ref):
 k,b,v,norm,nr=routes[mid];n=len(nr);sums=np.zeros((n,11));lib.exposure(len(k),np.ascontiguousarray(k,dtype=np.int64),np.ascontiguousarray(b),np.ascontiguousarray(v),np.ascontiguousarray(norm),np.ascontiguousarray(ref),sums)
 p=100*sums/nr[:,None];assert abs(p.sum(1)-100).max()<1e-9;return p.ravel()
def pooled(train,test,F):
 out=np.empty(test.sum());gm={}
 for g in np.unique(groups[test]):
  a=train&(groups==g);gm[g]=Ridge(alpha=100).fit(design(a,F),y[a],sample_weight=weights(a))
 for r in np.unique(roles[test]):
  b=test&(roles==r);a=train&(roles==r);g=groups[np.flatnonzero(b)[0]];m0=gm[g];raw=m0.predict(design(b,F));
  if len(np.unique(m[a]))>=2:
   mod=Ridge(alpha=1000,fit_intercept=False).fit(np.c_[np.ones(a.sum()),design(a,F)],y[a]-m0.predict(design(a,F)),sample_weight=weights(a));raw+=mod.predict(np.c_[np.ones(b.sum()),design(b,F)])
  out[roles[test]==r]=np.clip(raw,0,100)
 return out
def bounded(train,test,F):
 out=np.empty(test.sum());details=[]
 for r in np.unique(roles[test]):
  b=test&(roles==r);a=train&(roles==r);g=groups[np.flatnonzero(b)[0]]
  if len(np.unique(m[a]))<2:a=train&(groups==g)
  if len(np.unique(m[a]))<2:a=train
  A=np.c_[np.ones(a.sum()),design(a,F)];T=np.c_[np.ones(b.sum()),design(b,F)];v=y[a]/100;w=weights(a);start=np.zeros(A.shape[1]);mu=np.clip(np.average(v,weights=w),1e-6,1-1e-6);start[0]=np.log(mu/(1-mu))
  def fun(beta):
   eta=A@beta;loss=np.dot(w,np.logaddexp(0,eta)-v*eta)+.5*np.dot(beta[1:],beta[1:]);grad=A.T@(w*(expit(eta)-v));grad[1:]+=beta[1:];return loss,grad
  res=minimize(fun,start,jac=True,method='L-BFGS-B',options={'maxiter':300,'ftol':1e-9,'gtol':1e-5});out[roles[test]==r]=100*expit(T@res.x);details.append(dict(role=str(role_labels[r]),converged=bool(res.success),iterations=int(res.nit)))
 return out,details
finger=sha(Path(__file__)); kernel_sha=sha(O/'exposure.cpp'); lineage=[];allpred=np.full((len(d),5),np.nan); C=O/'primary';C.mkdir(exist_ok=True)
for outer in ids:
 path=C/f'{outer}.npz';meta=C/f'{outer}.json';te=m==outer;tr=~te
 if meta.exists():
  q=json.loads(meta.read_text());assert q['code']==finger and q['kernel']==kernel_sha and q['output']==sha(path);allpred[te]=np.load(path)['pred'];lineage.extend(q['lineage']);continue
 ep=C/f'{outer}_exposure.npy';em=C/f'{outer}_exposure.json'
 if em.exists():
  ec=json.loads(em.read_text());assert ec['code']==finger and ec['kernel']==kernel_sha and ec['output']==sha(ep);e=np.load(ep);logs=ec['lineage']
 else:
  e=np.empty(len(d));logs=[]
  for inner in ids:
   test=m==inner;train=(m!=outer)&(m!=inner);train_ids=[i for i in ids if i!=outer and i!=inner];ref=ref_predict(train_ids,test)*scale[test];
   if outer==ids[0] and inner==ids[0]:
    direct=fit_predict(train,test,(A,None,0),Y,(-1,1))*scale[test];assert np.max(abs(direct-ref))<1e-8;print('reference sufficient-stat parity',np.max(abs(direct-ref)),flush=True)
   e[test]=exposure(inner,ref);logs.append(dict(outer=int(outer),target=int(inner),training=[int(i) for i in ids if i!=outer and i!=inner],rows=int(test.sum())))
  tmp=C/f'{outer}_exposure.tmp.npy';np.save(tmp,e);tmp.replace(ep);tmp=em.with_suffix('.tmp');tmp.write_text(json.dumps(dict(code=finger,kernel=kernel_sha,output=sha(ep),lineage=logs)));tmp.replace(em);print('exposure committed',outer,flush=True)
 assert np.isfinite(e).all();features=[(X,e,0),(X,e,1),(X,e,2)];details=[];pp=np.column_stack([*[fit_predict(tr,te,F,y,(0,100)) for F in features],pooled(tr,te,features[0]),pooled(tr,te,features[2])]);assert np.isfinite(pp).all();tmp=C/f'{outer}.tmp.npz';np.savez_compressed(tmp,pred=pp,exposure=e[te],keys=d.loc[te,['match','period','frame','player']].to_numpy());tmp.replace(path);q=dict(code=finger,kernel=kernel_sha,output=sha(path),lineage=logs,details=details);tmp=meta.with_suffix('.tmp');tmp.write_text(json.dumps(q));tmp.replace(meta);allpred[te]=pp;lineage.extend(logs);print('fold',outer,np.abs(y[te,None]-pp).mean(0),flush=True)
assert np.isfinite(allpred).all();names=['NF-0','NF-1','NF-2','NF-3','NF-4'];out=d[['match','period','frame','player','role','role_group','cohort','defend_phase','defender_detected','suppression_pp']].copy();out['zone']=pd.cut(z,[-np.inf,-1/3,1/3,np.inf],labels=['negative','central','positive']);out[names]=allpred;out.to_csv(O/'primary_predictions.csv.gz',index=False,compression={'method':'gzip','compresslevel':1});metrics=[]
for dim,gs in [('all',[('all',out)]),('match',out.groupby('match')),('role_group',out.groupby('role_group')),('zone',out.groupby('zone',observed=True)),('phase',out.groupby('defend_phase',dropna=False)),('cohort',out.groupby('cohort')),('detection',out.groupby('defender_detected'))]:
 for label,g in gs:
  for name in names:
   err=g.suppression_pp-g[name];metrics.append(dict(dimension=dim,group=label,spec=name,n=len(g),mae=err.abs().mean(),rmse=np.sqrt((err**2).mean()),bias=err.mean()))
pd.DataFrame(metrics).to_csv(O/'primary_validation.csv',index=False);(O/'primary_lineage.json').write_text(json.dumps(lineage,indent=2));print(pd.DataFrame(metrics).query('dimension=="all"').to_string(index=False))
