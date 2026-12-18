"""Offline retrospective contextual PP inference. No actual PP input."""
import numpy as np

def design(ball_xy,opponent_mean,opponent_span,opponent_count,pitch_dimensions,attack_phase,defend_phase,labels):
 x=np.column_stack([ball_xy/pitch_dimensions,opponent_mean/pitch_dimensions,opponent_span/pitch_dimensions,(opponent_count-11)/11]); x=np.column_stack([np.ones(len(x)),x,x*x,x[:,0]*x[:,2],x[:,1]*x[:,3],x[:,4]*x[:,5]])
 d={}
 for prefix,v in [('attack_phase_',attack_phase),('defend_phase_',defend_phase)]:
  known=[k[len(prefix):] for k in labels if k.startswith(prefix) and not k.endswith('_other')];v=np.where(np.isin(v,known),v,'other');d.update({prefix+k:v==k for k in known+['other']})
 return np.column_stack([x,*[d[k] for k in labels]])

def predict(x,roles,model):
 if roles.ndim!=2 or roles.shape!=(len(x),11) or not np.isfinite(x).all():raise ValueError('Unsupported context or roster')
 n=model['n'];raw=np.zeros(roles.shape);fallback=np.zeros(roles.shape,dtype=bool)
 for k in np.unique(roles):
  i,j=np.where(roles==k);co=model['coefficients'].get(str(k));fallback[i,j]=co is None;raw[i,j]=x[i,:n]@np.asarray(model['fallback'] if co is None else co)
 raw=np.maximum(raw,0);total=np.clip(x@np.asarray(model['team_coef']),0,100);s=raw.sum(1);expected=np.divide(raw,s[:,None],out=np.full_like(raw,1/11),where=s[:,None]>0)*total[:,None]
 return expected,total,fallback,s==0
