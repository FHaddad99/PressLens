#!/usr/bin/env python3
"""Build isolated R6.6 candidate from authenticated RIR candidate."""
import argparse,hashlib,shutil,json,gzip,sys,re,subprocess,ctypes,os
from pathlib import Path
from team import build
from dual import player_html, dashboard_module
HERE=Path(__file__).resolve().parent
# Exact owner-uploaded RIR baseline UI files; reject drift before cloning.
UI_PINS={'defensive-profile.mjs': '772cf36e3ed1e0b5e4e6ec715d2cf8396ef78ed89443ea5ab3c8f64702b7fe26', 'viewer/match.html': '918bbed3d24dbfabc16b0bd6732f29c5e65346ff7864078d422c5ae325c3f842', 'analytics.html': '79ce7d0153b757dc043843418c6d9604d7f3589aea9daac3f79d3b17411ce073', 'dashboard.mjs': '5b42fa7648bb9aa6d7f5bb291685993ee25071d657f2afcfa47361f9757d1245', 'index.html': '7cc77267e00df2d026423b76f7e0dedf92fff2dffbecb1e77f2dd3755db70758'}

def sha(p):return hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
def once(s,a,b):
 if s.count(a)!=1:raise ValueError('Source anchor differs: '+a[:100])
 return s.replace(a,b,1)
def color(s):
 a="  row.append(measurement, ranking);"; b="""  measurement.firstElementChild.style.color = '#ffffff';
  ranking.firstElementChild.style.color = rank == null ? '#b6cdce' : ['#bf7670','#cca399','#c4b27b','#9fb6a2','#62a28d'][Math.min(4, Math.floor(rank / 20))];
  row.append(measurement, ranking);"""
 return once(s,a,b)
def viewer(s):
 a="function plPickMeasurementPlayer(row,event,select=true){"; b="""// R6.6: preserve the pointer-down player identity across live row replacement.
let plPress=null,plSkipClick=null;
document.addEventListener('pointerdown',e=>{
 plPress=null;plSkipClick=null;
 if(!e.isPrimary||e.button!==0)return;
 const row=e.target.closest('#live-three-body tr[data-player-id],#rank-rows .rank-row[data-player-id]');
 if(row)plPress={row,id:row.dataset.playerId,phase:row.dataset.measurementPhase,table:row.closest('#rank-rows,tbody'),pointer:e.pointerId,x:e.clientX,y:e.clientY};
},true);
document.addEventListener('pointercancel',()=>{plPress=null},true);
document.addEventListener('pointerup',e=>{
 const p=plPress;plPress=null;
 if(!p||p.pointer!==e.pointerId||Math.hypot(e.clientX-p.x,e.clientY-p.y)>8||!p.table.contains(e.target))return;
 const current=e.target.closest('[data-player-id]');
 if(p.row.isConnected&&current===p.row)return;
 const row={dataset:{playerId:p.id,measurementPhase:p.phase},closest:()=>p.table};
 plSkipClick={table:p.table,until:performance.now()+500};
 plPickMeasurementPlayer(row,e);
},true);
document.addEventListener('click',e=>{
 if(plSkipClick&&performance.now()<=plSkipClick.until&&plSkipClick.table.contains(e.target)){plSkipClick=null;e.preventDefault();e.stopImmediatePropagation();}
},true);
function plPickMeasurementPlayer(row,event,select=true){"""
 return once(s,a,b)
def add_navigation(s,rel,tag):
 """Insert into actual navigation or visible markup; HTML may omit body."""
 if 'id="pl-team-analytics"' in s: raise ValueError('Already integrated: '+rel)
 if rel=='index.html':
  # The polished home has a hero nav with the existing Player Analytics link.
  matches=[m for m in re.finditer(r'<nav\b[^>]*>.*?</nav\s*>',s,re.I|re.S) if re.search(r'href\s*=\s*["\']/?analytics\.html["\']',m[0],re.I)]
  if len(matches)==1:
   m=matches[0]; pos=m.start()+m[0].lower().rfind('</nav'); return s[:pos]+tag+s[pos:]
  if len(matches)>1: raise ValueError('Ambiguous home navigation')
 # Prefer explicit module navigation; fall back to visible structural anchors.
 for pattern in (r'<nav\b[^>]*aria-label=["\']PressLens modules["\'][^>]*>',r'<body\b[^>]*>',r'<main\b[^>]*>',r'</h1\s*>'):
  m=re.search(pattern,s,re.I)
  if m:return s[:m.end()]+tag+s[m.end():]
 raise ValueError('No safe visible navigation anchor: '+rel)
def clone_copy(src,dst):
 # macOS APFS copy-on-write; never silently fall back to a full physical copy.
 if sys.platform!='darwin':raise RuntimeError('This storage-saving installer requires macOS APFS')
 libc=ctypes.CDLL(None,use_errno=True)
 fn=libc.clonefile; fn.argtypes=[ctypes.c_char_p,ctypes.c_char_p,ctypes.c_int];fn.restype=ctypes.c_int
 if fn(os.fsencode(src),os.fsencode(dst),0)!=0:
  err=ctypes.get_errno();raise OSError(err,os.strerror(err),str(src))
 return dst

def main():
 h=Path.home();p=argparse.ArgumentParser();p.add_argument('--source',type=Path,default=h/'Documents/PressLens_RIR_Final_Release_Candidate');p.add_argument('--target',type=Path,default=h/'Documents/PressLens_R66_Dual_Final_Release_Candidate');a=p.parse_args();src=a.source.resolve();dst=a.target.resolve();assert src!=dst and not dst.exists(),'Target already exists; choose a new target'; assert not dst.is_relative_to(src),'Target inside source'; entries={}
 for line in (src/'MANIFEST.sha256').read_text().splitlines():
  digest,rel=line.split('  ',1);assert not Path(rel).is_absolute() and '..' not in Path(rel).parts and rel not in entries;assert sha(src/rel)==digest,rel;entries[rel]=digest
 print('Verified baseline:',len(entries),flush=True)
 # Validate the real source anchors before allocating another candidate.
 base=src/'site';profile_text=(base/'defensive-profile.mjs').read_text();assert 'standardizedRIR' in profile_text,'Install previous comparison correction first'
 for rel,digest in UI_PINS.items():
  if sha(base/rel)!=digest:raise ValueError('Exact reviewed UI source changed: '+rel)
 staged={'defensive-profile.mjs':color(profile_text),'viewer/match.html':viewer((base/'viewer/match.html').read_text()),'analytics.html':player_html((base/'analytics.html').read_text()),'dashboard.mjs':dashboard_module((base/'dashboard.mjs').read_text()),'index.html':(base/'index.html').read_text()}
 for rel in ('index.html','analytics.html','viewer/match.html'):
  tag='<a href="/team.html" id="pl-team-analytics" style="display:inline-block;margin:8px 12px;color:#a9dfbc;font-weight:600">Team Analytics</a>'
  if rel=='viewer/match.html':tag=tag.replace('href="/team.html"',"href=\"/team.html\" onclick=\"this.href='/team.html?match='+encodeURIComponent(new URLSearchParams(location.search).get('match')||'1899585')\"")
  staged[rel]=add_navigation(staged[rel],rel,tag)
 print('Exact UI source and all navigation transformations passed',flush=True)
 # Clone before computation to expose storage/filesystem errors early.
 try:
  shutil.copytree(src,dst,symlinks=False,copy_function=clone_copy)
  print('Independent copy-on-write candidate created',flush=True)
  result=build(src/'site/data'); print('Team reconciliation passed:',len(result['rows']),flush=True)
  site=dst/'site'
  for rel,text in staged.items():(site/rel).write_text(text)
  for name in ('team.html','team.mjs'):shutil.copy2(HERE/name,site/name)
  (site/'data/team_r66.json.gz').write_bytes(gzip.compress(json.dumps(result,separators=(',',':'),allow_nan=False).encode(),mtime=0))
  dest=dst/'r66_source';dest.mkdir();
  for name in ('install.py','team.py','team.html','team.mjs','dual.py','README.md'):shutil.copy2(HERE/name,dest/name)
  # Preserve original scientific data, including RIR. All new data additive.
  for rel,digest in entries.items():
   if rel.startswith('site/data/') or rel=='site/viewer/PressLens_R21B_Viewer.html':assert sha(dst/rel)==digest,rel
  assert all(sha(src/rel)==digest for rel,digest in entries.items()),'Baseline changed'
  updated={rel:sha(dst/rel) for rel in entries};new=['site/team.html','site/team.mjs','site/data/team_r66.json.gz']+[f'r66_source/{x}' for x in ('install.py','team.py','team.html','team.mjs','dual.py','README.md')];updated.update({r:sha(dst/r) for r in new});(dst/'MANIFEST.sha256').write_text(''.join(f'{v}  {k}\n' for k,v in sorted(updated.items())))
  print(json.dumps({'status':'PASS_LOCAL_TEAM_RECONCILIATION_SOURCE_PATCH_BROWSER_PENDING','candidate':str(dst),'manifest_sha256':sha(dst/'MANIFEST.sha256'),'team_rows':len(result['rows']),'matches':len(result['matches']),'original_data_preserved':sum(r.startswith('site/data/') for r in entries)},indent=2));print(f'Launch: PRESSLENS_PORT=8773 "{dst}/launch_presslens.sh"')
 except BaseException:
  print('Incomplete candidate; baseline unchanged. Review or remove:',dst,file=sys.stderr);raise
if __name__=='__main__':main()
