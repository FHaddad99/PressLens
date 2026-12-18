MODEL_HASH='9a4b33de1ff684b5b4e09b2e9d6275c2eacd913de0dd779c8a9c7068cff97a4b'
INFER_HASH='4623260cf3cd0d4d227aaca1b6d38964f4913e799fc28bea7397878472288446'
import ast, hashlib, json
from pathlib import Path
import numpy as np

def load(workspace):
    p=Path(__file__).with_name('candidate_danger_models.json')
    f=Path(workspace)/'r14c_work/freeze/danger/fit.py'
    for a,h in [(p,MODEL_HASH),(f,INFER_HASH)]:
        if hashlib.sha256(a.read_bytes()).hexdigest()!=h: raise ValueError('Frozen dependency mismatch')
    t=ast.parse(f.read_text()); ns={'np':np}
    exec(compile(ast.Module(body=[x for x in t.body if isinstance(x,ast.FunctionDef) and x.name=='infer'],type_ignores=[]),'infer','exec'),ns)
    return json.loads(p.read_text()),ns['infer']

def predict(r, indices, players, channel, model, infer):
    from context import me
    balls=[];means=[];spans=[];counts=[];aps=[];dps=[];rr=[]
    for k, pp in zip(indices,players):
        team=r.ctx_team[k]; period,frame=r.keys[k]
        sign=1 if r.ident['attacking_side_reference'][str((int(period),int(team)))][0]=='left_to_right' else -1
        opp=r.xy[k,r.team==team];opp=opp[np.isfinite(opp).all(1)]
        ph=r.phase.get((frame,team),[]);ap,dp=ph[0] if len(ph)==1 else ('unavailable','unavailable')
        balls.append(r.n['ball'][k,:2]*sign);means.append(opp.mean(0)*sign);spans.append(np.ptp(opp,axis=0));counts.append(len(opp));aps.append(ap);dps.append(dp);rr.append([r.role.get(int(i),'SUB') for i in pp])
    x=me.design(np.array(balls),np.array(means),np.array(spans),np.array(counts),r.bounds*2,np.array(aps),np.array(dps),model['phase_columns'])
    if not np.isfinite(x).all(): raise ValueError('Nonfinite context')
    return infer(x,np.array(rr),model['channels'][channel])
