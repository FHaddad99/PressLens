"""R66V6 browser compatibility runner; does not edit restored source."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import datetime
PIN='0f20ed71ef7e83e153e055f34f20365e3d91d7bfe9f1785605b44ad268b04f8b'
HTML='37b3e51803abd294914288c501a9c2860ef7e97df83de3f4e4a11b1cd6d0a1b5'
OLD='    for control, value in (("basis", "mechanical"), ("phase", "Mid-block")):\n        page.locator("#" + control).select_option(value)'
NEW='''    assert not page.locator("#basis").is_visible(), "Legacy framework selector unexpectedly visible"
    assert page.locator("#defensive-profile").is_visible()
    assert page.locator("#defensive-profile-dw").is_visible()
    assert page.locator("#summary .dual-summary").count() == 2
    page.locator('th[data-framework="mechanical"][data-sort="avg_sae"]').click()
    assert page.locator("#basis").input_value() == "mechanical"
    page.locator("#phase").select_option("Mid-block")'''
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 p=argparse.ArgumentParser(description=__doc__); p.add_argument('--release',type=Path,required=True); p.add_argument('--output',type=Path,required=True); p.add_argument('--worker',choices=['ux','matches']); a=p.parse_args(); root=a.release.resolve(); out=a.output.resolve(); src=root/'unified_source/fpedq/experience/verify.py'
 if digest(src)!=PIN or digest(root/'site/analytics.html')!=HTML: raise SystemExit('Source pin mismatch; no tests executed')
 if a.worker:
  source=src.read_text(); assert source.count(OLD)==1; source=source.replace(OLD,NEW); old='    evidence = stage / "evidence/experience"'; assert source.count(old)==1; source=source.replace(old,'    evidence = Path('+repr(str(out/a.worker))+')'); sys.path.insert(0,str(src.parent)); sys.argv=[str(src),str(root),'--ux-only' if a.worker=='ux' else '--matches-only']; exec(compile(source,str(src),'exec'),{'__name__':'__main__','__file__':str(src)}); return
 out.mkdir(parents=True,exist_ok=False); r={'status':'INCOMPLETE','source_sha256':PIN,'analytics_sha256':HTML,'checks':{},'limitations':['UX suite adapted for visible dual-framework ranking header; remaining assertions unchanged.','Matches suite retains historical assertions and may require separate compatibility review.','Not full raw-source reproduction or exhaustive V6 goal verification.']}
 for mode in ('ux','matches'):
  log=out/(mode+'.log'); print('Running',mode,flush=True)
  with log.open('w') as f:
   proc=subprocess.Popen([sys.executable,str(Path(__file__).resolve()),'--release',str(root),'--output',str(out),'--worker',mode],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
   for line in proc.stdout: print(line,end='',flush=True); f.write(line)
   code=proc.wait()
  result=out/mode/('ux.json' if mode=='ux' else 'matches.json'); r['checks'][mode]={'returncode':code,'log_sha256':digest(log),'status':'PASS' if code==0 and result.is_file() else 'FAIL'}
  if result.is_file(): r['checks'][mode]['result']=json.loads(result.read_text())
  else:r['checks'][mode]['log_tail']=log.read_text()[-16000:]
  (out/'receipt.json').write_text(json.dumps(r,indent=2))
 r['status']='PASS_SCOPED_BROWSER' if all(x['status']=='PASS' for x in r['checks'].values()) else 'BROWSER_QUALIFICATION_INCOMPLETE'; r['source_unchanged']=digest(src)==PIN and digest(root/'site/analytics.html')==HTML; (out/'receipt.json').write_text(json.dumps(r,indent=2)); print('Receipt:',out/'receipt.json')
if __name__=='__main__':main()
