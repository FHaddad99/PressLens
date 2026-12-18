"""Reconstructed historical adapter. Candidate until archived parity checks pass."""
from context import *
from historical import Valuation
import importlib.util
spec=importlib.util.spec_from_file_location('histinfer',F/'historical/inference.py');hi=importlib.util.module_from_spec(spec);spec.loader.exec_module(hi)
hmodels={s:json.loads((F/f'historical/{s}/model.json').read_text()) for s in ('aware','free')}
class HistoricalAdapter(Adapter):
 def __init__(self,mid):
  super().__init__(mid);self.role,self.phase=meta(self);self.histvalue=Valuation(json.loads((F/'valuation/AR8G7ZC/deployment_value_models.json').read_text())['V1context'])
 def historical_frame(self,k,full_speed=True,audit=False):
  cc=self.cc;actor=cc['actor'][k];o=doubles(self.n['ball'][k,:2]);per,fr=self.keys[k]
  if k<6 or self.n['frame'][k]-self.n['frame'][k-6]!=6 or self.n['period'][k]!=self.n['period'][k-6] or not np.isfinite(actor) or not np.isfinite(o).all() or not np.any(self.ids==actor):return None
  actor=int(np.flatnonzero(self.ids==actor)[0]);team=int(self.team[actor]);
  if team not in (0,1):return None
  h=self.xy[k-6:k+1];dh=h[-4:];pace=np.linalg.norm(np.diff(dh,axis=0),axis=2).max(0)*10;gd=np.isfinite(dh).all((0,2))&(pace<=12);di=np.flatnonzero(gd&(self.team==1-team));
  if len(di)!=11:return None
  good=np.isfinite(h).all((0,2))&(np.linalg.norm(np.diff(h if full_speed else dh,axis=0),axis=2).max(0)*10<=12);att=np.flatnonzero(good&(self.team==team)&(np.arange(len(self.ids))!=actor));
  if not len(att):return None
  sign=1 if self.ident['attacking_side_reference'][str((int(per),team))][0]=='left_to_right' else -1;line=max(0,sign*o[0],np.sort(sign*h[-1,di,0])[-2]);att=att[sign*h[-1,att,0]-line<-.5];
  if not len(att):return None
  vel=(h[-1]-h[3])/.3;acc=(vel-(h[3]-h[0])/.3)/.3;rec=doubles(np.column_stack((att,h[-1,att],vel[att],acc[att])));dp,dv=doubles(h[-1,di]),doubles(vel[di]);args=(rec,dp,dv,o,self.bounds,self.q,self.pr,self.params,self.radius,self.prof);r,m=self.fast(*args)
  if audit:
   rr,mm=self.reference(*args);assert np.array_equal(rr[:,:5],r[:,:5]) and np.array_equal(mm,m)
  if not len(r):return None
  robust=np.where((m>0).all(1),np.bitwise_or.reduce(m,axis=1),0);a=self.alloc[robust];mechanical=100*a.mean(0);dst=r[:,3:5];d=dst-o;L=np.linalg.norm(d,axis=1);b=(L>=15).astype(int)+(L>=30);geo=np.column_stack((L,L*self.q[b,1],np.hypot(self.bounds[0]-sign*dst[:,0],dst[:,1]),sign*d[:,0]));feat=np.column_stack((geo,np.full(len(r),np.linalg.norm(h[-1,actor]-o)),np.linalg.norm(vel[r[:,0].astype(int)],axis=1)));value,support=self.histvalue.evaluate(feat);w=np.maximum(value,0)*support
  primary=cc['cohort'][k]=='explicit' and not cc['interruption_gap'][k] and not cc['pass_gap'][k] and not (abs(o)>self.bounds).any();danger=100*(w@a)/w.sum() if primary and w.sum()>0 else np.full(11,np.nan)
  players=self.ids[di];opp=h[-1,self.team==team];opp=opp[np.isfinite(opp).all(1)];ph=self.phase.get((fr,team),[]);ap,dp=ph[0] if len(ph)==1 else ('unavailable','unavailable');roles=[self.role.get(int(x),'SUB') for x in players]
  frame=dict(ball_x_fraction=float(o[0]*sign/self.bounds[0]),ball_y_fraction=float(o[1]*sign/self.bounds[1]),pitch_length=self.bounds[0]*2,pitch_width=self.bounds[1]*2,opponent_x_mean=opp[:,0].mean()*sign,opponent_y_mean=opp[:,1].mean()*sign,opponent_x_span=np.ptp(opp[:,0]),opponent_y_span=np.ptp(opp[:,1]),opponent_count=len(opp),attack_phase=ap,defend_phase=dp)
  pred={s:hi.predict_frame(mod,frame,players,roles,o*sign,dst*sign,eligible=True) for s,mod in hmodels.items()};ex={s:np.asarray(v['expected_pp']) if v['status']=='supported' else np.full(11,np.nan) for s,v in pred.items()};x=me.design(o[None]*sign,opp.mean(0)[None]*sign,np.ptp(opp,axis=0)[None],np.array([len(opp)]),self.bounds*2,np.array([ap]),np.array([dp]),labels);de=infer(x,np.array([roles]),dm['channels']['historical'])[0][0] if primary and w.sum()>0 else np.full(11,np.nan)
  return dict(index=k,period=int(per),frame=int(fr),team=1-team,player=players,routes=len(r),mechanical=mechanical,expected=ex['aware'],free_expected=ex['free'],danger=danger,danger_expected=de,supported_routes=int(support.sum()) if primary else 0,positive_mass=float(w.sum()) if primary else np.nan,restricted_mass=float(w[robust>0].sum()) if primary else np.nan)
def benchmark():
 r=HistoricalAdapter(1953632);results=[]
 with zipfile.ZipFile(P.parent/'PressLens_R14S3_Authenticated_Supplement.zip') as z:
  man=json.loads(z.read('SHA256.json'));names=sorted(n for n in z.namelist() if n.startswith('1953632/historical_') and n.endswith('.npz'))
  for name in names[::3]:
   a=dict(np.load(io.BytesIO(checked(z,name,man[name]))));
   for i in np.linspace(0,len(a['index'])-1,7,dtype=int):
    k=int(a['index'][i]);b=r.historical_frame(k,audit=True);assert b is not None;take=pd.Index(b['player']).get_indexer(a['player'][i]);assert (take>=0).all();rec=dict(index=k,frame=int(a['frame'][i]),routes=b['routes'],reference_routes=int(a['routes'][i]));
    for key in ['mechanical','expected','free_expected','danger','danger_expected']:
     q=b[key][take];v=a[key][i];rec[key+'_missing_mismatch']=int(np.count_nonzero(np.isfinite(q)!=np.isfinite(v)));rec[key+'_error']=float(np.max(abs(q-v))) if np.isfinite(q).all() and np.isfinite(v).all() else None
    results.append(rec)
 df=pd.DataFrame(results);df.to_csv(P/'historical_parity.csv',index=False);print(df.max().to_string());print(df[df.routes!=df.reference_routes].head().to_string());print(df.describe().to_string())
if __name__=='__main__':benchmark()
