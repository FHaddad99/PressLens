import argparse
import ctypes as C
import io
import json
import os
import time
from pathlib import Path
from zipfile import ZipFile

from historical import MATCHES,SOURCE_HASH,MODEL_HASH,PHYSICS_HASH,Valuation,checked,doubles,file_hash,payload
import numpy as np
import pandas as pd

HERE=Path(__file__).resolve().parent
CHANNELS=("spatial","anticipatory","moving_ball")
COLS=("routes","supported_routes","positive_routes","positive_mass","restricted_mass","surviving_mass","retained_origin_prior","mechanical_origin_prior","candidate_origin_prior","mechanical_pp","equal_support_pp","weighted_pp","pooled_pp","mechanical_error_pp")
SOURCES=("af4a/grid.cpp","af4a/original_reach.cpp","af4a/kernel.cpp","af4a2_work/grid_fast.cpp","af4a2_work/kernel_cached.cpp")
ATOL=1e-10

def write(path, content):
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(content)
    tmp.replace(path)

def kernel(mode,directory):
    suffix=".dylib" if os.uname().sysname=="Darwin" else ".so"
    gp,mp=[directory/f"{kind}_{mode}{suffix}" for kind in ("grid","kernel")]
    grid=C.CDLL(str(gp)).grid
    calc=C.CDLL(str(mp)).calc
    ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
    grid.argtypes=[C.c_int]*2+[ptr]*8+[C.c_double]*2+[ptr]
    grid.restype=C.c_int
    calc.argtypes=[C.c_int]*2+[ptr]*8+[np.ctypeslib.ndpointer(dtype=np.int32,flags="C_CONTIGUOUS")]
    calc.restype=None
    def run(rec,dp,dv,o,bounds,q,pr,params,radius,prof):
        rows=np.empty((len(rec)*33,7))
        n=grid(len(rec),11,rec,dp,dv,o,bounds,q,pr,params,radius,.05,rows)
        masks=np.zeros((n,4),np.int32)
        if n:
            calc(n,11,o,dp,dv,doubles(rows[:n,[3,4,2]]),q,pr,params,prof,masks)
        return rows[:n],masks
    return run,{x.name:file_hash(x) for x in (gp,mp)}

class Replay:
    def __init__(self,a):
        self.a=a
        self.match=m=a.match
        assert m in MATCHES
        self.ws=a.repo/"results/af5a4_expansion_batch2_handoff/workspace"
        self.pins=json.loads((self.ws/"MANIFEST.json").read_text())
        self.hashes={"expanded.py":file_hash(Path(__file__)),"historical.py":file_hash(HERE/"historical.py"),"valuation":MODEL_HASH}
        for f in SOURCES:
            self.source(f)
        self.fast,h=kernel("fast",a.kernels)
        self.reference,r=kernel("reference",a.kernels)
        self.hashes.update(h)
        self.hashes.update(r)
        src=a.repo/"results/jf8dg109df3db12r2a_upload_packet.zip"
        assert file_hash(src)==SOURCE_HASH
        self.hashes["B12R2A"]=SOURCE_HASH
        with ZipFile(src) as z:
            man=json.loads(z.read(f"{m}/manifest.json"))
            get=lambda s:checked(z,f"{m}/{s}",man[s]["sha256"])
            self.ident=json.loads(get("identity.json"))
            meta=json.loads(get("metadata.json"))
            with np.load(io.BytesIO(get("tracking.npz")),allow_pickle=False) as f:
                self.n=dict(f)
        self.xy=self.n["xy"].astype(float)
        self.xy[~self.n["present"]]=np.nan
        self.ids=np.asarray(self.ident["player_ids"],int)
        self.team=np.asarray(self.ident["team_codes"])
        self.bounds=doubles([meta["pitch_length"],meta["pitch_width"]])/2
        self.keys=pd.MultiIndex.from_arrays([self.n["period"],self.n["frame"]])
        self.ctx=pd.read_csv(self.source(f"af4b3/{m}_frames.csv.gz"))
        assert self.keys.is_unique and self.keys.equals(pd.MultiIndex.from_frame(self.ctx[["period","frame"]]))
        self.ctx_team=self.ctx.phase_led_context.to_numpy()
        self.target={ch:{} for ch in CHANNELS}
        for path in sorted((self.ws/"af4b3/expanded").glob(f"{m}_*.npz")):
            self.source(str(path.relative_to(self.ws)))
            with np.load(path,allow_pickle=False) as archive:
                f=dict(archive)
            for i,k in enumerate(f["source_index"]):
                assert self.keys[k]==(f["period"][i],f["frame"][i])
                for j,ch in enumerate(("moving_ball","spatial")):
                    if f["routes"][i,j]:
                        assert k not in self.target[ch]
                        self.target[ch][int(k)]=(f["players"][i],f["credits"][i,j],f["routes"][i,j])
        t=pd.read_csv(self.source(f"af4a2_complete/{m}_predictions.csv.gz"),float_precision="round_trip")
        assert set(t.match)=={m}
        t=t[t.supported_mass.gt(0)].copy()
        t["source"]=self.keys.get_indexer(pd.MultiIndex.from_frame(t[["period","frame"]]))
        assert (t.source>=0).all() and not t.duplicated(["source","player"]).any()
        for k,group in t.groupby("source",sort=False):
            assert len(group)==11
            self.target["anticipatory"][k]=(group.player.to_numpy(int),group.conditional_pp.to_numpy(),group.routes.iloc[0])
        counts=pd.read_csv(self.source("af4b3/coverage.csv")).set_index("match").loc[m]
        assert [len(self.target[c]) for c in CHANNELS]==[counts.spatial,counts.anticipatory,counts.moving]
        self.roster=sorted((k,ch) for ch in CHANNELS for k in self.target[ch])
        self.d=self.npz(f"af3b2/{m}_distribution.npz")
        self.g=self.npz(f"af3b2/{m}_geometry.npz")
        assert np.array_equal(self.ids,self.d["ids"])
        self.dist=pd.MultiIndex.from_arrays([self.d["period"],self.d["frame"]])
        assert self.dist.is_unique
        p=self.source("af4a/deployment_physics.json")
        assert file_hash(p)==PHYSICS_HASH
        p=json.loads(p.read_text())
        self.q=doubles([p["ball"][k][0] for k in ("short","medium","long")])
        self.pr=doubles([p["ball"][k][1] for k in ("short","medium","long")])
        self.params=doubles([p["vmax"],*p["amax"]])
        self.radius=p["receiver_radius"]
        f=pd.read_csv(self.source("af4a/extended_movement_profiles.csv"),float_precision="round_trip").set_index(["speed_band","field"])
        self.prof=np.zeros((4,3,13))
        for i,b in enumerate(("under1","1to3","3to5","5plus")):
            for j,h in enumerate((2,5,10,15,20,25,30,35,40,45,50,60),1):
                self.prof[i,:,j]=f.loc[(b,f"cv_error_{h}"),["q10","q50","q90"]].to_numpy(float)
        b=(np.arange(2048)[:,None]&(1<<np.arange(11)))>0
        self.alloc=b/np.maximum(b.sum(1),1)[:,None]
        with ZipFile(a.calibration) as z:
            self.value=Valuation(json.loads(checked(z,"AR8G7ZC/deployment_value_models.json",MODEL_HASH))["V1quad"])

    def source(self,n):
        p=self.ws/n
        h=file_hash(p)
        assert h==self.pins[n],n
        self.hashes[n]=h
        return p

    def npz(self,n):
        with np.load(self.source(n),allow_pickle=False) as f:
            return dict(f)

    def frame(self,k,ch,audit):
        period,frame=self.keys[k]
        team=self.ctx_team[k]
        assert team in (0,1)
        sign=1 if self.ident["attacking_side_reference"][str((int(period),int(team)))][0]=="left_to_right" else -1
        h=self.xy[k-6:k+1]
        assert np.array_equal(self.n["frame"][k-6:k+1],np.arange(frame-6,frame+1)) and (self.n["period"][k-6:k+1]==period).all()
        pace=np.linalg.norm(np.diff(h[-4:],axis=0),axis=2).max(0)*10
        good=np.isfinite(h).all((0,2))&(pace<=12)
        gd=good if ch!="anticipatory" else np.isfinite(h[-4:]).all((0,2))&(pace<=12)
        ix=np.flatnonzero(gd&(self.team==1-team))
        assert len(ix)==11
        att=np.flatnonzero(good&(self.team==team))
        vel=(h[-1]-h[3])/.3
        acc=(vel-(h[3]-h[0])/.3)/.3
        receiver=np.column_stack((att,h[-1,att],vel[att],acc[att]))
        line2=np.sort(sign*h[-1,ix,0])[-2]
        dp,dv=doubles(h[-1,ix]),doubles(vel[ix])
        if ch=="spatial":
            origins=[(j,h[-1,j],1/len(att)) for j in att]
        elif ch=="moving_ball":
            origins=[(-1,self.n["ball"][k,:2],1.)]
        else:
            j=self.dist.get_loc((period,frame))
            origins=[(i,self.g["loc"][j,i],p) for i,p in enumerate(self.d["probability"][j]) if p>0 and self.team[i]==team]
        route_arrays=[]
        for i,o,p in origins:
            if not np.isfinite(o).all() or np.any(abs(o)>self.bounds):
                continue
            line=max(0,sign*o[0],line2)
            rec=doubles(receiver[(att!=i)&(sign*receiver[:,1]-line<-.5)])
            if not len(rec):
                continue
            args=(rec,dp,dv,doubles(o),self.bounds,self.q,self.pr,self.params,self.radius,self.prof)
            r,m=self.fast(*args)
            if audit:
                b,mm=self.reference(*args)
                assert np.array_equal(b[:,:5],r[:,:5]) and np.array_equal(mm,m) and np.array_equal(mm[:,0],b[:,5])
            if not len(r):
                continue
            robust=np.where((m>0).all(1),np.bitwise_or.reduce(m,axis=1),0)
            dst=r[:,3:5]
            d=dst-o
            length=np.linalg.norm(d,axis=1)
            b=(length>=15).astype(int)+(length>=30)
            features=np.column_stack((length,length*self.q[b,1],np.hypot(self.bounds[0]-sign*dst[:,0],dst[:,1]),sign*d[:,0]))
            route_arrays.append((int(i),float(p),r[:,:3].astype(np.int32),robust,features))
        players=self.ids[ix]
        refids,ref,route_count=self.target[ch][k]
        take=pd.Index(refids).get_indexer(players)
        assert (take>=0).all() and len(set(refids))==11 and sum(len(r[3]) for r in route_arrays)==route_count
        prior=sum(p for _,p,*_ in route_arrays)
        mechanical=100*sum(p*self.alloc[mask].mean(0) for _,p,_,mask,_ in route_arrays)/prior
        err=float(np.max(abs(ref[take]-mechanical)))
        assert err<ATOL,(self.match,ch,frame,err)
        return route_arrays,players,mechanical,err,int(1-team),sum(p for _,_,p in origins)

    def block(self,keys,audit,keep_routes):
        items=[self.frame(k,c,audit) for k,c in keys]
        x=np.concatenate([features for routes,*_ in items for _,_,_,_,features in routes])
        signed,gate=self.value.evaluate(x)
        cursor=0
        metrics=[]
        player_dw=[]
        route_dump=[]
        for row,(origins,players,mech,err,team,prior) in enumerate(items):
            positive_mass=restricted_mass=surviving_mass=retained=equal=collective=0.
            route_count=supported=positive=0
            pp=np.zeros(11)
            for org,p,k,m,_ in origins:
                n=len(m)
                t=slice(cursor,cursor+n)
                v=gate[t]
                w=np.maximum(0,signed[t])*v
                blocked=m>0
                mass=w.sum()
                mr=w[blocked].sum()
                ms=w[~blocked].sum()
                if mass>0:
                    d=self.alloc[m]
                    cp=(w@d)/mass
                    if audit:
                        assert np.max(abs(cp-(w*3.7)@d/(w*3.7).sum()))<ATOL
                    pp+=p*cp
                    collective+=p*mr/mass
                    equal+=p*blocked[v].mean()
                    retained+=p
                if keep_routes:
                    route_dump.append(np.column_stack((np.full(n,row),np.full(n,org),np.full(n,p),k,m,signed[t],v,w)))
                cursor+=n
                positive_mass+=mass
                restricted_mass+=mr
                surviving_mass+=ms
                route_count+=n
                supported+=int(v.sum())
                positive+=int((w>0).sum())
            mechanical_prior=sum(o[1] for o in origins)
            assert 0<=retained<=mechanical_prior+1e-12 and abs(positive_mass-restricted_mass-surviving_mass)<ATOL
            scale=100/retained if retained else np.nan
            pp*=scale
            dw=collective*scale
            if retained:
                assert 0<=dw<=100+ATOL and abs(pp.sum()-dw)<ATOL and (pp>=0).all()
            metrics.append([route_count,supported,positive,positive_mass,restricted_mass,surviving_mass,retained,mechanical_prior,prior,mech.sum(),equal*scale,dw,100*restricted_mass/positive_mass if positive_mass else np.nan,err])
            player_dw.append(pp)
        assert cursor==len(signed)
        arrays=dict(period=np.array([self.keys[k][0] for k,c in keys],np.int8),frame=np.array([self.keys[k][1] for k,c in keys],np.int32),channel=np.array([CHANNELS.index(c) for k,c in keys],np.int8),team=np.asarray([x[-2] for x in items],np.int8),player=np.stack([i[1] for i in items]),metrics=np.asarray(metrics),metric_columns=np.array(COLS),weighted=np.stack(player_dw))
        if keep_routes:
            arrays.update(mechanical=np.stack([i[2] for i in items]),route_data=np.concatenate(route_dump),roster_ids=self.ids,route_fields=np.asarray(["frame_row","origin_roster_index","origin_probability","receiver_roster_index","destination_template","speed_index","robust_mask","signed_value","supported","positive_weight"]))
        return arrays

def saved(replay,keys,path,start,stop,audit,sample):
    cp=path.with_suffix(".checkpoint.json")
    if cp.exists():
        old=json.loads(cp.read_text())
        assert old["sha256"]==file_hash(path) and old["input_sha256"]==replay.hashes and old["start"]==start and old["stop"]==stop
        return old
    a=replay.block(keys,audit,sample)
    with io.BytesIO() as b:
        np.savez_compressed(b,**a)
        write(path,b.getvalue())
    o={"status":"complete","match":replay.match,"start":start,"stop":stop,"sha256":file_hash(path),"bytes":path.stat().st_size,"input_sha256":replay.hashes,"route_parity_count":int(a["metrics"][:,0].sum()) if audit else 0,"mechanical_max_error_pp":float(a["metrics"][:,-1].max()),"channels":{c:int((a["channel"]==i).sum()) for i,c in enumerate(CHANNELS)}}
    write(cp,(json.dumps(o,indent=2)+"\n").encode())
    return o

def main(a):
    r=Replay(a)
    if a.sample:
        q=payload(a.repo/"notebooks/PressLens_CMOD7B_ContinuousSuppression.html","Q")
        assert q["match"]==a.match
        keys=[]
        for c in CHANNELS:
            for key,row in q["channels"][c].items():
                t=r.keys.get_loc(tuple(map(int,key.split("|"))))
                p,pp,_=r.target[c][t]
                i=pd.Index(p).get_indexer(row["players"])
                assert (i>=0).all() and np.max(abs(pp[i]-np.asarray(row["instant"])[:,0]))<ATOL
                keys.append((t,c))
        result=saved(r,sorted(keys),a.output/"Expanded_Viewer_Sample.npz",0,len(keys),True,True)
        print({k:v for k,v in result.items() if k!="input_sha256"},flush=True)
        return
    choices=r.roster
    if a.parity:
        keys=sorted((k,c) for c in CHANNELS for k in sorted(r.target[c])[::max(1,len(r.target[c])//12)][:12])
        p=saved(r,keys,a.output/f"native_parity_{a.match}.npz",0,len(keys),True,False)
        print("parity",a.match,p["route_parity_count"],flush=True)
        return
    parity=a.output/f"native_parity_{a.match}.checkpoint.json"
    p=json.loads(parity.read_text())
    assert p["input_sha256"]==r.hashes and p["route_parity_count"]>0 and p["sha256"]==file_hash(parity.with_name(f"native_parity_{a.match}.npz"))
    for i in range(0,len(choices),a.block_size):
        if a.max_blocks and i//a.block_size>=a.max_blocks:
            break
        j=min(len(choices),i+a.block_size)
        now=time.monotonic()
        p=saved(r,choices[i:j],a.output/f"expanded_{a.match}_{i:05d}_{j:05d}.npz",i,j,False,False)
        print(a.match,i,j,p["channels"],round(time.monotonic()-now,3),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--repo",type=Path,default=Path.cwd())
    p.add_argument("--calibration",type=Path,default=Path.home()/"Downloads/PressLens_AR8G7ZC_Deployment_Calibration_Delta.zip")
    p.add_argument("--kernels",type=Path,default=HERE)
    p.add_argument("--output",type=Path,default=HERE/"population")
    p.add_argument("--match",type=int,choices=MATCHES,default=MATCHES[0])
    p.add_argument("--sample",action="store_true")
    p.add_argument("--parity",action="store_true")
    p.add_argument("--block-size",type=int,default=512)
    p.add_argument("--max-blocks",type=int,default=0)
    main(p.parse_args())
