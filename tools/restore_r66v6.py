#!/usr/bin/env python3
"""Private isolated application restoration and serving qualification (not scientific regeneration)."""
import argparse, hashlib, json, os, re, shutil, stat, subprocess, sys, tempfile, time, urllib.request, zipfile
from pathlib import Path, PurePosixPath
from datetime import datetime, timezone
import socket
PIN='88a09cb010ba1b73733ae75b9f306f23c320cbacbc092787cadd3f15c5322778'
MANIFEST='51927374e914c611d28aa59df00e6435cd77d15faea48121449b52a9f059f99b'
def require(ok,msg):
    if not ok: raise ValueError(msg)
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()
def restore(archive,receipt,output):
    r=json.loads(receipt.read_text()); pins=r['archive_payload_sha256']
    require(r['archive_sha256']==PIN and digest(archive)==PIN,'Frozen archive fingerprint mismatch')
    require(r['source_manifest_sha256']==MANIFEST and pins['MANIFEST.sha256']==MANIFEST and len(pins)==624,'Receipt differs from frozen release')
    require(not output.exists() and not any((p/'.git').exists() for p in (output,*output.parents)),'Use a new private output outside Git')
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        entries=z.infolist(); require(len(entries)==len(pins) and set(i.filename for i in entries)==set(pins),'Archive inventory differs')
        require(shutil.disk_usage(output.parent).free>sum(i.file_size for i in entries)+64*1024**2,'Insufficient disk space')
        with tempfile.TemporaryDirectory(prefix='.presslens-restore-',dir=output.parent) as tmp:
            root=Path(tmp)/'release';root.mkdir()
            for i in entries:
                n=i.filename;p=PurePosixPath(n);mode=i.external_attr>>16
                require(not p.is_absolute() and '..' not in p.parts and '\\' not in n and not i.is_dir() and not stat.S_ISLNK(mode),'Unsafe ZIP member: '+n)
                target=root.joinpath(*p.parts);target.parent.mkdir(parents=True,exist_ok=True)
                with z.open(i) as f,target.open('xb') as out:shutil.copyfileobj(f,out)
                require(digest(target)==pins[n],'Restored member differs: '+n)
                target.chmod(0o755 if mode&0o111 else 0o644)
            rows={}
            for line in (root/'MANIFEST.sha256').read_text().splitlines():
                h,n=line.split('  ',1);require(n not in rows and pins.get(n)==h,'Manifest differs: '+n);rows[n]=h
            require(len(rows)==623 and set(rows)==set(pins)-{'MANIFEST.sha256'},'Manifest inventory differs')
            matches=json.loads((root/'site/data/matches.json').read_text())
            require({k:{'population':v['population'],'measurements':v['measurements']} for k,v in matches.items()}==r['match_coverage'],'Coverage differs')
            root.rename(output)
    return r

def serve_test(root,matches):
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1')
    proc=subprocess.Popen([sys.executable,str(root/'serve_presslens.py'),'--port',str(port)],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    checks=[]
    try:
        for _ in range(100):
            require(proc.poll() is None,'Server exited')
            try:
                with urllib.request.urlopen(base+'/',timeout=2) as resp: resp.read()
                break
            except OSError:time.sleep(.1)
        else: raise RuntimeError('Server did not start')
        paths=['/','/guide.html','/guide.js','/experience.css','/player-popover.js','/navigation.js','/data/matches.json','/data/index.json','/team.html','/team.mjs','/data/team_r66.json.gz','/data/rir_index.json']
        paths += [f'/{page}?match={mid}' for mid in matches for page in ('viewer/match.html','analytics.html','team.html')]
        for path in paths:
            with urllib.request.urlopen(base+path,timeout=30) as resp:
                require(resp.status==200 and resp.read(1), 'Empty or failed route '+path)
                checks.append(path)
        print(f'HTTP route checks: {len(checks)}/{len(checks)}',flush=True)
        return checks
    finally:
        proc.terminate()
        try:proc.wait(timeout=5)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--archive',type=Path,default=Path.home()/'Downloads/PressLens_R66V6_Final_Private_Release.zip');p.add_argument('--receipt',type=Path,default=Path.home()/'Downloads/PressLens_R66V6_Final_Private_Release.receipt.json');p.add_argument('--output',type=Path,required=True);p.add_argument('--browser',action='store_true',help='Also run recovered browser suite on isolated copy; writes test evidence only');a=p.parse_args()
    root=a.output.expanduser().resolve(); reportpath=root.with_name(root.name+'.reproduction.json');require(not reportpath.exists(),'Report already exists')
    r=restore(a.archive.expanduser(),a.receipt.expanduser(),root)
    report=dict(status='RESTORE_VERIFIED_TESTS_PENDING',created_utc=datetime.now(timezone.utc).isoformat(),archive_sha256=PIN,restored_files=624,manifest_entries=623,match_coverage=r['match_coverage'],scientific_data_files=250,python=sys.version,limitations=['Private archive restoration, not raw-source scientific regeneration.','HTTP checks do not exercise JavaScript. Optional recovered browser suite is not a comprehensive V6 goal-marker test.','No dependency installation in a clean environment.'])
    try:
        subprocess.run(['bash',str(root/'install_presslens.sh')],cwd=root,check=True)
        report['install']='PASS';report['http_routes']=serve_test(root,r['match_coverage']);report['browser']='NOT_RUN'
        if a.browser:
            report['browser']='STARTED'
            run=subprocess.run([sys.executable,str(root/'unified_source/fpedq/experience/verify.py'),str(root)],cwd=root,env=dict(os.environ,PYTHONDONTWRITEBYTECODE='1'))
            report['browser']='PASS' if run.returncode==0 else 'FAIL';report['browser_returncode']=run.returncode
            require(run.returncode==0,'Browser suite failed; inspect terminal output')
        pins=r['archive_payload_sha256'];runtime=[n for n in pins if n.startswith(('site/','unified_source/'))]
        require(all(digest(root/n)==pins[n] for n in runtime),'Runtime changed during tests')
        report['runtime_files_reverified']=len(runtime);report['status']='PASS_PRIVATE_RESTORE_HTTP_AND_BROWSER' if a.browser else 'PASS_PRIVATE_RESTORE_HTTP_ONLY'
    except Exception as exc:
        report['status']='FAIL_LOCAL_QUALIFICATION';report['error']=str(exc);raise
    finally:
        reportpath.write_text(json.dumps(report,indent=2)+'\n');print('Receipt:',reportpath,flush=True)
if __name__=='__main__':main()
