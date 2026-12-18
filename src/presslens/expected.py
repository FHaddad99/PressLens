"""Scoped R21B expected suppression replay from authenticated context features."""
import base64, gzip, hashlib, json, re
from pathlib import Path
import numpy as np

REFERENCE_SHA='ca3be2169f3c06d3c26234890cc92bf90c3422d260d5b71111ffe17f60306201'
ATOL=1e-10

def predict(x, roles, model):
    x=np.asarray(x,dtype=np.float64); roles=np.asarray(roles)
    co=np.asarray(model['coef'],dtype=np.float64); team=np.asarray(model['team_coef'],dtype=np.float64)
    n=model['n']
    if x.ndim!=2 or x.shape[1]!=len(team) or roles.shape!=(len(x),11) or roles.dtype.kind not in 'iu' or np.any(roles<0) or np.any(roles>=len(co)) or not np.isfinite(x).all() or co.shape!=(len(model['roles']),n) or not np.isfinite(co).all() or not np.isfinite(team).all():
        raise ValueError('Unsupported features, roster or coefficient shape')
    raw=np.maximum(np.einsum('ij,ikj->ik',x[:,:n],co[roles]),0)
    total=np.clip(x@team,0,100); s=raw.sum(axis=1)
    share=np.divide(raw,s[:,None],out=np.full_like(raw,1/11),where=s[:,None]>0)
    return share*total[:,None],total

def replay(viewer):
    b=Path(viewer).read_bytes()
    if hashlib.sha256(b).hexdigest()!=REFERENCE_SHA: raise ValueError('Expected exact approved R21B viewer')
    d=json.loads(re.search(r'<script[^>]*id="pl-term-data"[^>]*>(.*?)</script>',b.decode('utf-8'),re.S)[1]); results=[]
    for channel,v in d['channels'].items():
        raw=gzip.decompress(base64.b64decode(v['blob'],validate=True))
        if hashlib.sha256(raw).hexdigest()!=v['sha256']: raise ValueError('Payload hash mismatch')
        a={k:np.frombuffer(raw,dtype=dt,count=int(np.prod(sh)),offset=off).reshape(sh) for k,(off,sh,dt) in v['des'].items()}
        if len(set(zip(a['period'].tolist(),a['frame'].tolist())))!=len(a['frame']) or np.any(np.diff(np.sort(a['player'],axis=1),axis=1)==0): raise ValueError('Duplicate identity')
        pred,total=predict(a['x'],a['role'],v)
        error=float(np.max(abs(pred-a['expected']))); conservation=float(np.max(abs(pred.sum(1)-total)))
        if not np.isfinite(error) or error>ATOL or conservation>ATOL: raise ValueError('Numerical mismatch')
        results.append(dict(channel=channel,frames=len(pred),player_predictions=pred.size,max_abs_error=error,max_conservation_error=conservation,zero_share_fallback='uniform',status='PASS'))
    return dict(status='PASS_SCOPED_MECHANICAL_EXPECTED_REPLAY',scope='L2 expected suppression only; saved context features, not raw-source features or APP',match='1899585',viewer_sha256=REFERENCE_SHA,tolerance=ATOL,channels=results)
