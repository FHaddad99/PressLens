import base64,bisect,csv,gzip,hashlib,io,json,re,zipfile
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
ROOT=Path(__file__).parent; D=ROOT/'site/data'
meta=json.loads((D/'matches.json').read_text()); index=json.loads((D/'index.json').read_text())['matches']; totals=json.loads((D/'totals.json').read_text()); ref=ROOT/'site/viewer/PressLens_R21B_Viewer.html'
assert hashlib.sha256(ref.read_bytes()).hexdigest()=='ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201'
s=ref.read_text(); payload=json.loads(gzip.decompress(base64.b64decode(re.search(r'<script id="pl-full-payload" type="text/plain">([^<]+)</script>',s)[1]))); anchor_interrupt={(int(r['period']),int(r['frame'])) for r in payload['old'] if r.get('interruption')}; anchor_phases=json.loads(re.search(r'const plDefPhaseRows=(\{[^;]+\});',s)[1]);del payload,s
roles={'CF':'Forwards','RW':'Forwards','LW':'Forwards','LF':'Forwards','RF':'Forwards','RM':'Midfielders','LM':'Midfielders','AM':'Midfielders','DM':'Midfielders','LDM':'Midfielders','RDM':'Midfielders','CB':'Centre-backs','RCB':'Centre-backs','LCB':'Centre-backs','RB':'Full-backs / Wing-backs','LB':'Full-backs / Wing-backs','LWB':'Full-backs / Wing-backs','RWB':'Full-backs / Wing-backs','GK':'Goalkeepers'}
labels={'medium_block':'Mid-block','low_block':'Low block','high_block':'High block','defending_transition':'Defensive transition','defending_direct':'Defending direct play','defending_quick_break':'Defending quick break','defending_set_play':'Defending set play','chaotic':'Chaotic'}
def read(info):
 b=(D/info['file']).read_bytes();assert hashlib.sha256(b).hexdigest()==info['sha256'];return json.loads(gzip.decompress(b))
rows=[];seq=[];audit={}; z=zipfile.ZipFile('/mnt/data/r3foundation/restored_workspace/PressLens_R14S2_Authenticated_Supplement.zip')
checkpoint=ROOT/"checkpoints";checkpoint.mkdir(exist_ok=True)
for mid,m in meta.items():
 cp=checkpoint/(mid+".json")
 if cp.exists():
  saved=json.loads(cp.read_text());rows.extend(saved["rows"]);seq.extend(saved["sequences"]);audit.update(saved["audit"]);continue
 r0=len(rows);s0=len(seq)
 t=read(m['actions']); phases=defaultdict(list)
 if mid=='1899585':
  interrupt=anchor_interrupt
  for p,arr in anchor_phases.items():phases[int(p)]=[(int(a[0]),int(a[1]),int(a[2]),a[3],i) for i,a in enumerate(arr)]
 else:
  ctx=np.load(io.BytesIO(z.read(mid+'_context.npz')));interrupt=set(zip(map(int,ctx['period'][ctx['interruption_gap']]),map(int,ctx['frame'][ctx['interruption_gap']]))); assert len(ctx['frame'])==m['frames']
  for i,a in enumerate(t['phases']):
   team=int(a['team_in_possession_id']); assert team in [m['home_id'],m['away_id']]; phases[int(a['period'])].append((int(a['frame_start']),int(a['frame_end']),1 if team==m['home_id'] else 0,a['team_out_of_possession_phase_type'],i))
 for p in phases:phases[p].sort()
 starts={p:[a[0] for a in arr] for p,arr in phases.items()}
 def phase(p,f):
  arr=phases[p];j=bisect.bisect_right(starts[p],f)-1;return arr[j] if j>=0 and f<arr[j][1] and (j==0 or f>=arr[j-1][1]) else None
 for basis in ['mechanical','danger']:
  acc=defaultdict(lambda:[0.,0.,0]); counts=Counter(); candidates=defaultdict(list)
  for ch,c in index[mid]['channels'].items():
   info=c[basis];reg=read(info); run=[];last=None
   def flush():
    if len(run)<100 or mid=='2011166':return
    vals=np.stack([r[2] for r in run]);cs=np.concatenate([np.zeros((1,*vals.shape[1:])),np.cumsum(vals,axis=0)]); sums=cs[100:]-cs[:-100];sign=vals[:,:,0]-vals[:,:,1];sg=np.concatenate([np.zeros((1,sign.shape[1])),np.cumsum(sign>0,axis=0)]);pos=sg[100:]-sg[:-100];ng=np.concatenate([np.zeros((1,sign.shape[1])),np.cumsum(sign<0,axis=0)]);neg=ng[100:]-ng[:-100]; scores=(sums[:,:,0]-sums[:,:,1])/10
    for k,id in enumerate(run[0][3]):
     for direction in [1,-1]:
      # Retain up to six candidates per run, excluding overlapping windows.
      order=np.argsort(-direction*scores[:,k],kind='stable'); chosen=[]
      for j in order:
       if direction*scores[j,k]<=0:break
       if any(abs(int(j)-a)<100 for a in chosen):continue
       chosen.append(int(j));p,f,*_=run[j];a,e=map(float,sums[j,k]);candidates[(id,run[0][4],direction)].append(dict(match=mid,framework=basis,player_id=str(id),phase=run[0][4],channel=ch,period=p,start=f-1,end=f+99,app=a,epp=e,sae=a-e,consistency=float((pos if direction==1 else neg)[j,k]/100)))
       if len(chosen)==6:break
   for key,r in sorted(reg.items(),key=lambda kv:tuple(map(int,kv[0].split('|')))):
    if not r['edge']:continue
    p,f=map(int,key.split('|'));prev=reg[f'{p}|{f-1}'];assert r['team']==prev['team'] and r['players']==prev['players'];ids=r['players'];v=.05*(np.array(r['instant'])+np.array(prev['instant']));a=phase(p,f);b=phase(p,f-1);scope=labels[a[3]] if a and a==b and a[2]==r['team'] and a[3] in labels and (p,f) not in interrupt and (p,f-1) not in interrupt else 'Unallocated phase';counts[scope]+=1;counts['All phases']+=1
    for id,x in zip(ids,v):
     for sc in ['All phases',scope]:
      val=acc[(str(id),sc)];val[0]+=float(x[0]);val[1]+=float(x[1]);val[2]+=1
    marker=(p,f-1,tuple(ids),scope,a)
    if scope=='Unallocated phase' or last!=marker:
     flush();run=[]
    if scope!='Unallocated phase':run.append((p,f,v,ids,scope))
    last=(p,f,tuple(ids),scope,a)
   flush()
  for (id,sc),v in acc.items():
   player=m['players'][id];role=player['role'];team=m['home'] if player['team']==m['home_id'] else m['away'];a,e,n=map(float,v);rows.append(dict(match=mid,framework=basis,player_id=id,player=player['name'],team=team,team_id=player['team'],role=role,group=roles.get(role,'Unresolved'),phase=sc,app=a,epp=e,sae=a-e,exposure=n/10,complete=index[mid]['complete'][basis]))
  for k,arr in candidates.items():
   chosen=[]
   for r in sorted(arr,key=lambda r:-k[2]*r['sae']):
    if any(r['period']==x['period'] and r['start']<x['end'] and x['start']<r['end'] for x in chosen):continue
    chosen.append(r)
    if len(chosen)==3:break
   seq.extend(chosen)
  audit[mid+'|'+basis]=dict(counts);print(mid,basis,dict(counts),flush=True)
 cp.write_text(json.dumps({"rows":rows[r0:],"sequences":seq[s0:],"audit":{k:v for k,v in audit.items() if k.startswith(mid+"|")}}))
# reconcile full totals and anchor original phase table
lookup={(r['match'],r['framework'],r['player_id'],r['phase']):r for r in rows};err=0
for r in totals:
 k=(r['match'],r['framework'],r['player_id'],'All phases');v=lookup[k];assert abs(v['exposure']-float(r['exposure_seconds']))<1e-8;err=max(err,abs(v['app']-float(r['app_pp_seconds'])),abs(v['epp']-float(r['epp_pp_seconds'])))
assert err<1e-8
print('aggregate max error',err,flush=True)
with zipfile.ZipFile('/mnt/data/PressLens_R21B_Integrated_Analytics_Continuation.zip') as zz: anchor=list(csv.DictReader(io.StringIO(zz.read('data/primary_player_phase.csv').decode())))
for r in anchor:
 v=lookup[(r['match'],r['framework'],r['player_id'],r['phase'])];assert abs(v['exposure']-float(r['exposure_seconds']))<1e-8,(r,v);assert abs(v['app']-float(r['actual_pp_seconds']))<1e-8;assert abs(v['epp']-float(r['expected_pp_seconds']))<1e-8
(D/'analytics.json').write_text(json.dumps({'rows':rows,'sequences':seq,'scope':'Current R4.2D exported support; phase containment and archived interruption masks; 2011166 sequences excluded pending disputed-frame provenance.'},separators=(',',':')));(ROOT/'analytics_audit.json').write_text(json.dumps({'edge_counts':audit,'rows':len(rows),'sequences':len(seq),'aggregate_max_error':err,'anchor_records':len(anchor)},indent=2));print('DONE',len(rows),len(seq),len(anchor))
