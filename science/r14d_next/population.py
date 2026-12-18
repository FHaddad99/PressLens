"""Reconstructed frozen instantaneous population runner. Candidate adapter; no fit."""
from historical_adapter import *
import multiprocessing as mp
from collections import Counter
from functools import partial
import inspect,textwrap
# Preserve native masks, valuation and original block arithmetic. Separate origin/receiver speed guards.
class Population(HistoricalAdapter):
 def expanded_frame(self,k,ch,audit=False,full_receiver=True):
  if k<6 or self.n['frame'][k]-self.n['frame'][k-6]!=6 or self.n['period'][k]!=self.n['period'][k-6]:return None
  period,frame=self.keys[k];team=self.ctx_team[k]
  if team not in (0,1):return None
  sign=1 if self.ident['attacking_side_reference'][str((int(period),int(team)))][0]=='left_to_right' else -1
  h=self.xy[k-6:k+1];pace=np.linalg.norm(np.diff(h[-4:],axis=0),axis=2).max(0)*10
  good=np.isfinite(h).all((0,2))&(pace<=12);gd=good if ch!='anticipatory' else np.isfinite(h[-4:]).all((0,2))&(pace<=12)
  di=np.flatnonzero(gd&(self.team==1-team))
  if len(di)!=11:return None
  origins_att=np.flatnonzero(good&(self.team==team));rec_good=good&(np.linalg.norm(np.diff(h,axis=0),axis=2).max(0)*10<=12) if full_receiver else good
  att=np.flatnonzero(rec_good&(self.team==team));
  if not len(att):return None
  vel=(h[-1]-h[3])/.3;acc=(vel-(h[3]-h[0])/.3)/.3;receiver=np.column_stack((att,h[-1,att],vel[att],acc[att]));line2=np.sort(sign*h[-1,di,0])[-2];dp,dv=doubles(h[-1,di]),doubles(vel[di])
  if ch=='spatial':
   if not len(origins_att):return None
   origins=[(j,h[-1,j],1/len(origins_att)) for j in origins_att]
  elif ch=='moving_ball':origins=[(-1,self.n['ball'][k,:2],1.)]
  else:
   j=self.dist.get_loc((period,frame));origins=[(i,self.g['loc'][j,i],p) for i,p in enumerate(self.d['probability'][j]) if p>0 and self.team[i]==team]
  route_arrays=[]
  for i,o,p in origins:
   if not np.isfinite(o).all() or np.any(abs(o)>self.bounds):continue
   line=max(0,sign*o[0],line2);rec=doubles(receiver[(att!=i)&(sign*receiver[:,1]-line<-.5)])
   if not len(rec):continue
   args=(rec,dp,dv,doubles(o),self.bounds,self.q,self.pr,self.params,self.radius,self.prof);r,m=self.fast(*args)
   if audit:
    b,mm=self.reference(*args);assert np.array_equal(b[:,:5],r[:,:5]) and np.array_equal(mm,m) and np.array_equal(mm[:,0],b[:,5])
   if not len(r):continue
   robust=np.where((m>0).all(1),np.bitwise_or.reduce(m,axis=1),0);dst=r[:,3:5];d=dst-o;L=np.linalg.norm(d,axis=1);b=(L>=15).astype(int)+(L>=30);features=np.column_stack((L,L*self.q[b,1],np.hypot(self.bounds[0]-sign*dst[:,0],dst[:,1]),sign*d[:,0]));route_arrays.append((int(i),float(p),r[:,:3].astype(np.int32),robust,features))
  if not route_arrays:return None
  prior=sum(p for _,p,*_ in route_arrays);mechanical=100*sum(p*self.alloc[mask].mean(0) for _,p,_,mask,_ in route_arrays)/prior
  return route_arrays,self.ids[di],mechanical,0.,int(1-team),sum(p for _,_,p in origins)
 def frame(self,k,ch,audit):return self.cached[(k,ch)]
 def batch(self,ch,ks,audit=False):
  if ch=='historical':
   rows=[]
   for k in ks:
    k=int(k);r=self.historical_frame(k,audit=audit)
    if r is None:continue
    r['sae']=r['mechanical']-r['expected'];r['danger_sae']=r['danger']-r['danger_expected'];rows.append(r)
   return rows
  self.cached={}
  for k in ks:
   k=int(k);r=self.expanded_frame(k,ch,audit=audit)
   if r is not None:self.cached[k,ch]=r
  if not self.cached:return []
  keys=list(self.cached);b=self.block(keys,False,False);rows=[]
  for j,(k,c) in enumerate(keys):
   ex=expected(self,k,c,b['player'][j],self.role,self.phase)
   if ex is None:raise ValueError(('invalid expected context',self.match,k,c))
   em,ed=ex;am=self.cached[k,c][2];ad=b['weighted'][j];m=b['metrics'][j];assert np.isfinite(am).all() and (am>=0).all() and am.sum()<=100+1e-10
   rows.append(dict(index=k,period=int(b['period'][j]),frame=int(b['frame'][j]),team=int(b['team'][j]),player=b['player'][j],routes=int(m[0]),mechanical=am,expected=em,sae=am-em,free_expected=np.full(11,np.nan),danger=ad,danger_expected=ed if np.isfinite(ad).all() else np.full(11,np.nan),danger_sae=ad-ed,supported_routes=int(m[1]),positive_routes=int(m[2]),positive_mass=float(m[3]),restricted_mass=float(m[4]),mechanical_prior=float(m[7]),danger_prior=float(m[6])))
  self.cached={};return rows

def archived(mid=1953632):
 assert mid==1953632;data={}
 with zipfile.ZipFile(P.parent/'PressLens_R14S3_Authenticated_Supplement.zip') as z:
  man=json.loads(z.read('SHA256.json'))
  for c in ('historical',*CHANNELS):
   chunks=[dict(np.load(io.BytesIO(checked(z,n,man[n])))) for n in sorted(z.namelist()) if n.startswith(f'{mid}/{c}_') and n.endswith('.npz')];data[c]={k:np.concatenate([a[k] for a in chunks]) for k in chunks[0]}
 return data

def boundary():
 r=Population(1953632);d=archived();out=[];xy=r.xy;finite=np.isfinite(xy).all(2);speed=np.linalg.norm(np.diff(xy,axis=0),axis=2)*10
 for c in CHANNELS:
  a=d[c];bad=[]
  for k in a['index']:
   h=xy[k-6:k+1];short=np.isfinite(h).all((0,2))&(np.linalg.norm(np.diff(h[-4:],axis=0),axis=2).max(0)*10<=12);full=np.isfinite(h).all((0,2))&(np.linalg.norm(np.diff(h,axis=0),axis=2).max(0)*10<=12)
   if np.any(short&~full&(r.team==r.ctx_team[k])):bad.append(int(k))
  for k in bad:
   i=np.searchsorted(a['index'],k);assert a['index'][i]==k
   s=r.expanded_frame(k,c,full_receiver=False);f=r.expanded_frame(k,c,full_receiver=True)
   out.append(dict(channel=c,index=k,archived=int(a['routes'][i]),short_routes=sum(len(t[3]) for t in s[0]) if s else 0,full_routes=sum(len(t[3]) for t in f[0]) if f else 0))
 df=pd.DataFrame(out,columns=['channel','index','archived','short_routes','full_routes']);df.to_csv(P/'receiver_boundary.csv',index=False);print(df.groupby('channel').agg({'index':'count','archived':'sum','short_routes':'sum','full_routes':'sum'}));print('short mismatches',(df.short_routes!=df.archived).sum(),'full mismatches',(df.full_routes!=df.archived).sum());print(df[df.full_routes!=df.archived].head(20))
if __name__=='__main__':boundary()
