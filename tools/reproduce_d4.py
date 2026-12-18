#!/usr/bin/env python3
"""Explicit, private-input D4 replay orchestration. Not raw data generation."""
import argparse, hashlib, json, math, os, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PINS={'archive':'6efcefb005f10b3b73fb5d06939d6fd57285eb8e31f1e13f1ca784e785b2ec02','target':'a83f86300d5cf865cd130d1edac87a7fec3bdfd1d43f883df0cc1401a10125e1','routes':'ea60f465c9d336bedd1ded4fe5222ac9c0c37f826657f3aaee9c3d03dac0ae33','identity':'c6378aa7522b8d63c5bfbe220770a6576ad6d3559a48ba2f1acc83388bc93d66'}
MATCHES={1899585,1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461}
def sha(path):
    with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)
def bounded(d, key, tol):
    v=d[key]; return isinstance(v,(float,int)) and math.isfinite(v) and 0<=v<=tol
def validate_refit(r):
    require(r['status']=='REFIT_DIAGNOSTIC_COMPLETE' and set(r['branches'])=={'aware','free'},'Incomplete historical run')
    for name,b in r['branches'].items():
        f=b['folds']; require(b['rows']==894828 and len(f)==13 and {x['target'] for x in f}==MATCHES and sum(x['rows'] for x in f)==894828 and all(len(x['training'])==12 and set(x['training'])==MATCHES-{x['target']} for x in f),'Fold integrity: '+name)
        require(bounded(b['exposure'],'max_error',1e-10) and b['exposure']['outside_diagnostic_tolerance']==0,'Exposure parity: '+name)
        p=b['training_predictions'];require(bounded(p,'max_error',1e-6) and bounded(p,'rmse',1e-8),'Historical prediction equivalence: '+name)
        c=b['coefficients']; require(set(c)=={'NF-5','NF-5a'} and all(len(v)==19 for v in c.values()) and len(b['fit_diagnostics'])==38 and all(bounded(x,'max_error',1e-8) for v in c.values() for x in v.values()),'Coefficient equivalence: '+name)
    return {k:v['training_predictions']['outside_diagnostic_tolerance'] for k,v in r['branches'].items()}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in PINS: p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);p.add_argument('--historical',action='store_true');p.add_argument('--preflight',action='store_true');a=p.parse_args()
    require(not sys.flags.optimize,'Do not run optimized Python: diagnostic assertions must remain enabled')
    out=a.output.expanduser().resolve();require(not out.exists() and not out.is_relative_to(ROOT) and not any((q/'.git').exists() for q in (out,*out.parents)),'Output must be new and outside source/Git trees')
    args=[]
    for k,h in PINS.items():
        path=getattr(a,k).expanduser().resolve();require(path.is_file() and not path.is_relative_to(ROOT) and sha(path)==h,'Missing or mismatched private '+k);args+=['--'+k,str(path)]
    if a.preflight: print('PASS_AUTHENTICATED_D4_INPUTS_ONLY');return
    out.mkdir(parents=True);report={'status':'INCOMPLETE','input_sha256':PINS,'steps':{},'scope':'Authenticated intermediates, not raw regeneration; no production changes'}
    def run(script,name,expected):
        dest=out/name
        subprocess.run([sys.executable,str(ROOT/'tools/d4'/script),*args,'--output',str(dest)],check=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
        result=json.loads(dest.read_text());require(result['status']==expected,'Unexpected result: '+str(result.get('status')))
        require(result['archive_sha256']==PINS['archive'] and result['input_sha256']=={k:v for k,v in PINS.items() if k!='archive'},'Receipt input identity')
        report['steps'][name]={'status':result['status'],'sha256':sha(dest)};return result
    try:
        run('presslens_r69f22_deployment.py','deployment.json','PASS_D4_FROZEN_DEPLOYMENT_NUMERICAL_PARITY')
        if a.historical:
            refit=run('presslens_r69f23_refit.py','refit.json','REFIT_DIAGNOSTIC_COMPLETE');report['strict_prediction_exceptions']=validate_refit(refit)
            at=run('presslens_r69f24_attribution.py','attribution.json','SINGLE_BRANCH_ATTRIBUTION_COMPLETE')['branches']['aware'];require(at['training_predictions']==refit['branches']['aware']['training_predictions'] and at['coefficients']==refit['branches']['aware']['coefficients'],'Attribution refit differs')
            require(set(at['attribution'])=={'NF-5','NF-5a'} and all(len(v)==19 for v in at['attribution'].values()),'Attribution role population')
            for roles in at['attribution'].values():
                for d in roles.values():
                    require(all(bounded(d[k],'max_error',1e-10) for k in ('frozen_archived_vs_reference','frozen_fresh_vs_frozen_archived')) and all(bounded(d[k],'max_error',1e-6) and bounded(d[k],'rmse',1e-8) for k in ('refit_archived_vs_reference','refit_fresh_vs_reference')) and all(bounded(d[k],'max_error',1e-8) for k in ('archived_refit_coefficients','fresh_refit_coefficients')),'Attribution exceeds scope')
            report['status']='PASS_SCOPED_D4_DEPLOYMENT_AND_HISTORICAL_RUN'
        else: report['status']='PASS_SCOPED_D4_DEPLOYMENT_RUN'
    except Exception as e:
        report['error']=str(e);raise
    finally: (out/'run_summary.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
if __name__=='__main__': main()
