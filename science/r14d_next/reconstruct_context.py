"""Reimplementation of archived R14S2 context rules, not recovered original code.
Context only. No physical eligibility, APP, EPP or SAE is generated.
"""
import numpy as np
import pandas as pd

FIELDS=('period','frame','phase','event_team_bits','event_veto','regenerated','inside_chain','window','interruption_gap','pass_gap','source_actor','event_actor','actor','cohort')

def reconstruct(period,frame,source_actor,teams,events,phases):
    period=np.asarray(period);frame=np.asarray(frame);source_actor=np.asarray(source_actor,dtype=float)
    n=len(frame)
    if not (len(period)==len(source_actor)==n) or len(set(zip(period,frame)))!=n: raise ValueError('invalid source keys')
    if len(teams)!=2 or set(teams.values())!={0,1}: raise ValueError('invalid team map')
    def interval(p,a,b,inclusive):
        return (period==p)&(frame>=a)&(frame<b+int(inclusive))
    def bits(df,teamcol,inclusive):
        out=np.zeros(n,np.uint8)
        for r in df.itertuples(index=False):
            if getattr(r,teamcol) not in teams:raise ValueError('unmapped event or phase team')
            out[interval(r.period,r.frame_start,r.frame_end,inclusive)]|=1<<teams[getattr(r,teamcol)]
        return out
    def decode(b):return np.where(b==1,0,np.where(b==2,1,-1))
    pp=events[events.event_type=='player_possession'].sort_values(['period','frame_start','frame_end'])
    phase=decode(bits(phases,'team_in_possession_id',False));event_team_bits=bits(pp,'team_id',True)
    event_veto=(phase>=0)&((event_team_bits==3)|((event_team_bits!=0)&(decode(event_team_bits)!=phase)))
    regenerated=np.where(event_veto,-1,phase)
    inside_chain=np.zeros(n,bool);window=np.zeros(n,bool)
    chains=events[events.pressing_chain_index.notna()].groupby(['period','pressing_chain_index']).agg(start=('frame_start','min'),end=('frame_end','max')).reset_index()
    for r in chains.itertuples(index=False):
        inside_chain|=interval(r.period,r.start,r.end,True)
        window|=interval(r.period,r.start-50,r.end+50,True)
    interruption_gap=np.zeros(n,bool);pass_gap=np.zeros(n,bool)
    for p,g in pp.groupby('period'):
        rr=list(g.itertuples(index=False))
        for x,y in zip(rr,rr[1:]):
            m=interval(p,x.frame_end+1,y.frame_start,False)
            if pd.notna(x.game_interruption_after) or pd.notna(y.game_interruption_before):interruption_gap|=m
            elif x.end_type=='pass':pass_gap|=m
    event_actor=np.full(n,np.nan);conflict=np.zeros(n,bool)
    for r in pp.itertuples(index=False):
        if not np.isfinite(r.player_id):continue
        m=interval(r.period,r.frame_start,r.frame_end,False)
        conflict|=m&np.isfinite(event_actor)&(event_actor!=r.player_id)
        event_actor[m]=r.player_id
    event_actor[conflict]=np.nan
    actor=np.where(np.isfinite(source_actor),source_actor,event_actor)
    cohort=np.where(np.isfinite(source_actor),'explicit',np.where(np.isfinite(event_actor),'conditional_event_actor','unknown'))
    result=locals();return {k:result[k] for k in FIELDS}
