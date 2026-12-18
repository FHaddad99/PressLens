import hashlib,json,zipfile,numpy as np
from pathlib import Path
R=Path('/mnt/data');O=Path(__file__).parent
pins={x['member']:x['original']['sha256'] for x in json.loads((R/'PressLens_R5B_Local_Provenance.json').read_text())['members'] if x['original']['matches_upload']};out=[]
with zipfile.ZipFile(R/'PressLens_R19D_Evaluation_Sources.zip') as z:
 for mid in (1874553,1886347,2007721,2010085):
  n=f'matches/{mid}/{mid}_tracking_extrapolated.jsonl';h=hashlib.sha256();p=[];f=[];t=[]
  for l in z.open(n):
   h.update(l);r=json.loads(l)
   if r['period'] is None:continue
   p.append(r['period']);f.append(r['frame']);a,b,c=map(float,r['timestamp'].split(':'));t.append(a*3600+b*60+c)
  assert h.hexdigest()==pins[n];p=np.array(p);f=np.array(f);t=np.array(t);ctx=np.load(O/str(mid)/'context.npz');assert np.array_equal(p,ctx['period']) and np.array_equal(f,ctx['frame']);seg=(np.diff(p)!=0)|(np.diff(f)!=1);err=float(np.max(abs(np.diff(t)[~seg]-.1)));assert err<1e-8;out.append(dict(match=mid,checks=int((~seg).sum()),segments=int(seg.sum()+1),max_error_s=err));print(out[-1],flush=True)
(O/'timestamps.json').write_text(json.dumps(out,indent=2))
