import csv,gzip,io,json,hashlib,zipfile,sys
from pathlib import Path
from collections import Counter
root=Path(__file__).parent/'site'/'data'; meta=json.loads((root/'matches.json').read_text()); audit=[]
with zipfile.ZipFile(sys.argv[1]) as z:
 for mid,m in meta.items():
  def read(name):return list(csv.DictReader(io.StringIO(gzip.decompress(z.read(f'{mid}/{name}_reference.csv.gz')).decode())))
  events=read('events'); phases=read('phases'); groups={}; orphans=[]
  fields='event_id event_type event_subtype player_name player_id team_shortname player_targeted_name start_type end_type pass_outcome one_touch time_start frame_start frame_end frame_physical_start period team_out_of_possession_phase_type associated_player_possession_event_id'.split()
  def compact(e):return {k:e[k] for k in fields if e[k]!=''}
  for e in events:
   if e['event_type']=='player_possession':
    k=(e['period'],e['event_id']); assert k not in groups;groups[k]={'event':compact(e),'children':[]}
  for e in events:
   if e['event_type']=='player_possession':continue
   k=(e['period'],e['associated_player_possession_event_id']);
   if k in groups:groups[k]['children'].append(compact(e))
   else:orphans.append({'event':compact(e),'children':[]})
  out=sorted(list(groups.values())+orphans,key=lambda g:(int(g['event']['period']),int(g['event']['frame_start'])))
  assert Counter((e['period'],e['event_id']) for e in events)==Counter((e['period'],e['event_id']) for g in out for e in [g['event'],*g['children']])
  ph=[{k:p[k] for k in ['period','frame_start','frame_end','team_in_possession_id','team_in_possession_shortname','team_out_of_possession_phase_type','index']} for p in phases]
  raw=json.dumps({'groups':out,'phases':ph},separators=(',',':'),ensure_ascii=False).encode(); name=mid+'_actions.json.gz'; b=gzip.compress(raw,mtime=0);(root/name).write_bytes(b);m['actions']={'file':name,'sha256':hashlib.sha256(b).hexdigest()};audit.append({'match':mid,'events':len(events),'possession_groups':len(groups),'linked':sum(len(g['children']) for g in groups.values()),'unlinked':len(orphans),'phases':len(phases)})
(root/'matches.json').write_text(json.dumps(meta,separators=(',',':')));(root.parent.parent/'event_audit.json').write_text(json.dumps(audit,indent=2));print(audit)
