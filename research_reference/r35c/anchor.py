import sys,json,gzip,base64,re,hashlib,zipfile
from pathlib import Path
from collections import defaultdict
sha=lambda b:hashlib.sha256(b).hexdigest()
out=Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
with zipfile.ZipFile(sys.argv[1]) as z:raw=z.read('viewer/PressLens_R21B_Viewer.html')
assert sha(raw)=='ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201'
dec=lambda x:json.loads(gzip.decompress(base64.b64decode(x)))
m=dec(re.search(r'<script id="pl-full-payload" type="text/plain">([^<]+)</script>',raw.decode())[1]); result={}; mid=1899585
for c in ('historical','anticipatory','spatial'):
 result[c]={'source':'authenticated R21B viewer','viewer_sha256':sha(raw),'danger_hash_match':None,'danger_provenance':'exact archived approved values'}
 for basis in ('mechanical','danger'):
  rows={k:{j:r[j] for j in ('channel','team','players','instant','edge')} for k,r in dec(m['reg'][basis][c]).items() if m['primary'].get(k)==c};tot=defaultdict(lambda:[0.,0.,0]);edges=0
  for k,b in rows.items():
   if not b['edge']:continue
   p,f=map(int,k.split('|'));a=rows[f'{p}|{f-1}'];assert a['team']==b['team'] and set(a['players'])==set(b['players']);edges+=1;prev=dict(zip(a['players'],a['instant']))
   for pl,(x,y) in zip(b['players'],b['instant']):
    u,v=prev[pl];t=tot[pl];t[0]+=.05*(x+u);t[1]+=.05*(y+v);t[2]+=1
  dest=out/f'{mid}_{c}_{basis}.json.gz';dest.write_bytes(gzip.compress(json.dumps(rows,separators=(',',':'),allow_nan=False).encode(),mtime=0,compresslevel=4));result[c][basis]=dict(frames=len(rows),edges=edges,sha256=sha(dest.read_bytes()),totals=tot)
(out/f'{mid}.audit.json').write_text(json.dumps(result,indent=2));print([(c,result[c]['mechanical']['frames'],result[c]['danger']['frames']) for c in result])
assert sum(v['mechanical']['edges'] for v in result.values())==26312
assert sum(v['danger']['edges'] for v in result.values())==23577
