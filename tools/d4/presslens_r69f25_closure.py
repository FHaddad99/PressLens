#!/usr/bin/env python3
"""Receipt-level closure and optional read-only local dependency inventory. Not a raw replay."""
import argparse,json,hashlib,zipfile,math
from pathlib import Path

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(2**20),b''):h.update(b)
 return h.hexdigest()
def main():
 p=argparse.ArgumentParser();p.add_argument('--evidence',type=Path,default=Path(__file__).parent);p.add_argument('--repo',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
 names={20:'Target_Parity.json',21:'Private_Context_Review.zip',22:'Deployment_Parity.json',23:'Refit_Diagnostic.json',24:'Optimizer_Attribution.json'}
 paths={k:a.evidence/f'PressLens_R69F{k}_{v}' for k,v in names.items()};r={}
 for k,f in paths.items():
  if k==21:
   with zipfile.ZipFile(f) as z:
    if z.testzip():raise ValueError('Corrupt context archive')
    r[k]=json.loads(z.read('receipt.json'))
    for n,h in r[k]['source_sha256'].items():
     if hashlib.sha256(z.read('private_d4/'+n)).hexdigest()!=h:raise ValueError(n)
  else:r[k]=json.loads(f.read_text())
 checks={}
 def check(n,v):checks[n]=bool(v)
 def bounded(d,t):return math.isfinite(d['max_error']) and 0<=d['max_error']<=t
 archive=r[22]['archive_sha256'];inputs=r[22]['input_sha256'];matches=set(r[22]['matches']);rows=894828
 check('archive_identity',r[20]['archive_sha']==archive and all(r[k]['archive_sha256']==archive for k in (21,23,24)))
 check('input_identity',r[20]['candidate_sha']==inputs['target'] and all(r[k]['input_sha256']==inputs for k in (21,23,24)))
 check('target',r[20]['rows']==rows and r[20]['frames']==81348 and r[20]['matches']==13 and r[20]['unique_keys'] and r[20]['complete_frames'] and all(x['key_order_equal'] and x['key_membership_equal'] and x['finite_equal'] and x['zero_mask_equal'] and x['max_target_error']<=1e-10 and x['outside_tolerance']==0 for b in r[20]['branches'].values() for x in b.values()))
 for k in (21,22):
  check(f'{k}_population',r[k]['rows']==rows and set(r[k]['matches'])==matches and len(matches)==13 and r[k]['frames']==81348 and set(r[k]['branches'])=={'aware','free'})
  for b,d in r[k]['branches'].items():
   check(f'{k}_{b}_exposure',bounded(d,1e-10) and d['outside_tolerance']==0 and set(map(int,d['matches']))==matches and sum(x['rows'] for x in d['matches'].values())==rows and all(bounded(x,1e-10) and x['outside_tolerance']==0 for x in d['matches'].values()))
   if k==22:
    check(f'{b}_deployment',d['guard_mask_equal'] and d['guarded_team_max']<=100+1e-10 and all(bounded(d[n],t) and d[n]['outside_tolerance']==0 for n,t in [('reference_positions',1e-8),('independent_ridge_positions',1e-8),('raw_expected',1e-10),('guarded_expected',1e-10),('guard_factor',1e-10),('sae',1e-10)]))
 exceptions={};count=0
 for b,d in r[23]['branches'].items():
  folds=d['folds'];check(b+'_folds',d['rows']==rows and len(folds)==13 and {x['target'] for x in folds}==matches and sum(x['rows'] for x in folds)==rows and all(set(x['training'])==matches-{x['target']} and len(x['training'])==12 and x['rows']==r[22]['branches'][b]['matches'][str(x['target'])]['rows'] for x in folds))
  c=d['coefficients'];n=sum(len(v) for v in c.values());count+=n
  check(b+'_refit',set(c)=={'NF-5','NF-5a'} and n==38 and len(d['fit_diagnostics'])==38 and bounded(d['exposure'],1e-10) and bounded(d['training_predictions'],1e-6) and d['training_predictions']['rmse']<=1e-8 and all(bounded(x,1e-8) for v in c.values() for x in v.values()))
  exceptions[b]=d['training_predictions']['outside_diagnostic_tolerance']
 check('fit_count',count==76)
 at=r[24]['branches']['aware'];check('attribution_repeat',at['training_predictions']==r[23]['branches']['aware']['training_predictions'] and at['coefficients']==r[23]['branches']['aware']['coefficients'])
 role_exceptions={};effects=[]
 for spec,roles in at['attribution'].items():
  for role,d in roles.items():
   x=d['refit_fresh_vs_reference'];effects.append(d['frozen_fresh_vs_frozen_archived']['max_error'])
   if x['outside_diagnostic_tolerance']:role_exceptions[spec+'/'+role]=x['outside_diagnostic_tolerance']
   check('attribution_'+spec+'_'+role,all(bounded(d[k],1e-10) for k in ('frozen_archived_vs_reference','frozen_fresh_vs_frozen_archived')) and all(bounded(d[k],1e-6) and d[k]['rmse']<=1e-8 for k in ('refit_archived_vs_reference','refit_fresh_vs_reference')) and all(bounded(d[k],1e-8) for k in ('archived_refit_coefficients','fresh_refit_coefficients')))
 check('strict_exception_reconciliation',sum(role_exceptions.values())==exceptions['aware'])
 out={'status':'PASS_SCOPED_D4_RECEIPT_CLOSURE' if all(checks.values()) else 'FAIL_RECEIPT_CLOSURE','approval_date':'2026-12-17','checks':checks,'receipt_sha256':{str(k):sha(f) for k,f in paths.items()},'strict_prediction_exceptions':exceptions,'role_exceptions':role_exceptions,'max_frozen_exposure_effect_pp':max(effects),'thresholds':{'frozen_pp':1e-10,'historical_prediction_pp':1e-6,'historical_prediction_rmse_pp':1e-8,'historical_coefficient':1e-8},'blockers':['Raw regeneration of all contextual fields and route/target dependencies not established by these receipts.','Connected raw-to-R66V6 public build and clean public checkout not executed.','Original target gzip byte identity not established.','All nested historical research folds outside this scope.'],'local_inventory':None}
 if a.repo:
  base=a.repo/'results/oas_sae_a23';files={'archive':(a.repo/'notebooks/PressLens_D4_Frozen_SAE_Development_Models.zip',archive),'target':(base/'player_frame_target.csv.gz',inputs['target']),'routes':(base/'input_links/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip',inputs['routes']),'identity':(base/'input_links/jf8dg109df3db12r2a_upload_packet.zip',inputs['identity'])};out['local_inventory']={}
  for k,(f,h) in files.items():
   actual=sha(f) if f.is_file() else None;out['local_inventory'][k]={'path':str(f),'sha256':actual,'expected':h,'match':actual==h}
  # Inventory candidate release roots and prior evidence without reading or exporting provider data.
  roots=[a.repo,Path.home()/'Downloads',Path.home()/'Documents']; candidates=[]; evidence=[]
  for root in roots:
   if not root.is_dir():continue
   for f in root.iterdir():
    name=f.name.lower()
    if 'presslens' not in name:continue
    if any(t in name for t in ('r69','r64','r6_1','r66v6','public','submission','reproduction')):
     evidence.append({'path':str(f),'kind':'directory' if f.is_dir() else 'file'})
    if f.is_dir() and any(t in name for t in ('public','submission','source_review','r66_dual_final')):
     candidates.append({'path':str(f),'readme':(f/'README.md').is_file(),'git':(f/'.git').exists(),'top_level_names':sorted(x.name for x in f.iterdir())[:100]})
  out['candidate_inventory']=candidates;out['prior_evidence_inventory']=evidence
 with a.output.open('x') as f:json.dump(out,f,indent=2,allow_nan=False)
 print(out['status'],sum(checks.values()),len(checks),a.output)
 if not all(checks.values()):raise SystemExit(1)
if __name__=='__main__':main()
