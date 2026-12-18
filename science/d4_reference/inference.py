"""Pure NumPy inference for frozen SAE model JSON. No fitting or network access.
All positions and route endpoints must already be in attack-aligned metres.
Caller must establish frozen mechanical eligibility and complete defensive roster.
"""
import numpy as np
from scipy.special import expit

def features(model, frame):
    x,z,L,W=(np.asarray(frame[k],dtype=float) for k in ('ball_x_fraction','ball_y_fraction','pitch_length','pitch_width'))
    if not (np.all(L>0) and np.all(W>0)): raise ValueError('invalid pitch dimensions')
    geo=np.column_stack([x,z,x*x,x*z,z*z])
    opp=np.column_stack([np.asarray(frame['opponent_x_mean'])*2/L,np.asarray(frame['opponent_y_mean'])*2/W,np.asarray(frame['opponent_x_span'])/L,np.asarray(frame['opponent_y_span'])/W,(np.asarray(frame['opponent_count'])-10)/2])
    phase=[]
    for field in ['attack_phase','defend_phase']:
        labels=[p[len(field)+1:] for p in model['phase_columns'] if p.startswith(field+'_')]
        if not labels: continue
        values=np.asarray(frame[field],dtype=object)
        values=np.array(['unavailable' if v is None or (isinstance(v,float) and np.isnan(v)) else str(v) for v in values])
        if not np.isin(values,labels).all(): raise ValueError('unseen phase category')
        phase.extend([values==l for l in labels])
    ph=np.column_stack(phase).astype(float) if phase else np.empty((len(x),0))
    ref=np.column_stack([geo,opp,ph]);context=np.column_stack([geo,x**3,x*x*z,x*z*z,z**3,opp,x[:,None]*opp,z[:,None]*opp,opp**2,ph,x[:,None]*ph,z[:,None]*ph])
    if not (np.isfinite(ref).all() and np.isfinite(context).all()):raise ValueError('missing/nonfinite context')
    assert ref.shape[1]==len(model['reference_features']) and context.shape[1]==len(model['context_features'])
    return ref,context

def reference_positions(model, ref, roles, scale):
    # roles and scales are per defender, ref is repeated per defender by caller.
    roles=np.asarray(roles);out=np.empty((len(roles),2))
    for r in np.unique(roles):
        if r not in model['reference']:raise ValueError('unsupported role')
        b=roles==r; beta=np.asarray(model['reference'][r]['beta']);out[b]=np.clip(np.column_stack([np.ones(b.sum()),ref[b]])@beta,-1,1)*scale[b]
    return out

def raw_expectation(model, context, roles, e, x,z, spec='NF-5'):
    roles=np.asarray(roles);out=np.empty(len(roles));u=np.asarray(e)/10
    if spec=='NF-5' and (not np.isfinite(u).all() or (u<0).any() or (u>10+1e-9).any()):raise ValueError('invalid exposure')
    for r in np.unique(roles):
        if r not in model['models'][spec]:raise ValueError('unsupported role')
        b=roles==r; D=np.column_stack([np.ones(b.sum()),context[b]])
        if spec=='NF-5':D=np.column_stack([D,u[b],u[b]**2,u[b]*x[b],u[b]*z[b]])
        out[b]=100*expit(D@np.asarray(model['models'][spec][r]['beta']))
    return out

def guard(raw):
    raw=np.asarray(raw,dtype=float)
    if raw.ndim!=2 or raw.shape[1]!=11 or not np.isfinite(raw).all() or (raw<0).any() or (raw>100).any():raise ValueError('complete valid eleven-defender predictions required')
    total=raw.sum(1);factor=np.ones(len(raw));b=total>100;factor[b]=100/total[b];return raw*factor[:,None],factor

def exposure_frame(ref, ball, endpoints):
    ref=np.asarray(ref,dtype=float);ball=np.asarray(ball,dtype=float);endpoints=np.asarray(endpoints,dtype=float)
    if ref.shape!=(11,2) or ball.shape!=(2,) or endpoints.ndim!=2 or endpoints.shape[1]!=2 or len(endpoints)==0 or not all(np.isfinite(a).all() for a in [ref,ball,endpoints]):raise ValueError('invalid scenario geometry')
    v=endpoints-ball;norm=np.sum(v*v,axis=1)
    if (norm<=0).any():raise ValueError('zero-length scenario')
    delta=ref-ball;t=np.clip(v@delta.T/norm[:,None],0,1);dist=delta[None,:,:]-t[:,:,None]*v[:,None,:];q=-np.sum(dist*dist,axis=2)/200;q-=q.max(1,keepdims=True);w=np.exp(q);w/=w.sum(1,keepdims=True);return 100*w.mean(0)

def predict_frame(model, frame, player_ids, roles, ball, endpoints, actual=None, eligible=False, spec='NF-5'):
    """Returns explicit abstention, not zero, for invalid/missing inputs.
    `eligible` is a caller assertion from the frozen mechanical adapter; this API does not infer eligibility.
    frame is a dict of scalar normalized context. Caller supplies one scenario endpoint per compatible scenario (including repetitions).
    """
    try:
        if not eligible or len(player_ids)!=11 or len(set(player_ids))!=11 or len(roles)!=11 or any(i is None or (isinstance(i,float) and np.isnan(i)) for i in player_ids):raise ValueError('incomplete or ineligible defensive team')
        ref,ctx=features(model,{k:[v] for k,v in frame.items()});L=float(frame['pitch_length']);W=float(frame['pitch_width']);x=float(frame['ball_x_fraction']);z=float(frame['ball_y_fraction']);ball=np.asarray(ball,dtype=float)
        if ball.shape!=(2,) or not np.allclose(ball,[x*L/2,z*W/2],atol=1e-7,rtol=1e-7):raise ValueError('inconsistent ball coordinate context')
        refpos=reference_positions(model,np.repeat(ref,11,axis=0),roles,np.tile([L/2,W/2],(11,1)));e=exposure_frame(refpos,ball,endpoints);raw=raw_expectation(model,np.repeat(ctx,11,axis=0),roles,e,np.repeat(x,11),np.repeat(z,11),spec);guarded,factor=guard(raw[None,:]);result=dict(status='supported',player_ids=list(player_ids),reference_positions=refpos.tolist(),exposure_pp=e.tolist(),raw_expected_pp=raw.tolist(),expected_pp=guarded[0].tolist(),guard_factor=float(factor[0]),guard_active=bool(factor[0]<1))
        if actual is not None:
            actual=np.asarray(actual,dtype=float)
            if actual.shape!=(11,) or not np.isfinite(actual).all() or (actual<0).any() or actual.sum()>100+1e-9:raise ValueError('invalid actual suppression')
            result['sae_pp']=(actual-guarded[0]).tolist()
        return result
    except (ValueError,KeyError,TypeError,IndexError) as exc:return dict(status='unavailable',reason=str(exc))
