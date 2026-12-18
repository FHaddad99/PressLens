from pathlib import Path
import json,gzip,hashlib,collections,math
import numpy as np
root=Path(__file__).parent;d=root/'site/data';a=json.loads((d/'analytics.json').read_text());idx=json.loads((d/'index.json').read_text())['matches'];groups=collections.defaultdict(list)
for r in a['sequences']:groups[r['match'],r['framework'],r['channel']].append(r)
err=0.;n=0
for (mid,b,c),seq in groups.items():
 info=idx[mid]['channels'][c][b];raw=(d/info['file']).read_bytes();assert hashlib.sha256(raw).hexdigest()==info['sha256'];reg=json.loads(gzip.decompress(raw))
 for r in seq:
  assert r['end']-r['start']==100 and mid!='2011166';frames=[reg[f"{r['period']}|{f}"] for f in range(r['start'],r['end']+1)];roster=frames[0]['players'];k=next(i for i,x in enumerate(roster) if str(x)==r['player_id']);assert all(v['players']==roster and v['team']==frames[0]['team'] for v in frames);assert all(v['edge'] for v in frames[1:]);x=np.array([v['instant'][k] for v in frames]);edge=.05*(x[:-1]+x[1:]);app,epp=edge.sum(axis=0);sae=app-epp;assert abs(np.mean((edge[:,0]-edge[:,1])*(1 if sae>0 else -1)>0)-r['consistency'])<1e-12;err=max(err,abs(app-r['app']),abs(epp-r['epp']),abs(sae-r['sae']));n+=1
assert err<1e-8
rows=collections.defaultdict(list)
for r in a['rows']:rows[r['match'],r['framework'],r['player_id']].append(r)
part=0
for rr in rows.values():
 total=next(r for r in rr if r['phase']=='All phases');sub=[r for r in rr if r['phase']!='All phases'];part=max(part,*[abs(total[k]-sum(r[k] for r in sub)) for k in ['app','epp','sae','exposure']]);assert abs(total['app']-total['epp']-total['sae'])<1e-8
assert part<1e-8
out={'sequence_records':n,'sequence_max_error':err,'player_framework_appearances':len(rows),'partition_max_error':part};(root/'independent_dashboard_audit.json').write_text(json.dumps(out,indent=2));print(out)
