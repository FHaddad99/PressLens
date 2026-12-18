import csv, hashlib, io, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
ROOT=Path('/mnt/data'); OUT=Path(__file__).parent
E=ROOT/'PressLens_R5B4B_Four_Match_Historical_Evaluation.zip'; S=ROOT/'PressLens_R19D_Evaluation_Sources.zip'; P=ROOT/'PressLens_R5B_Local_Provenance.json'
pins={r['member']:r['original']['sha256'] for r in json.loads(P.read_text())['members'] if r['original']['matches_upload']}; assert len(pins)==20
records=[]; audit=[]; cells=[]
def metrics(a,e):
 d=a-e; v=np.var(e); slope=np.mean((a-a.mean())*(e-e.mean()))/v if v>0 else np.nan
 return dict(n=a.size,mae=float(abs(d).mean()),rmse=float(np.sqrt(np.mean(d*d))),bias=float(d.mean()),slope=float(slope),intercept=float(a.mean()-slope*e.mean()))
with zipfile.ZipFile(E) as z, zipfile.ZipFile(S) as s:
 manifest=z.read('MANIFEST.sha256').decode().splitlines(); assert z.testzip() is None
 for line in manifest:
  h,p=line.split('  ',1); assert hashlib.sha256(z.read(p)).hexdigest()==h,p
 for mid in (1874553,1886347,2007721,2010085):
  pre=f'{mid}/'; raw=f'matches/{mid}/{mid}_'; get=lambda name:s.read(raw+name)
  def verified(name):
   data=get(name);assert hashlib.sha256(data).hexdigest()==pins[raw+name];return data
  meta=json.loads(verified('match.json')); ph=pd.read_csv(io.BytesIO(verified('phases_of_play.csv'))); roles={p['id']:(p.get('player_role') or {}).get('position_group','unclassified') for p in meta['players']}; teams=[meta['home_team']['id'],meta['away_team']['id']]
  rows=sum([json.loads(z.read(p)) for p in sorted(z.namelist()) if p.startswith(pre+'batch_') and p.endswith('.json')],[]); c=np.load(io.BytesIO(z.read(pre+'context.npz'))); idx=np.array([r['index'] for r in rows]); t=np.array([r['team'] for r in rows]); ids=np.array([r['player'] for r in rows]); ctx=c['regenerated'][idx]==1-t
  a,e,d,g=[np.array([r[k] for r in rows]) for k in ('mechanical','expected','danger','danger_expected')];common=ctx&np.isfinite(np.stack([a,e,d,g])).all((0,2)); n=int(common.sum()); assert n>0
  frames=np.array([r['frame'] for r in rows]); periods=np.array([r['period'] for r in rows]); phases=np.full(len(rows),'unresolved',object); hits=np.zeros(len(rows),int)
  for p in ph.itertuples():
   mask=(periods==p.period)&(frames>=p.frame_start)&(frames<p.frame_end)&(t==1-teams.index(p.team_in_possession_id)); phases[mask]=str(p.team_out_of_possession_phase_type);hits[mask]+=1
  phases[hits!=1]='unresolved'; role=np.array([[roles.get(p,'unclassified') for p in rr] for rr in ids]); thirds=np.full(len(rows),'unresolved',object); wanted={(int(periods[j]),int(frames[j])):j for j in np.flatnonzero(common)}
  # authenticate actual ball coordinates, orient toward attacking goal; descriptive thirds, not model features
  for line in io.BytesIO(verified('tracking_extrapolated.jsonl')):
   q=json.loads(line); j=wanted.get((q['period'],q['frame']));
   if j is None:continue
   b=q.get('ball_data') or {}; x=b.get('x');
   if x is None or not np.isfinite(x):continue
   side=meta['home_team_side'][int(periods[j])-1]; sign=(1 if side=='left_to_right' else -1)*(1 if t[j]==1 else -1); v=sign*x; L=meta['pitch_length']; thirds[j]='defensive_third' if v < -L/6 else 'attacking_third' if v>L/6 else 'middle_third'
  for dim,labels in [('position_group',role),('defensive_phase',np.broadcast_to(phases[:,None],ids.shape)),('ball_third',np.broadcast_to(thirds[:,None],ids.shape))]:
   for label in sorted(set(labels[common].ravel())):
    mask=common[:,None]&(labels==label)
    for fw,A,B in [('mechanical',a,e),('danger',d,g)]:
     records.append(dict(match=mid,dimension=dim,group=label,framework=fw,frames=int(mask.any(1).sum()),**metrics(A[mask],B[mask])))
   assert sum(r['n'] for r in records if r['match']==mid and r['dimension']==dim and r['framework']=='mechanical')==11*n
  audit.append(dict(match=mid,common_frames=n,unresolved_phase=int((common&(hits!=1)).sum()),unresolved_ball_third=int((common&(thirds=='unresolved')).sum()),unclassified_roles=int((common[:,None]&(role=='unclassified')).sum())))
  print(audit[-1],flush=True)
frame=pd.DataFrame(records); frame.to_csv(OUT/'contextual_match_metrics.csv',index=False)
# equal-match means; groups represented by <4 matches explicitly marked
summary=frame.groupby(['dimension','group','framework']).agg(matches=('match','nunique'),observations=('n','sum'),frame_count_sum=('frames','sum'),mae=('mae','mean'),rmse=('rmse','mean'),bias=('bias','mean'),slope=('slope','mean'),intercept=('intercept','mean')).reset_index();summary.to_csv(OUT/'contextual_summary.csv',index=False)
(OUT/'audit.json').write_text(json.dumps(dict(verified_evaluation_payloads=len(manifest),evaluation_archive_sha256=hashlib.sha256(E.read_bytes()).hexdigest(),source_files_authenticated=12,match_audit=audit,common_frames=sum(x['common_frames'] for x in audit),stratum_partition='all matched individual observations accounted for in each dimension',scope='descriptive, equal-match mean among represented matches; metadata position group, unique half-open provider defensive phase, ball x oriented to attacking team; no inference or fitting'),indent=2))
print(summary.to_string(index=False))
