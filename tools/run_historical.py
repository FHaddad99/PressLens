"""Portable historical-only adapter; original frozen physical and expectation functions."""
import os,sys,io,json,hashlib,zipfile,argparse
from pathlib import Path
if not __debug__:raise RuntimeError('Do not use optimized Python (-O)')
base=Path(__file__).resolve().parents[1]
w=base/'runtime'/'science'
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
for name,h in json.loads((base/'tools/science_asset_pins.json').read_text()).items():
 if hashlib.sha256((w/name).read_bytes()).hexdigest()!=h:raise ValueError('Frozen asset mismatch: '+name)
os.environ['PRESSLENS_ROOT']=str(w/'r14c_work');sys.path.insert(0,str(w/'r14d_next'))
from population import Population
from historical_adapter import *
from reconstruct_context import reconstruct
class HistoricalOnly(HistoricalAdapter):
 def __init__(self,mid,n,ident,meta,cc,ph):
  self.match=mid;self.n=n;self.ident=ident;self.cc=cc;self.ctx_team=cc['regenerated'];self.ids=np.array(ident['player_ids'],int);self.team=np.array(ident['team_codes']);self.xy=n['xy'].astype(float);self.xy[~n['present']]=np.nan;self.bounds=doubles([meta['pitch_length'],meta['pitch_width']])/2;self.keys=pd.MultiIndex.from_arrays([n['period'],n['frame']]);assert self.keys.is_unique and np.array_equal(cc['frame'],n['frame']) and np.array_equal(cc['period'],n['period'])
  self.fast,_=kernel('fast',N);self.reference,_=kernel('reference',N)
  with zipfile.ZipFile(ROOT/'PressLens_AR8G7ZC_Deployment_Calibration_Delta.zip') as z:
   pre='AR8G7ZC/';man=json.loads(z.read(pre+'manifest.json'));p=json.loads(checked(z,pre+'deployment_physics.json',PHYSICS_HASH));v=json.loads(checked(z,pre+'deployment_value_models.json',MODEL_HASH));self.histvalue=Valuation(v['V1context']);f=pd.read_csv(io.BytesIO(checked(z,pre+'extended_movement_profiles.csv',man['extended_movement_profiles.csv'])),float_precision='round_trip').set_index(['speed_band','field'])
  self.q=doubles([p['ball'][k][0] for k in ('short','medium','long')]);self.pr=doubles([p['ball'][k][1] for k in ('short','medium','long')]);self.params=doubles([p['vmax'],*p['amax']]);self.radius=p['receiver_radius'];self.prof=np.zeros((4,3,13))
  for i,b in enumerate(('under1','1to3','3to5','5plus')):
   for j,h in enumerate((2,5,10,15,20,25,30,35,40,45,50,60),1):self.prof[i,:,j]=f.loc[(b,f'cv_error_{h}'),['q10','q50','q90']].to_numpy(float)
  b=(np.arange(2048)[:,None]&(1<<np.arange(11)))>0;self.alloc=b/np.maximum(b.sum(1),1)[:,None]
  self.role={x['id']:x['player_role']['acronym'] if x.get('player_role') else 'SUB' for x in meta['players']};self.phase={};teams=[meta['home_team']['id'],meta['away_team']['id']]
  for row in ph.itertuples():
   for f in range(row.frame_start,row.frame_end):self.phase.setdefault((f,teams.index(row.team_in_possession_id)),[]).append((str(row.team_in_possession_phase_type).lower(),str(row.team_out_of_possession_phase_type).lower()))
 batch=Population.batch

def load_match(mid, archive, pins):
 pre=f'matches/{mid}/{mid}_'
 with zipfile.ZipFile(archive) as z:
  get=lambda n:checked(z,pre+n,pins[pre+n]);meta=json.loads(get('match.json'));assert meta['id']==mid;teams=[meta['home_team']['id'],meta['away_team']['id']];roster={int(x['id']):teams.index(x['team_id']) for x in meta['players']};ids=sorted(roster,key=str);ix={x:i for i,x in enumerate(ids)};ph=pd.read_csv(io.BytesIO(get('phases_of_play.csv')),low_memory=False);ev=pd.read_csv(io.BytesIO(get('dynamic_events.csv')),low_memory=False);assert set(ph.match_id)==set(ev.match_id)=={mid};frames=[];periods=[];actors=[];xys=[];balls=[]
  for line in io.BytesIO(get('tracking_extrapolated.jsonl')):
   q=json.loads(line)
   if q['period'] is None:continue
   frames.append(int(q['frame']));periods.append(int(q['period']));actors.append((q.get('possession') or {}).get('player_id'));xy=np.full((len(ids),2),np.nan);seen=set()
   for p in q['player_data']:
    pid=p['player_id'];assert pid in ix and pid not in seen;seen.add(pid)
    if p['x'] is not None and p['y'] is not None:xy[ix[pid]]=[p['x'],p['y']]
   xys.append(xy);b=q.get('ball_data') or {};balls.append([b.get(k) for k in ('x','y','z')])
 observed={pid for pid,j in ix.items() if np.isfinite(np.asarray(xys)[:,j,:]).all(1).any()}
 event_teams={int(p):set(map(int,g.team_id.dropna().unique())) for p,g in ev.dropna(subset=['player_id']).groupby('player_id')}
 if any(event_teams.get(p)!= {teams[roster[p]]} for p in observed):raise ValueError('Player identity gate failed')
 n=dict(frame=np.array(frames,np.int64),period=np.array(periods,np.int16),xy=np.array(xys),ball=np.array(balls,float));n['present']=np.isfinite(n['xy']).all(2);assert all(a<b for a,b in zip(zip(periods,frames),list(zip(periods,frames))[1:]));directions={}
 for p in set(periods):
  side=meta['home_team_side'][p-1];assert side in ('left_to_right','right_to_left');directions[str((p,0))]=[side];directions[str((p,1))]=['right_to_left' if side=='left_to_right' else 'left_to_right']
 for row in ph.itertuples():
  # phase side cross-check when period field exists
  if hasattr(row,'period'):assert row.attacking_side==directions[str((int(row.period),teams.index(row.team_in_possession_id)))][0]
 ident=dict(player_ids=ids,team_codes=[roster[x] for x in ids],attacking_side_reference=directions);cc=reconstruct(n['period'],n['frame'],np.array(actors,float),{x:i for i,x in enumerate(teams)},ev,ph)
 return HistoricalOnly(mid,n,ident,meta,cc,ph)


def main():
 p=argparse.ArgumentParser();p.add_argument('archive',type=Path);p.add_argument('provenance',type=Path);p.add_argument('match',type=int,choices=[1874553,1886347,1996435,2007721,2010085]);p.add_argument('--start',type=int,default=0);p.add_argument('--count',type=int,default=256);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 if a.start<0 or not 1<=a.count<=256:raise ValueError('Invalid batch bounds')
 local=json.loads(a.provenance.read_text());pins={r['member']:r['original']['sha256'] for r in local['members'] if r['original']['matches_upload']}
 r=load_match(a.match,a.archive,pins);q=np.flatnonzero(r.cc['window']&np.isfinite(r.cc['actor']));keys=q[a.start:a.start+a.count];rows=r.batch('historical',keys)
 def clean(x):
  if isinstance(x,np.ndarray):return clean(x.tolist())
  if isinstance(x,np.generic):return clean(x.item())
  if isinstance(x,float) and not np.isfinite(x):return None
  if isinstance(x,list):return [clean(v) for v in x]
  if isinstance(x,dict):return {k:clean(v) for k,v in x.items()}
  return x
 result=clean(dict(match=a.match,queue_length=len(q),requested=keys,rows=rows));a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(result,allow_nan=False));print('Processed',len(keys),'candidates; supported',len(rows))
if __name__=='__main__':main()
