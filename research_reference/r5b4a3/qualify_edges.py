"""R15B historical temporal rule replay; no model fitting or candidate-match access."""
import csv,gzip,hashlib,io,json,zipfile
from pathlib import Path
from collections import defaultdict
import numpy as np
R=Path('/mnt/data'); O=Path(__file__).parent; W=R/'r3foundation/restored_workspace'
H=lambda b:hashlib.sha256(b).hexdigest()
def manifest(z): return dict((n,h) for h,n in (l.split('  ',1) for l in z.read('MANIFEST.sha256').decode().splitlines()))
def checked(z,n,m):
 b=z.read(n);assert H(b)==m[n],n;return b
def segment(p,f):return np.r_[True,(np.diff(p)!=0)|(np.diff(f)!=1)]
def edges(idx,p,f,t,players,context,seg,finite):
 order=np.argsort(players,axis=1);roster=np.take_along_axis(players,order,axis=1); assert np.all(np.diff(roster,axis=1)>0)
 e=np.zeros(len(idx),bool);e[1:]=(np.diff(idx)==1)&(np.diff(f)==1)&(np.diff(p)==0)&(np.diff(t)==0)&np.all(roster[1:]==roster[:-1],axis=1)&~seg[idx[1:]]&(context[idx[1:]]==1-t[1:])&(context[idx[:-1]]==1-t[:-1])&finite[1:]&finite[:-1];return e,order
report=[]
with zipfile.ZipFile(W/'r14c_work/jf8dg109df3db12r2a_upload_packet.zip') as s,zipfile.ZipFile(W/'PressLens_R14S2_Authenticated_Supplement.zip') as c,zipfile.ZipFile(R/'PressLens_R4_4C2_Computational_Explanations.zip') as a:
 man=manifest(a); index=json.loads(checked(a,'site/data/index.json',man))['matches']
 for mid in index:
  if mid=='1899585':continue
  sm=json.loads(s.read(mid+'/manifest.json'));raw=s.read(mid+'/tracking.npz');assert H(raw)==sm['tracking.npz']['sha256'];n=np.load(io.BytesIO(raw));ctx=np.load(io.BytesIO(c.read(mid+'_context.npz')));p=n['period'];f=n['frame'];seg=segment(p,f);assert np.array_equal(seg,n['segment_start']);assert np.array_equal(p,ctx['period']) and np.array_equal(f,ctx['frame']);lookup={(int(x),int(y)):i for i,(x,y) in enumerate(zip(p,f))}
  for b in ('mechanical','danger'):
   info=index[mid]['channels']['historical'][b];path='site/data/'+info['file'];data=checked(a,path,man);assert H(data)==info['sha256'];reg=json.loads(gzip.decompress(data)); rr=sorted(reg.items(),key=lambda x:lookup[tuple(map(int,x[0].split('|')))]);ii=np.array([lookup[tuple(map(int,k.split('|')))] for k,v in rr]);tt=np.array([v['team'] for k,v in rr]);ids=np.array([v['players'] for k,v in rr],int);finite=np.array([np.isfinite(v['instant']).all() for k,v in rr]); e,_=edges(ii,p[ii],f[ii],tt,ids,ctx['regenerated'],seg,finite);want=np.array([v['edge'] for k,v in rr]);diff=int(np.count_nonzero(e!=want));report.append(dict(match=mid,framework=b,frames=len(ii),reconstructed_edges=int(e.sum()),registry_edges=int(want.sum()),edge_disagreements=diff,segment_disagreements=0)); print(report[-1],flush=True)
(O/'development_edges.json').write_text(json.dumps(report,indent=2))
# Raw repeat holdout only. Authenticate source and prior prediction archive.
local=json.loads((R/'PressLens_R5B_Local_Provenance.json').read_text());pre='matches/1996435/1996435_';pin=next(x['uploaded_sha256'] for x in local['members'] if x['member']==pre+'tracking_extrapolated.jsonl')
with zipfile.ZipFile(R/'PressLens_R19D_Evaluation_Sources.zip') as z:
 raw=z.read(pre+'tracking_extrapolated.jsonl');assert H(raw)==pin;pp=[];ff=[];ts=[]
 for l in io.BytesIO(raw):
  r=json.loads(l)
  if r['period'] is None:continue
  pp.append(int(r['period']));ff.append(int(r['frame']));ts.append(r['timestamp'])
p=np.array(pp);f=np.array(ff);seg=segment(p,f)
def seconds(s):
 h,m,t=map(float,s.split(':'));return 3600*h+60*m+t
tm=np.array([seconds(s) for s in ts]);timing_error=float(np.max(np.abs(np.diff(tm)[~seg[1:]]-.1)));assert timing_error<1e-8
with zipfile.ZipFile(R/'PressLens_R5B4A2_Repeat_Holdout_Historical.zip') as z:
 m=manifest(z);assert len(m)==42
 for path in m:checked(z,path,m)
 ctx=np.load(io.BytesIO(checked(z,'1996435_context.npz',m)));assert np.array_equal(p,ctx['period']) and np.array_equal(f,ctx['frame']);rows=[]
 queue=np.flatnonzero(ctx['window']&np.isfinite(ctx['actor']))
 for start in range(0,len(queue),256):
  rr=json.loads(checked(z,f'batch_{start:05}.json',m));assert set(x['index'] for x in rr)<=set(queue[start:start+256]);rows+=rr
idx=np.array([x['index'] for x in rows]);assert np.all(np.diff(idx)>0);t=np.array([x['team'] for x in rows]);players=np.array([x['player'] for x in rows]);assert np.array_equal(p[idx],[x['period'] for x in rows]) and np.array_equal(f[idx],[x['frame'] for x in rows]); totals=[]; result={}; masks={}
for b,fields in [('mechanical',('mechanical','expected','sae')),('danger',('danger','danger_expected','danger_sae'))]:
 v=np.array([[x[k] for k in fields] for x in rows]);finite=np.isfinite(v).all((1,2));e,order=edges(idx,p[idx],f[idx],t,players,ctx['regenerated'],seg,finite);v=np.take_along_axis(v,order[:,None,:],axis=2);roster=np.take_along_axis(players,order,axis=1);ix=np.flatnonzero(e);areas=.05*(v[ix]+v[ix-1]);assert np.isfinite(areas).all();closure=float(np.max(np.abs(areas[:,0]-areas[:,1]-areas[:,2])));assert closure<1e-10; acc=defaultdict(lambda:np.zeros(4));
 for j,ar in zip(ix,areas):
  for k,pid in enumerate(roster[j]):acc[int(pid)]+=np.r_[ar[:,k],.1]
 for pid,vals in sorted(acc.items()):totals.append(dict(framework=b,player_id=pid,app_pp_s=vals[0],epp_pp_s=vals[1],sae_pp_s=vals[2],exposure_s=vals[3],average_sae_pp=vals[2]/vals[3]))
 check=np.sum(list(acc.values()),axis=0);expected=areas.sum((0,2));err=float(np.max(abs(check[:3]-expected)));assert err<1e-8
 w=np.zeros(len(e),bool);w[9:]=np.convolve(e.astype(int),np.ones(10,int),'valid')==10
 result[b]=dict(finite_frames=int(finite.sum()),candidate_edges=len(ix),one_second_windows=int(w.sum()),team_seconds=len(ix)/10,player_seconds=len(ix)*1.1,players=len(acc),app_pp_s=float(expected[0]),epp_pp_s=float(expected[1]),sae_pp_s=float(expected[2]),max_edge_closure=closure,aggregate_error=err);masks[b+'_edge']=e
assert np.all(~masks['danger_edge']|masks['mechanical_edge']);np.savez_compressed(O/'1996435_edge_masks.npz',index=idx,**masks)
with (O/'player_duration.csv').open('w') as fh:
 w=csv.DictWriter(fh,fieldnames=list(totals[0]));w.writeheader();w.writerows(totals)
summary=dict(scope='Historical R15B observational continuity replay, repeat holdout diagnostic; raw development geometry parity remains open; no candidate observations accessed',development_matches=len(report)//2,development_frames=sum(x['frames'] for x in report),development_edge_disagreements=sum(x['edge_disagreements'] for x in report),development_edges=sum(x['registry_edges'] for x in report),holdout_keyed=len(f),holdout_segments=int(seg.sum()),holdout_timestamp_checks=int((~seg[1:]).sum()),holdout_max_timing_error_s=timing_error,frameworks=result,raw_development_geometry_parity=False);(O/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
