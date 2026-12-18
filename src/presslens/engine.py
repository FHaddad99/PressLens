"""Scoped native engine facade; archived standardized inputs, no model fitting."""
import json, os, subprocess, sys
from pathlib import Path

DEVELOPMENT = (1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461)
CHANNELS = ('historical','anticipatory','spatial','moving_ball')

def compute(workspace, match, channel, indices, audit=True, model="r17e"):
    """Return JSON-safe results, with unsupported indices explicit. Isolated process."""
    if type(match) is not int or match not in DEVELOPMENT: raise ValueError('Match not supported by this archived adapter')
    if channel not in CHANNELS: raise ValueError('Unknown channel')
    if model not in ("r17e", "r18g-candidate"): raise ValueError("Unknown model generation")
    keys = list(indices)
    if not keys or len(keys)>256 or any(type(k) is not int or k<0 for k in keys) or len(set(keys))!=len(keys):
        raise ValueError('Require 1–256 unique nonnegative tracking row indices')
    w=Path(workspace).resolve()
    if not (w/'r14d_next/population.py').is_file(): raise FileNotFoundError('Restore R17E workspace first')
    env=dict(os.environ, OPENBLAS_NUM_THREADS='1', OMP_NUM_THREADS='1', MKL_NUM_THREADS='1', PRESSLENS_ROOT=str(w/'r14c_work'))
    env.pop('PYTHONOPTIMIZE',None)
    p=subprocess.run([sys.executable,str(Path(__file__).with_name('_native_worker.py')),str(w)],input=json.dumps(dict(match=match,channel=channel,indices=keys,audit=bool(audit),model=model)),text=True,capture_output=True,env=env,check=True)
    return json.loads(p.stdout)
