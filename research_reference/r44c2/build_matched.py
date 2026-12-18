"""Reconcile matched-support comparisons on the current archived R4.3 export.
No new measurements, model refits, or eligibility reconstruction. Both frameworks
must share each certified edge, channel, defending team and ordered roster.
"""
import base64,bisect,gzip,hashlib,io,json,re,zipfile,sys
from pathlib import Path
from collections import defaultdict,Counter
import numpy as np
ROOT=Path(__file__).parent; D=ROOT/'site/data'; meta=json.loads((D/'matches.json').read_text()); index=json.loads((D/'index.json').read_text())['matches']; native=json.loads((D/'analytics.json').read_text())['rows']; native_lookup={(r['match'],r['framework'],r['player_id'],r['phase']):r for r in native}
ref=ROOT/'site/viewer/PressLens_R21B_Viewer.html'; assert hashlib.sha256(ref.read_bytes()).hexdigest()=='ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201'
s=ref.read_text(); payload=json.loads(gzip.decompress(base64.b64decode(re.search(r'<script id="pl-full-payload" type="text/plain">([^<]+)</script>',s)[1]))); anchor_interrupt={(int(r['period']),int(r['frame'])) for r in payload['old'] if r.get('interruption')}; anchor_phases=json.loads(re.search(r'const plDefPhaseRows=(\{[^;]+\});',s)[1]); del payload,s
labels={'medium_block':'Mid-block','low_block':'Low block','high_block':'High block','defending_transition':'Defensive transition','defending_direct':'Defending direct play','defending_set_play':'Defending set play','defending_quick_break':'Defending quick break','chaotic':'Chaotic'}
phase_names=list(labels.values())+['Unallocated phase','All phases']; pids={s:i for i,s in enumerate(phase_names)}
def read(info):
 b=(D/info['file']).read_bytes(); assert hashlib.sha256(b).hexdigest()==info['sha256']; r=json.loads(gzip.decompress(b));assert len(r)==info['frames'];return r
z=zipfile.ZipFile(sys.argv[1]); cpdir=ROOT/'matched_checkpoints';cpdir.mkdir(exist_ok=True)
for mid in sys.argv[2:] or meta:
 m=meta[mid];cp=cpdir/(mid+'.json')
 if cp.exists():continue
 t=read(m['actions']) if 'frames' in m['actions'] else None
 if t is None:
  raw=(D/m['actions']['file']).read_bytes();assert hashlib.sha256(raw).hexdigest()==m['actions']['sha256']; t=json.loads(gzip.decompress(raw))
 phases=defaultdict(list)
 if mid=='1899585':
  interrupt=anchor_interrupt
  for p,arr in anchor_phases.items():phases[int(p)]=[(int(a[0]),int(a[1]),int(a[2]),a[3],i) for i,a in enumerate(arr)]
 else:
  ctx=np.load(io.BytesIO(z.read(mid+'_context.npz')));interrupt=set(zip(map(int,ctx['period'][ctx['interruption_gap']]),map(int,ctx['frame'][ctx['interruption_gap']]))); assert len(ctx['frame'])==m['frames']
  for i,a in enumerate(t['phases']):
   team=int(a['team_in_possession_id']); assert team in [m['home_id'],m['away_id']];phases[int(a['period'])].append((int(a['frame_start']),int(a['frame_end']),1 if team==m['home_id'] else 0,a['team_out_of_possession_phase_type'],i))
 for p in phases:phases[p].sort()
 starts={p:[a[0] for a in arr] for p,arr in phases.items()}
 def phase(p,f):
  arr=phases[p];j=bisect.bisect_right(starts[p],f)-1;return arr[j] if j>=0 and f<arr[j][1] and (j==0 or f>=arr[j-1][1]) else None
 ids={str(k):i for i,k in enumerate(m['players'])}; N=len(ids); sums=np.zeros((2,len(phase_names),N,2)); counts=np.zeros((len(phase_names),N),dtype=np.int64); census=Counter(); maxdiff=0
 for ch,c in index[mid]['channels'].items():
  mr=read(c['mechanical']); dr=read(c['danger']); edges=[]; pp=[]; mv=[]; dv=[]; scopes=[]
  for key,d in dr.items():
   if not d['edge']:continue
   p,f=map(int,key.split('|')); prev=f'{p}|{f-1}'; a=mr.get(key); b=mr.get(prev); e=dr.get(prev)
   assert a and b and e and a['edge'],(mid,ch,key,'danger edge lacks mechanical support'); assert a['channel']==b['channel']==d['channel']==e['channel']==ch;assert a['team']==b['team']==d['team']==e['team'];assert a['players']==b['players']==d['players']==e['players']
   ph=phase(p,f);ph2=phase(p,f-1);scope=labels[ph[3]] if ph and ph==ph2 and ph[2]==d['team'] and ph[3] in labels and (p,f) not in interrupt and (p,f-1) not in interrupt else 'Unallocated phase';census[scope]+=1;census['All phases']+=1
   pp.append([ids[str(x)] for x in d['players']]);mv.append((a['instant'],b['instant']));dv.append((d['instant'],e['instant']));scopes.append(pids[scope])
  assert len(pp)==c['danger']['edges'];
  if not pp:continue
  player=np.asarray(pp); mv=.05*np.asarray(mv).sum(axis=1);dv=.05*np.asarray(dv).sum(axis=1);phase_idx=np.broadcast_to(np.asarray(scopes)[:,None],player.shape)
  for pi in [phase_idx,np.full_like(player,pids['All phases'])]:
   np.add.at(counts,(pi,player),1)
   for k,v in enumerate([mv,dv]):
    for j in range(2):np.add.at(sums[k,:,:,j],(pi,player),v[:,:,j])
 rows=[];inv=list(ids);complete=index[mid]['complete']['danger']
 for p,i in zip(*np.where(counts>0)):
  n=int(counts[p,i]);id=inv[i];ph=phase_names[p]
  for k,basis in enumerate(['mechanical','danger']):
   r=native_lookup[mid,basis,id,ph];aa,ee=map(float,sums[k,p,i]);out={**r,'app':aa,'epp':ee,'sae':aa-ee,'exposure':n/10,'complete':complete};rows.append(out)
   if basis=='danger':
    assert abs(r['exposure']-out['exposure'])<1e-8
    maxdiff=max(maxdiff,abs(r['app']-aa),abs(r['epp']-ee));assert maxdiff<1e-8
 cp.write_text(json.dumps({'rows':rows,'edge_counts':dict(census),'danger_native_max_error':maxdiff}));print(mid,len(rows),census['All phases'],maxdiff,flush=True)
if all((cpdir/(mid+'.json')).exists() for mid in meta):
 parts={mid:json.loads((cpdir/(mid+'.json')).read_text()) for mid in meta};rows=[r for x in parts.values() for r in x['rows']]; expected=sum(c['danger']['edges'] for m in index.values() for c in m['channels'].values());assert expected==sum(x['edge_counts']['All phases'] for x in parts.values()); assert len(rows)==2*sum(r['framework']=='danger' for r in native)
 (D/'matched_analytics.json').write_text(json.dumps({'scope':'Intersection of certified mechanical and danger edges in the current archived export; no withheld cohorts restored. Same phase/interruption rules as R4.3.','rows':rows},separators=(',',':'))); (ROOT/'matched_audit.json').write_text(json.dumps({'matches':len(parts),'rows':len(rows),'shared_edges':expected,'danger_native_max_error':max(x['danger_native_max_error'] for x in parts.values()),'by_match':{k:v['edge_counts'] for k,v in parts.items()}},indent=2));print('DONE',len(rows),expected,flush=True)
