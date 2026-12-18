"""Private subprocess bridge to unchanged historical implementation."""
import json, sys, hashlib
from pathlib import Path

def main():
    w=Path(sys.argv[1]); q=json.load(sys.stdin)
    # Authenticate the restored engine and scoring inputs against release manifest.
    manifest=json.loads(Path(__file__).with_name('native_inputs.json').read_text())
    for name,expected in manifest.items():
        with (w/name).open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected: raise ValueError('Dependency mismatch: '+name)
    sys.path.insert(0,str(w/'r14d_next'))
    from population import Population
    import numpy as np
    r=Population(q['match']); keys=q['indices']; c=q['channel']
    if max(keys)>=len(r.xy): raise ValueError('Tracking row index out of range')
    rows=r.batch(c,keys,q['audit']); found={int(x['index']):x for x in rows}
    if len(found)!=len(rows) or not set(found)<=set(keys): raise ValueError('Invalid native row identity')
    generation=q.get("model","r17e")
    if generation=="r18g-candidate" and c!="historical":
        from final_danger import load,predict
        model,infer=load(w)
        supported=[x for x in rows if np.isfinite(x["danger"]).all()]
        if supported:
            pred,total,fb,zero=predict(r,[x["index"] for x in supported],[x["player"] for x in supported],c,model,infer)
            if not np.isfinite(pred).all() or np.max(abs(pred.sum(1)-total))>1e-10: raise ValueError("Invalid candidate inference")
            for x,ep in zip(supported,pred):
                x["danger_expected"]=ep; x["danger_sae"]=x["danger"]-ep
    def clean(x):
        if isinstance(x,np.ndarray): return clean(x.tolist())
        if isinstance(x,np.generic): return clean(x.item())
        if isinstance(x,float) and not np.isfinite(x): return None
        if isinstance(x,dict): return {k:clean(v) for k,v in x.items()}
        if isinstance(x,list): return [clean(v) for v in x]
        return x
    print(json.dumps(clean(dict(match=q['match'],channel=c,scope='R17E archived standardized inputs; channel-specific, not primary arbitration',model_generation=generation, native_audit=q['audit'],requested=keys,unsupported=[k for k in keys if k not in found],rows=[found[k] for k in keys if k in found])),allow_nan=False))
if __name__=='__main__':main()
