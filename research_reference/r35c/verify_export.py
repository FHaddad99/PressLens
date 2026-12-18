import json,gzip,hashlib,sys,math,csv
from pathlib import Path
from collections import defaultdict
root=Path(sys.argv[1]); index={'schema':'presslens.primary.v1','scope':'Private archived development measurement export; no fresh APP or eligibility; incomplete danger populations must not be compared as complete.','matches':{}}; rows_out=[]; sums=defaultdict(int); hashes=defaultdict(int)
for p in sorted(root.glob('*.audit.json')):
 mid=p.name.split('.')[0];a=json.loads(p.read_text());entry={'channels':{},'complete':{'mechanical':True,'danger':True}};index['matches'][mid]=entry;seen=defaultdict(set);pooled=defaultdict(lambda:[0.,0.,0]);
 for c,r in a.items():
  entry['channels'][c]={}
  for b in ('mechanical','danger'):
   q=r[b];f=root/f'{mid}_{c}_{b}.json.gz';raw=f.read_bytes();assert hashlib.sha256(raw).hexdigest()==q['sha256']; d=json.loads(gzip.decompress(raw));assert len(d)==q['frames'];assert not seen[b].intersection(d);seen[b].update(d);t=defaultdict(lambda:[0.,0.,0]);ne=0
   for k,x in d.items():
    assert x['channel']==c and x['team'] in (0,1) and len(set(x['players']))==len(x['players'])==len(x['instant'])==11
    assert all(len(pair)==2 and all(math.isfinite(v) and v>=-1e-10 for v in pair) for pair in x['instant'])
    if not x['edge']:continue
    period,frame=map(int,k.split('|'));y=d[f'{period}|{frame-1}'];assert y['team']==x['team'] and set(y['players'])==set(x['players']);ne+=1; prev=dict(zip(y['players'],y['instant']))
    for pl,(ap,ep) in zip(x['players'],x['instant']):
     u,v=prev[pl];z=t[str(pl)];z[0]+=.05*(ap+u);z[1]+=.05*(ep+v);z[2]+=1
   assert ne==q['edges'] and t.keys()==q['totals'].keys()
   for pl,z in t.items():
    assert all(abs(x-y)<1e-8 for x,y in zip(z,q['totals'][pl])); zz=pooled[b,pl];zz[0]+=z[0];zz[1]+=z[1];zz[2]+=z[2]
   withheld=b=='danger' and r['danger_hash_match'] is False
   if withheld:assert not d;entry['complete'][b]=False
   entry['channels'][c][b]={'file':f.name,'sha256':q['sha256'],'frames':len(d),'edges':ne,'status':'withheld_hash_mismatch' if withheld else 'available','provenance':'approved R21B' if mid=='1899585' else ('R18G cohort hash verified' if b=='danger' and c!='historical' else 'R17E archived checkpoint')};sums[b,'frames']+=len(d);sums[b,'edges']+=ne
  assert set(json.loads(gzip.decompress((root/f'{mid}_{c}_danger.json.gz').read_bytes()))).issubset(json.loads(gzip.decompress((root/f'{mid}_{c}_mechanical.json.gz').read_bytes())))
  if r['danger_hash_match'] is not None:hashes[c,str(r['danger_hash_match'])]+=1
 for (b,pl),(ap,ep,n) in pooled.items():rows_out.append(dict(match=mid,framework=b,player_id=pl,app_pp_seconds=ap,epp_pp_seconds=ep,sae_pp_seconds=ap-ep,exposure_seconds=n/10,avg_app=ap/(n/10),avg_epp=ep/(n/10),avg_sae=(ap-ep)/(n/10),complete_archived_support=entry['complete'][b]))
assert len(index['matches'])==13 and sums['mechanical','frames']==384092 and sums['mechanical','edges']==357586
index['totals']={b:{k:sums[b,k] for k in ('frames','edges')} for b in ('mechanical','danger')};index['hash_counts']={f'{k[0]}_{k[1]}':v for k,v in hashes.items()};index['player_records']=len(rows_out);(root/'index.json').write_text(json.dumps(index,indent=2)+'\n')
with (root/'player_totals.csv').open('w',newline='') as f:w=csv.DictWriter(f,fieldnames=list(rows_out[0]));w.writeheader();w.writerows(rows_out)
print(json.dumps({'matches':len(index['matches']),'totals':index['totals'],'hash_counts':index['hash_counts'],'player_records':len(rows_out),'complete_danger_matches':sum(v['complete']['danger'] for v in index['matches'].values())}))
