"""Recovered historical temporal continuity rules."""
import numpy as np
def segment(p,f):return np.r_[True,(np.diff(p)!=0)|(np.diff(f)!=1)]
def edges(idx,p,f,t,players,context,seg,finite):
 order=np.argsort(players,axis=1);roster=np.take_along_axis(players,order,axis=1); assert np.all(np.diff(roster,axis=1)>0)
 e=np.zeros(len(idx),bool);e[1:]=(np.diff(idx)==1)&(np.diff(f)==1)&(np.diff(p)==0)&(np.diff(t)==0)&np.all(roster[1:]==roster[:-1],axis=1)&~seg[idx[1:]]&(context[idx[1:]]==1-t[1:])&(context[idx[:-1]]==1-t[:-1])&finite[1:]&finite[:-1];return e,order
