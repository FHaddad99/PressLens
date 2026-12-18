from pathlib import Path
import numpy as np,pandas as pd,json,hashlib,zipfile,io,sys
from scipy.stats import spearmanr
P=Path(__file__).resolve().parent; R=P.parent.parent
M=[1899585,1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461]; C={'historical':(800,18,18,'free'),'spatial':(300,18,38,'hybrid'),'anticipatory':(200,18,38,'hybrid'),'moving_ball':(200,18,18,'free')}
sha=lambda p:hashlib.file_digest(open(p,'rb'),'sha256').hexdigest()
# Source design is the frozen CMOD feature convention; model coefficients are separate.
sys.path.insert(0,str(P.parent/'cmod6a'));from inference import design
labels=json.loads((P.parent/'cmod6a/models.json').read_text())['phase_columns']
def source_features(z,c,ix):
 a=lambda k:z[c+'__'+k];role=a('role')[ix];b=a('ball_xy')[ix];mu=a('opponent_mean')[ix];span=a('opponent_span')[ix];cnt=a('opponent_count')[ix];ap=a('attack_phase')[ix];dp=a('defend_phase')[ix];dims=a('pitch_dimensions')
 if c=='historical':
  role=a('original_role')[ix]; b=np.column_stack([a('original_ball_x_attack')[ix,0],a('original_ball_y_attack')[ix,0]]);mu=np.column_stack([a('original_opponent_x_mean')[ix,0],a('original_opponent_y_mean')[ix,0]]);span=np.column_stack([a('original_opponent_x_span')[ix,0],a('original_opponent_y_span')[ix,0]]);cnt=a('original_opponent_count')[ix,0];ap=a('original_attack_phase')[ix,0];dp=a('original_defend_phase')[ix,0]
 return design(b,mu,span,cnt,dims,ap,dp,labels),role

def stat(x,y,w):return x.T@(x*w[:,None]),x.T@(y*w),float(w@(y*y))
def add(ss):return tuple(sum(s[i] for s in ss) for i in range(3))
def fit(s,n,p):a,b,_=s;return np.linalg.solve(a[:n,:n]+np.diag([1e-8]+[p]*(n-1)),b[:n])
def loss(s,b):a,v,q=s;n=len(b);return max(0,q-2*b@v[:n]+b@a[:n,:n]@b)
def infer(x,r,model):
 n=model['n'];nt=model['team_n'];raw=np.zeros(r.shape);fallback=np.zeros(r.shape,bool)
 for k in np.unique(r):
  i,j=np.where(r==k);co=model['coefficients'].get(str(k));fallback[i,j]=co is None;raw[i,j]=x[i,:n]@np.array(model['fallback'] if co is None else co)
 raw=np.maximum(raw,0);team=np.clip(x[:,:nt]@np.array(model['team_coef']),0,100);s=raw.sum(1);return np.divide(raw,s[:,None],out=np.full_like(raw,1/11),where=s[:,None]>0)*team[:,None],team,fallback,s==0

def run():
 B=zipfile.ZipFile(R/'PressLens_CMOD5B_Channel_Training_Population.zip'); BM=json.loads(B.read('MANIFEST.json')); D={};S={};pins={};checks=[];refs={};mods={};metrics=[];out={m:{} for m in M};scores=[]
 for m in M:
  raw=B.read(f'{m}.npz');assert hashlib.sha256(raw).hexdigest()==BM[f'{m}.npz'];z=np.load(io.BytesIO(raw));base=P.parent/'dw3s'/f'{m}.npz';h=P.parent/'dw4b2'/f'historical800_{m}.npz';sp=P.parent/'dw4t'/f'spatial300_{m}.npz';
  for f in [base,h,sp]:assert sha(f)==json.loads(f.with_suffix('.json').read_text())['sha256'];pins[str(f.relative_to(R))]=sha(f)
  basez=dict(np.load(base));hz=dict(np.load(h));sz=dict(np.load(sp));prev=np.load(P.parent/'dw4b2'/f'confirmation_{m}.npz');sprev=np.load(P.parent/'dw4t'/f'spatial_predictions_{m}.npz')
  for c,(lvl,n,nt,name) in C.items():
   orig={k.split('__',1)[1]:v for k,v in basez.items() if k.startswith(c+'__')}; a=hz if c=='historical' else sz if c=='spatial' else orig
   for tag,b in [('train',a),('test',orig)]:
    v=np.isfinite(b['danger']).all(1);assert np.isnan(b['danger'][~v]).all();ix=b['sampling'][v,0];x,r=source_features(z,c,ix);assert np.array_equal(r,b['role'][v]);assert np.array_equal(z[c+'__players'][ix],b['player'][v]);assert np.array_equal(z[c+'__frame'][ix],b['frame'][v]);assert np.array_equal(z[c+'__period'][ix],b['period'][v]);assert np.array_equal(z[c+'__actual_pp'][ix],b['mechanical'][v]);err=np.max(abs(x-b['design'][v]));assert err<1e-14
    d={k:b[k][v] for k in ['danger','role','player','period','frame']};d['x']=x;d['w']=b['sampling'][v,2]/b['sampling'][v,3];D[m,c,tag]=d;checks.append(dict(match=m,channel=c,cohort=tag,frames=len(x),max_design_error=err))
    if tag=='train':
     w=d['w']/d['w'].sum()*len(x);y=d['danger'];S[m,c,'TEAM']=stat(x,y.sum(1),w);S[m,c,'ALL']=stat(np.repeat(x,11,axis=0),y.ravel(),np.repeat(w,11));
     for k in np.unique(r):i,j=np.where(r==k);S[m,c,str(k)]=stat(x[i],y[i,j],w[i])
   refs[m,c]=sprev['300__hybrid'] if c=='spatial' else prev[f'{c}__{lvl}__{name}__0']
 for c,(lvl,n,nt,name) in C.items():
  roles=sorted(set(str(k) for m in M for k in np.unique(D[m,c,'train']['role'])));get=lambda ms,k:[S[m,c,k] for m in ms if (m,c,k) in S];penalties=[1.,10.,100.,1000.];si=[];st=[]
  for p in penalties:
   ind=[];team=[]
   for h in M:
    tr=[m for m in M if m!=h];g=fit(add(get(tr,'ALL')),n,p);err=den=0.
    for k in roles:
     if (h,c,k) not in S:continue
     a=S[h,c,k];tt=get(tr,k);b=fit(add(tt),n,p) if tt else g;err+=loss(a,b);den+=a[0][0,0]
    ind.append(err/den);a=S[h,c,'TEAM'];b=fit(add(get(tr,'TEAM')),nt,p);team.append(loss(a,b)/a[0][0,0])
   si.append(float(np.mean(ind)));st.append(float(np.mean(team)))
  pen=penalties[int(np.argmin(si))];tp=penalties[int(np.argmin(st))];model=dict(architecture=name,n=n,team_n=nt,individual_penalty=pen,team_penalty=tp,penalties=penalties,individual_cv_raw_mse=si,team_cv_raw_mse=st,coefficients={k:fit(add(get(M,k)),n,pen).tolist() for k in roles},fallback=fit(add(get(M,'ALL')),n,pen).tolist(),team_coef=fit(add(get(M,'TEAM')),nt,tp).tolist(),training_matches=M,selected_per_match=lvl,numeric_frames=sum(len(D[m,c,'train']['x']) for m in M));mods[c]=model
  for m in M:
   d=D[m,c,'test'];y=d['danger'];w=d['w']/d['w'].sum();p,t,f,z=infer(d['x'],d['role'],model);h=refs[m,c];assert h.shape==p.shape and np.isfinite(p).all() and (p>=0).all() and np.max(abs(p.sum(1)-t))<1e-10
   for tag,v in [('final_fit_replay',p),('held_match',h)]:
    e=v-y;metrics.append(dict(channel=c,match=m,cohort=tag,frames=len(y),mae=w@abs(e).mean(1),team_mae=w@abs(e.sum(1)),rmse=np.sqrt(w@(e*e).mean(1))))
   for k in np.unique(d['player']):i,j=np.where(d['player']==k);ww=w[i]/w[i].sum();scores.append(dict(channel=c,match=m,player=int(k),heldout=ww@(y[i,j]-h[i,j]),final=ww@(y[i,j]-p[i,j])))
   for tag,dd in [('train',D[m,c,'train']),('test',d)]:
    e,tt,ff,zz=infer(dd['x'],dd['role'],model);pre=f'{c}__{tag}__';out[m].update({pre+k:dd[k] for k in ['period','frame','player','danger','role']});out[m].update({pre+'expected':e,pre+'team':tt,pre+'fallback':ff,pre+'zero_share':zz});
   out[m][c+'__test__heldout']=h
  print(c,model['numeric_frames'],pen,tp,flush=True)
 (P/'models.json').write_text(json.dumps(dict(status='candidate_not_production',phase_columns=labels,channels=mods),indent=2));pd.DataFrame(checks).to_csv(P/'feature_replay.csv',index=False);pd.DataFrame(metrics).to_csv(P/'metrics.csv',index=False);p=pd.DataFrame(scores);p.to_csv(P/'player_replay.csv',index=False);summary=pd.DataFrame(metrics).groupby(['channel','cohort'])[['mae','team_mae','rmse']].mean().reset_index();summary.to_csv(P/'summary.csv',index=False);pd.DataFrame([dict(channel=c,rho=spearmanr(g.heldout,g.final).statistic,mae=np.mean(abs(g.heldout-g.final))) for c,g in p.groupby('channel')]).to_csv(P/'ranking.csv',index=False)
 for m,z in out.items():np.savez_compressed(P/f'deployment_{m}.npz',**z)
 (P/'source_pins.json').write_text(json.dumps(pins,indent=2));print(summary.to_string(index=False));print(pd.read_csv(P/'ranking.csv').to_string(index=False))
if __name__=='__main__':run()
