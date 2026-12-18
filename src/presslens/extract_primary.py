"""Extract full-match primary certified edge totals from authenticated R20L22 HTML.
Only Python standard library; no refitting, no external data. Reproduces R20L16 edge policy.
"""
from pathlib import Path
import base64,bisect,csv,gzip,hashlib,json,re,struct,sys
from collections import defaultdict, Counter
ROOT=Path(__file__).resolve().parent
viewer=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'viewer/PressLens_R20L22_Viewer.html'
out=Path(sys.argv[2]) if len(sys.argv)>2 else ROOT/'data'
out.mkdir(parents=True,exist_ok=True)
raw=viewer.read_bytes(); sha=hashlib.sha256(raw).hexdigest(); assert sha=='afc5cb29b2f7645e6fbe2d7ca0eca195463854d377c421f07d14934245b34d65',sha
s=raw.decode(); dec=lambda x:json.loads(gzip.decompress(base64.b64decode(x)))
m=dec(re.search(r'<script id="pl-full-payload" type="text/plain">([^<]+)</script>',s)[1]); track=gzip.decompress(base64.b64decode(m['track'])); n=len(m['clocks']); assert n==60511
frames=struct.unpack_from('<'+'i'*n,track); periods=track[4*n:5*n]; keys=[f'{p}|{f}' for p,f in zip(periods,frames)]; assert len(set(keys))==n
interrupt={f'{r["period"]}|{r["frame"]}' for r in m['old'] if r.get('interruption')}
phases=json.loads(re.search(r'const plDefPhaseRows=(\{[^;]+\});',s)[1]); starts={p:[x[0] for x in z] for p,z in phases.items()}
def phase_at(p,f):
 p=str(p); j=bisect.bisect_right(starts[p],f)-1; a=phases[p][j] if j>=0 else None;return a if a and f<a[1] else None
labels={'medium_block':'Mid-block','low_block':'Low block','high_block':'High block','defending_transition':'Defensive transition','defending_direct':'Defending direct play','defending_quick_break':'Defending quick break','defending_set_play':'Defending set play','chaotic':'Chaotic','all':'All phases'}
meta=m['d']; names=dict(zip(meta['ids'],meta['names'])); teams=dict(zip(meta['ids'],meta['teams'])); counts={}; table=[]; summary=[]
for basis in ['mechanical','danger']:
 regs={c:dec(v) for c,v in m['reg'][basis].items()}; reg={k:regs[c][k] for k,c in m['primary'].items() if k in regs[c]}; totals=defaultdict(lambda:[0.,0.,0]); edges=Counter(); maxerr=0.; sequences=defaultdict(list)
 for j in range(1,n):
  k,prev=keys[j],keys[j-1];q,p=reg.get(k),reg.get(prev)
  if not q or not q.get('edge') or not p: continue
  assert periods[j]==periods[j-1] and frames[j]-frames[j-1]==1 and q['team']==p['team'] and set(q['players'])==set(p['players'])
  a,b=phase_at(periods[j],frames[j]),phase_at(periods[j-1],frames[j-1]); scopes=['all']; edges['all']+=1
  if k not in interrupt and prev not in interrupt and a and a is b and a[2]==q['team'] and a[3] in labels:
   scopes.append(a[3]);edges[a[3]]+=1
  pm=dict(zip(p['players'],p['instant']))
  for id,(x,y) in zip(q['players'],q['instant']):
   assert teams[id]==q['team']; u,v=pm[id]; aa=.05*(x+u);ee=.05*(y+v)
   for scope in scopes:
    z=totals[(id,scope)];z[0]+=aa;z[1]+=ee;z[2]+=1
 for (id,scope),(a,e,ne) in sorted(totals.items()):
  t=ne/10; table.append(dict(match=meta['match'],player_id=id,player=names[id],team=meta['home'] if teams[id]==0 else meta['away'],framework=basis,phase=labels[scope],actual_pp_seconds=a,expected_pp_seconds=e,sae_pp_seconds=a-e,exposure_seconds=t,avg_app=a/t,avg_epp=e/t,avg_sae=(a-e)/t))
 counts[basis]=dict(edges); summary.append({'framework':basis,'primary_frames':len(reg),'edges':edges['all'],'phase_edges':sum(v for k,v in edges.items() if k!='all'),'unallocated_phase_edges':edges['all']-sum(v for k,v in edges.items() if k!='all'),'players':sum(1 for i,p in totals if p=='all')})
 del regs,reg
with (out/'primary_player_phase.csv').open('w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=list(table[0]));w.writeheader();w.writerows(table)
expected={'mechanical':{'all':26312,'high_block':3831,'medium_block':8363,'low_block':6909,'defending_transition':959,'defending_direct':1483,'defending_quick_break':331,'defending_set_play':1271,'chaotic':3000},'danger':{'all':23577,'high_block':3178,'medium_block':6792,'low_block':6734,'defending_transition':879,'defending_direct':1479,'defending_quick_break':292,'defending_set_play':1263,'chaotic':2811}}
assert counts==expected,(counts,expected)
audit={'source_viewer_sha256':sha,'match':meta['match'],'source_frames':n,'rows':len(table),'summary':summary,'edge_counts':counts,'previous_audit_exact_edge_count_parity':True,'units':{'aggregate':'PP seconds','average':'PP','exposure':'certified seconds'},'scope':'retrospective development match; no independent validation; no cross-channel double count'}
(out/'primary_extraction_audit.json').write_text(json.dumps(audit,indent=2)+'\n');print(json.dumps(audit,indent=2))
