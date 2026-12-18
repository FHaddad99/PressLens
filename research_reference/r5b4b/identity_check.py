import json,hashlib,zipfile,io,collections
from pathlib import Path
import pandas as pd
root=Path('/mnt/data'); out=Path(__file__).parent
import sys
mid=int(sys.argv[1]); pre=f'matches/{mid}/{mid}_'; pins={r['member']:r['original']['sha256'] for r in json.loads((root/'PressLens_R5B_Local_Provenance.json').read_text())['members']};sha=lambda b:hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(root/'PressLens_R19D_Evaluation_Sources.zip') as z:
 def get(k):
  b=z.read(pre+k);assert sha(b)==pins[pre+k];return b
 meta=json.loads(get('match.json')); ev=pd.read_csv(io.BytesIO(get('dynamic_events.csv')),low_memory=False); teamids=[meta['home_team']['id'],meta['away_team']['id']]; m={int(x['id']):int(x['team_id']) for x in meta['players']}; observed=collections.Counter()
 h=hashlib.sha256()
 for line in z.open(pre+'tracking_extrapolated.jsonl'):
  h.update(line);q=json.loads(line)
  if q['period'] is None:continue
  for p in q['player_data']:
   if p['x'] is not None and p['y'] is not None:observed[int(p['player_id'])]+=1
 assert h.hexdigest()==pins[pre+'tracking_extrapolated.jsonl']
 teams={int(p):set(map(int,g.team_id.dropna().unique())) for p,g in ev.dropna(subset=['player_id']).groupby('player_id')}; result={'match':mid,'observed_finite_players':len(observed),'metadata_missing':sorted(set(observed)-set(m)),'event_missing':sorted(p for p in observed if not teams.get(p)), 'event_ambiguous':sorted(p for p in observed if len(teams.get(p,set()))>1),'event_metadata_conflicts':sorted(p for p in observed if p in m and teams.get(p) and teams[p]!={m[p]}),'jointly_known_agree':sum(p in m and teams.get(p)=={m[p]} for p in observed),'scope':'approved evaluation candidate; source metadata vs dynamic-event player_id/team_id, finite tracked players'}
(out/f'{mid}_identity.json').write_text(json.dumps(result,indent=2));print(result)
