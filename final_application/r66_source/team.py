"""Team aggregation on certified primary edges; no model inference."""
import json,gzip,hashlib,math
from collections import defaultdict
from pathlib import Path

def read(p):
 return json.loads(gzip.decompress(p.read_bytes()) if p.suffix=='.gz' else p.read_bytes())
def require(x,msg):
 if not x: raise ValueError(msg)
def build(data, player=None):
 idx=read(data/'index.json')['matches']; meta=read(data/'matches.json'); player=player or read(data/'dashboard_r21b.json.gz')
 output={'matches':{},'rows':[],'series':[]}; expected=defaultdict(lambda:[0,0,0]); phase=defaultdict(lambda:[0,0,0]); seen=set()
 for mid,m in meta.items():
  output['matches'][mid]={'home':m['home'],'away':m['away'],'home_id':str(m['home_id']),'away_id':str(m['away_id']),'population':player.get('matches',{}).get(mid,{}).get('population','unknown')}
  for ch,co in idx[mid]['channels'].items():
   if ch not in ('historical','anticipatory','spatial'):continue
   regs={}
   for basis in ('mechanical','danger'):
    info=co.get(basis,{})
    if info.get('status')!='available':continue
    p=data/info['file']; require(hashlib.sha256(p.read_bytes()).hexdigest()==info['sha256'],str(p)); regs[basis]=read(p)
    require(sum(bool(r['edge']) for r in regs[basis].values())==info['edges'],'edge count')
   for basis,reg in regs.items():
    for key,r in reg.items():
     if not r['edge']:continue
     period,frame=map(int,key.split('|')); prev=reg.get(f'{period}|{frame-1}'); require(prev and prev['team']==r['team'] and prev['players']==r['players'] and prev['channel']==r['channel']==ch,'edge continuity')
     require(len(r['players'])==len(set(r['players']))==len(r['instant'])==len(prev['instant'])==11,'roster')
     require(r['team'] in (0,1),'team'); tid=str(m['home_id'] if r['team']==0 else m['away_id'])
     other=regs.get('danger' if basis=='mechanical' else 'mechanical',{}); o=other.get(key); op=other.get(f'{period}|{frame-1}'); matched=bool(o and o['edge'])
     if matched: require(op and o['players']==r['players'] and o['team']==r['team'] and op['players']==prev['players'] and op['team']==prev['team'],'matched roster')
     vals=[.05*math.fsum(v[j] for x in (prev,r) for v in x['instant']) for j in (0,1)]; require(all(math.isfinite(x) for x in vals),'nonfinite')
     for support in ('native','matched') if matched else ('native',):
      k=(mid,tid,basis,support); edge=(k,period,frame); require(edge not in seen,'duplicate primary edge'); seen.add(edge)
      a=expected[k]; a[0]+=vals[0];a[1]+=vals[1];a[2]+=1
      # Separate period/source-frame bins; never bridge gaps in integration.
      b=phase[(k,period,frame//300)]; b[0]+=vals[0];b[1]+=vals[1];b[2]+=1
  print('Team edges:',mid,flush=True)
 # Existing phase-integrated player data: exactly 11 players per certified edge.
 rows=defaultdict(lambda:[0,0,0]); contributors=[]
 for support in ('native','matched'):
  for r in player[support]:
   k=(str(r['match']),str(r['team_id']),r['framework'],support); a=rows[(k,r['phase'])];a[0]+=r['app'];a[1]+=r['epp'];a[2]+=round(r['exposure']*10)
   contributors.append({'phase':r['phase'],'key':list(k),'player':r['player'],'id':str(r['player_id']),'app':r['app'],'epp':r['epp']})
 for k,a in expected.items():
  b=rows[(k,'All phases')]; require(b[2]==11*a[2] and all(abs(a[j]-b[j])<1e-6 for j in (0,1)),f'player/team reconciliation {k}: {a} vs {b}')
  phases=[v for (kk,p),v in rows.items() if kk==k and p!='All phases']; require(sum(v[2] for v in phases)==b[2] and all(abs(sum(v[j] for v in phases)-b[j])<1e-6 for j in (0,1)),f'phase reconciliation {k}')
 for (k,p),v in rows.items():
  require(k in expected and v[2]%11==0,'phase roster exposure'); output['rows'].append({'key':list(k),'phase':p,'app':v[0],'epp':v[1],'seconds':v[2]/110})
 for (k,p,b),v in phase.items():output['series'].append({'key':list(k),'period':p,'bin':b,'app':v[0],'epp':v[1],'seconds':v[2]/10})
 output['contributors']=contributors
 return output
