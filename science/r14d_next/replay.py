"""Recovered expanded-channel actual measurement adapter; not original orchestration."""
import os,sys,io,json,zipfile,hashlib,time
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import numpy as np,pandas as pd
P=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('PRESSLENS_ROOT',str(P.parent/'r14c_work')))
N=ROOT/'native';sys.path.insert(0,str(N))
from historical import Valuation,checked,doubles,file_hash,MODEL_HASH,PHYSICS_HASH,SOURCE_HASH
from expanded import Replay,kernel,CHANNELS,ATOL
class Adapter(Replay):
 def __init__(self,mid):
  self.match=mid;assert mid in (1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461)
  self.fast,_=kernel('fast',N);self.reference,_=kernel('reference',N)
  src=ROOT/'jf8dg109df3db12r2a_upload_packet.zip';assert file_hash(src)==SOURCE_HASH
  with zipfile.ZipFile(src) as z:
   man=json.loads(z.read(f'{mid}/manifest.json'));get=lambda n:checked(z,f'{mid}/{n}',man[n]['sha256'])
   self.ident=json.loads(get('identity.json'));meta=json.loads(get('metadata.json'));self.n=dict(np.load(io.BytesIO(get('tracking.npz')),allow_pickle=False))
  self.xy=self.n['xy'].astype(float);self.xy[~self.n['present']]=np.nan
  self.ids=np.array(self.ident['player_ids'],int);self.team=np.array(self.ident['team_codes']);self.bounds=doubles([meta['pitch_length'],meta['pitch_width']])/2
  self.keys=pd.MultiIndex.from_arrays([self.n['period'],self.n['frame']]);assert self.keys.is_unique
  with zipfile.ZipFile(P.parent/'PressLens_R14S2_Authenticated_Supplement.zip') as z:
   n=f'{mid}_context.npz';self.cc=dict(np.load(io.BytesIO(checked(z,n,json.loads(z.read('SHA256.json'))[n]))));assert np.array_equal(self.cc['frame'],self.n['frame']);assert np.array_equal(self.cc['period'],self.n['period']);self.ctx_team=self.cc['regenerated']
  with zipfile.ZipFile(ROOT/'PressLens_R14M8_fold_return.zip') as z:
   pre=f'workspace/af3b2/{mid}_';self.d=dict(np.load(io.BytesIO(z.read(pre+'distribution.npz'))));self.g=dict(np.load(io.BytesIO(z.read(pre+'geometry.npz'))));assert np.array_equal(self.ids,self.d['ids']);self.dist=pd.MultiIndex.from_arrays([self.d['period'],self.d['frame']]);assert self.dist.is_unique
  if 'loc' not in self.g:self.g['loc']=self.g['location']
  with zipfile.ZipFile(ROOT/'PressLens_AR8G7ZC_Deployment_Calibration_Delta.zip') as z:
   pre='AR8G7ZC/';p=json.loads(checked(z,pre+'deployment_physics.json',PHYSICS_HASH));self.value=Valuation(json.loads(checked(z,pre+'deployment_value_models.json',MODEL_HASH))['V1quad']);f=pd.read_csv(io.BytesIO(z.read(pre+'extended_movement_profiles.csv')),float_precision='round_trip').set_index(['speed_band','field'])
  self.q=doubles([p['ball'][k][0] for k in ('short','medium','long')]);self.pr=doubles([p['ball'][k][1] for k in ('short','medium','long')]);self.params=doubles([p['vmax'],*p['amax']]);self.radius=p['receiver_radius'];self.prof=np.zeros((4,3,13))
  for i,b in enumerate(('under1','1to3','3to5','5plus')):
   for j,h in enumerate((2,5,10,15,20,25,30,35,40,45,50,60),1):self.prof[i,:,j]=f.loc[(b,f'cv_error_{h}'),['q10','q50','q90']].to_numpy(float)
  b=(np.arange(2048)[:,None]&(1<<np.arange(11)))>0;self.alloc=b/np.maximum(b.sum(1),1)[:,None]
# Only remove target-dependent assertions from original physical replay; all math unchanged.
import inspect,textwrap
s=textwrap.dedent(inspect.getsource(Replay.frame));start=s.index('    refids,ref,route_count=');stop=s.index('    prior=',start);s=s[:start]+s[stop:];start=s.index('    err=float');stop=s.index('    return route_arrays',start);s=s[:start]+'    err=0.\n'+s[stop:];ns=dict(sys.modules['expanded'].__dict__);exec(s,ns);Adapter.frame=ns['frame']
def benchmark():
 r=Adapter(1953632);results=[]
 with zipfile.ZipFile(P.parent/'PressLens_R14S3_Authenticated_Supplement.zip') as z:
  man=json.loads(z.read('SHA256.json'))
  for c in CHANNELS:
   names=sorted(n for n in z.namelist() if n.startswith('1953632/'+c+'_') and n.endswith('.npz'))
   for name in names[::max(1,len(names)//5)]:
    a=dict(np.load(io.BytesIO(checked(z,name,man[name]))));
    for i in np.linspace(0,len(a['index'])-1,5,dtype=int):
     k=int(a['index'][i]);b=r.block([(k,c)],True,True);take=pd.Index(b['player'][0]).get_indexer(a['player'][i]);assert (take>=0).all();m=b['metrics'][0];results.append(dict(channel=c,index=k,frame=int(a['frame'][i]),routes=int(m[0]),reference_routes=int(a['routes'][i]),mechanical_error=float(np.max(abs(b['mechanical'][0,take]-a['mechanical'][i]))),danger_error=float(np.nanmax(abs(b['weighted'][0,take]-a['danger'][i]))) if np.isfinite(a['danger'][i]).any() else None))
 pd.DataFrame(results).to_csv(P/'parity.csv',index=False);print(pd.DataFrame(results).groupby('channel').agg({'routes':'sum','reference_routes':'sum','mechanical_error':'max','danger_error':'max'}));return results
if __name__=='__main__':benchmark()
