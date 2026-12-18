import argparse, hashlib, json, pathlib, subprocess, sys, tempfile, zipfile, shutil
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from functools import partial
P=pathlib.Path
HASHES={
 'viewer/PressLens_R20L22_Viewer.html':'afc5cb29b2f7645e6fbe2d7ca0eca195463854d377c421f07d14934245b34d65',
 'viewer/PressLens_R21B_Viewer.html':'ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201',
 'PressLens_R21B_Player_Analytics.html':'b9574dc972e078bd8f493549b740ac94380ee45ca4311ef01aae24af91560afd',
 'dashboard_template.html':'257d355822c55e48dcff8bb0c558935d7813e1e9c61b32b5df86ad86ea979e05',
 'data/positions.json':'588a12c4a21ff3697f6046516fa2267517d91d92a7da07e48c5069e1dccc23bd',
 'data/primary_player_phase.csv':'bc561dfebb761b059ec22e4bcb1a030fc4fae404c52ced2890b78ce8e06ca14a'}
def sha(b):return hashlib.sha256(b).hexdigest()
def build(archive,out):
 out=P(out).resolve()
 if out.exists(): raise ValueError('Output already exists; choose a new directory')
 out.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.TemporaryDirectory(dir=out.parent) as td:
  t=P(td); work=t/'work'; work.mkdir(); app=t/'app'; (app/'viewer').mkdir(parents=True)
  with zipfile.ZipFile(archive) as z:
   for n,h in HASHES.items():
    if z.namelist().count(n)!=1:raise ValueError('Missing or duplicate '+n)
    b=z.read(n)
    if sha(b)!=h:raise ValueError('Hash mismatch '+n)
    p=work/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
  for n in ['extract_primary.py','build_dashboard.py']:
   shutil.copyfile(P(__file__).with_name(n),work/n)
   subprocess.run([sys.executable,str(work/n)],check=True,capture_output=True,text=True)
  for n in ['data/primary_player_phase.csv','PressLens_R21B_Player_Analytics.html']:
   if sha((work/n).read_bytes())!=HASHES[n]:raise ValueError('Replay mismatch '+n)
  # Reconstruct viewer navigation from original R20L22 using exact historical source edits.
  s=(work/'viewer/PressLens_R20L22_Viewer.html').read_text(encoding='utf-8')
  from .viewer import adapt
  b=adapt(s).encode('utf-8')
  n='viewer/PressLens_R21B_Viewer.html'
  if sha(b)!=HASHES[n]:raise ValueError('Viewer replay mismatch')
  (app/n).write_bytes(b)
  shutil.copyfile(work/'PressLens_R21B_Player_Analytics.html',app/'PressLens_R21B_Player_Analytics.html')
  shutil.copytree(work/'data',app/'data')
  (app/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>PressLens</title><h1>PressLens reference replay</h1><p><a href="viewer/PressLens_R21B_Viewer.html">Match Viewer</a></p><p><a href="PressLens_R21B_Player_Analytics.html">Player Analytics</a></p>',encoding='utf-8')
  receipt={'status':'PASS_REFERENCE_PRODUCT_REPLAY','match':'1899585','scope':'L1 presentation and certified edge aggregation from saved measurements; not raw-source inference','viewer_sha256':sha(b),'dashboard_sha256':HASHES['PressLens_R21B_Player_Analytics.html'],'csv_sha256':HASHES['data/primary_player_phase.csv'],'source_to_product':False}
  (app/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');app.rename(out)
 return receipt
def main():
 p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest='cmd',required=True)
 b=sub.add_parser('replay');b.add_argument('--archive',required=True);b.add_argument('--output',required=True)
 e=sub.add_parser('replay-expected');e.add_argument('--viewer',required=True)
 s=sub.add_parser('serve');s.add_argument('--directory',required=True);s.add_argument('--port',type=int,default=8000)
 n=sub.add_parser('compute');n.add_argument('--workspace',required=True);n.add_argument('--match',type=int,required=True);n.add_argument('--channel',required=True);n.add_argument('--indices',type=int,nargs='+',required=True);n.add_argument('--output',required=True);n.add_argument('--model',choices=['r17e','r18g-candidate'],default='r17e')
 a=p.parse_args()
 if a.cmd=='replay':print(json.dumps(build(a.archive,a.output),indent=2))
 elif a.cmd=='compute':
  from .engine import compute
  result=compute(a.workspace,a.match,a.channel,a.indices,model=a.model)
  with P(a.output).open('x') as f:json.dump(result,f,indent=2,allow_nan=False)
  print(json.dumps({'supported':len(result['rows']),'unsupported':len(result['unsupported'])}))
 elif a.cmd=='replay-expected':
  from .expected import replay
  print(json.dumps(replay(a.viewer),indent=2))
 else:
  d=P(a.directory).resolve(); assert (d/'receipt.json').is_file(), 'Missing replay receipt'; print(f'http://127.0.0.1:{a.port}/',flush=True);ThreadingHTTPServer(('127.0.0.1',a.port),partial(SimpleHTTPRequestHandler,directory=str(d))).serve_forever()
if __name__=='__main__':main()
