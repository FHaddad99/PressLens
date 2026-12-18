"""Historical four-specification recovery and retrospective value replay."""
import argparse
import ctypes
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
from zipfile import ZipFile

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

MATCHES = (1899585,1953632,1959846,1986691,1996436,2006229,2006363,2007448,2011166,2013725,2015213,2016236,2017461)
KEY = ["period", "frame"]
SOURCE_HASH = "c6378aa7522b8d63c5bfbe220770a6576ad6d3559a48ba2f1acc83388bc93d66"
KERNEL_HASH = "6a922d3e9bbd52ad17f31ff5e53b42871a63787ea48716f224801efb2484390a"
MODEL_HASH = "7978e523af2875158eed13125d909004e6a2832ab267ba6aaafacb51def67005"
PHYSICS_HASH = "448be7f212b340d51200f7d45e83c918a8c79c1538c086dc2cd908e1dff98c48"

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def file_hash(path):
    checksum = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda:stream.read(1024*1024), b""):
            checksum.update(block)
    return checksum.hexdigest()

def checked(archive, member, expected):
    raw = archive.read(member)
    if digest(raw) != expected:
        raise ValueError(f"Hash mismatch for {member}")
    return raw

def csv(raw):
    return pd.read_csv(io.BytesIO(raw), compression="gzip", float_precision="round_trip")

def doubles(a):
    return np.ascontiguousarray(a, dtype=np.float64)

def payload(path, key):
    return json.JSONDecoder().raw_decode(path.read_text().split(f"const {key}=", 1)[1])[0]

class Valuation:
    def __init__(self, model):
        self.model = model
        self.tree = cKDTree(model["reference_standardized"])
        self.powers = np.asarray(model["powers"])

    def evaluate(self, features):
        d = self.model
        x = (features-d["mean"])/d["scale"]
        poly = np.column_stack([np.prod(x**power,axis=1) for power in self.powers])
        p = (poly@np.atleast_2d(d["coef"]).T+d["intercept"])
        if p.shape[1] == 2:
            p = np.clip(p,0,1)
            values = p[:,0]-p[:,1]
        else:
            values = p[:,0]
        supported = ((features >= d["range_min"]) & (features <= d["range_max"])).all(axis=1)
        supported[supported] = self.tree.query(x[supported])[0] <= d["support_nn_p95"]
        return values, supported

def aggregate(weight, restricted, allocation):
    w = np.maximum(weight, 0)
    mass = w.sum()
    if mass <= 0:
        return np.full(allocation.shape[1],np.nan), np.nan, float(mass)
    return 100*(w@allocation)/mass, 100*w[restricted].sum()/mass, float(mass)

def historical(repo, calibration, match, sample, output=None):
    assert match in MATCHES
    target_dir = repo/"results/oas_sae_a23"
    tracked_path = repo/"results/jf8dg109df3db12r2a_upload_packet.zip"
    route_path = repo/"notebooks/PressLens_AR8G7E_Continuous_Mechanical_Expansion_Delta.zip"
    assert file_hash(tracked_path) == SOURCE_HASH
    with ZipFile(calibration) as cal:
        manifest = json.loads(cal.read("AR8G7ZC/manifest.json"))
        models = {k:Valuation(d) for k,d in json.loads(checked(cal,"AR8G7ZC/deployment_value_models.json",MODEL_HASH)).items()}
        physics = json.loads(checked(cal,"AR8G7ZC/deployment_physics.json",PHYSICS_HASH))
        profiles_source = checked(cal,"AR8G7ZC/extended_movement_profiles.csv",manifest["extended_movement_profiles.csv"])
    assert tuple(map(int,physics["train_matches"])) == MATCHES
    profile = pd.read_csv(io.BytesIO(profiles_source))
    b10=repo/"results/jf8dg109df3db10b1/jf8dg109df3db10b1_upload_packet.zip"
    assert file_hash(b10)=="417c28650c6989fd22c08a029bc89f8fcbe0aeac2b8b1124fbcaae9f4eb6c441"
    with ZipFile(b10) as source:
        engine={"__name__":"audit"}
        exec(source.read("audit.py"),engine)
        profile=doubles(engine["engine"]()["profiles"](profile))
    assert file_hash(target_dir/"kernel.cpp") == KERNEL_HASH
    a23_manifest = json.loads((target_dir/"manifest.json").read_text())
    binary = target_dir/"kernel.so"
    binary_hash=file_hash(binary)
    native = ctypes.CDLL(str(binary))
    ptr=np.ctypeslib.ndpointer(dtype=np.float64,flags="C_CONTIGUOUS")
    native.calc.argtypes=[ctypes.c_int]*2+[ptr]*8+[np.ctypeslib.ndpointer(dtype=np.int32,flags="C_CONTIGUOUS")]
    native.calc.restype=None
    q = doubles([physics["ball"][k][0] for k in ("short","medium","long")])
    pr = doubles([physics["ball"][k][1] for k in ("short","medium","long")])
    params = doubles([physics["vmax"],*physics["amax"]])
    with ZipFile(tracked_path) as ar:
        m = json.loads(ar.read(f"{match}/manifest.json"))
        member = lambda n: checked(ar,f"{match}/{n}",m[n]["sha256"])
        identity = json.loads(member("identity.json"))
        metadata = json.loads(member("metadata.json"))
        with np.load(io.BytesIO(member("tracking.npz")),allow_pickle=False) as data:
            n = dict(data)
    with ZipFile(route_path) as ar:
        m=json.loads(ar.read("AR8G7E/manifest.json"))
        route_hash=m[f"{match}_routes.csv.gz"]
        frame_hash=m[f"{match}_frames.csv.gz"]
        read=lambda n:csv(checked(ar,"AR8G7E/"+n,m[n]))
        frames=read(f"{match}_frames.csv.gz")
        routes=read(f"{match}_routes.csv.gz")
    assert np.array_equal(frames.frame,n["frame"]) and np.array_equal(frames.period,n["period"])
    assert not frames.duplicated(KEY).any() and set(routes.match)=={match}
    targets_path=target_dir/"player_frame_target.csv.gz"
    assert file_hash(targets_path)==a23_manifest[targets_path.name]
    use=["match",*KEY,"player","suppression_pp","collective_pp","role","team","phase_join","defend_phase","routes"]
    target_parts=[]
    for part in pd.read_csv(targets_path,usecols=use,chunksize=100000,float_precision="round_trip"):
        target_parts.append(part.loc[part.match.eq(match)])
    targets=pd.concat(target_parts,ignore_index=True)
    assert not targets.duplicated([*KEY,"player"]).any()
    refs=targets.set_index([*KEY,"player"]).sort_index()
    ids=np.asarray(identity["player_ids"],dtype=int)
    index={i:k for k,i in enumerate(ids)}
    teams=np.asarray(identity["team_codes"])
    xy=n["xy"].astype(float)
    xy[~n["present"]]=np.nan
    ball=n["ball"][:,:2].astype(float)
    pitch=metadata["pitch_length"]/2
    folded=np.arange(2048)[:,None] & (1<<np.arange(11))
    allocated=(folded>0)/np.maximum((folded>0).sum(axis=1),1)[:,None]
    house=payload(repo/"notebooks/PressLens_IntegratedSuppression.html","D")
    h={(r["period"],r["frame"]):r for r in house["rows"]} if match==house["match"] else {}
    if sample:
        assert h
    elig=(frames.compatible>0)&frames.n_def.eq(11)
    rows=frames.loc[elig,[*KEY,"actor","cohort","attacking_team","compatible","ball_detected","primary","pass_gap","interruption_gap"]].copy()
    rows["source"]=rows.index
    assert len(targets)==11*len(rows)
    if sample:
        rows=rows.loc[[tuple(k) in h for k in rows[KEY].to_numpy()]]
    route_keys=[*KEY,"actor","receiver","destination","speed"]
    routes=routes.merge(rows[[*KEY,"source"]],on=KEY,validate="many_to_one",how="inner")
    assert not routes.duplicated(route_keys).any() and (routes.n_def==11).all()
    assert len(routes)==rows.compatible.sum()
    routes=routes.sort_values(["source","receiver","destination","speed"]).reset_index(drop=True)
    t=routes.source.to_numpy()
    assert (t>=3).all() and (n["frame"][t]-n["frame"][t-3]==3).all() and (n["period"][t]==n["period"][t-3]).all()
    actor_idx=np.asarray([index[i] for i in routes.actor])
    receiver_idx=np.asarray([index[i] for i in routes.receiver])
    attack=np.asarray([1 if identity["attacking_side_reference"][str((int(p),int(a)))][0]=="left_to_right" else -1 for p,a in zip(rows.period,rows.attacking_team)])
    sign=np.repeat(attack,rows.compatible.to_numpy().astype(int))
    destination=routes[["x","y"]].to_numpy()
    delta=destination-ball[t]
    length=np.linalg.norm(delta,axis=1)
    bins=(length>=15).astype(int)+(length>=30)
    geo=np.column_stack([length,length*q[bins,1],np.hypot(pitch-sign*destination[:,0],destination[:,1]),sign*delta[:,0]])
    context=np.column_stack([np.linalg.norm(ball[t]-xy[t,actor_idx],axis=1),np.linalg.norm((xy[t,receiver_idx]-xy[t-3,receiver_idx])/.3,axis=1)])
    assert np.isfinite(geo).all() and np.isfinite(context).all()
    predictions={}
    for name,model in models.items():
        features=np.column_stack([geo,context]) if name=="V1context" else geo
        predictions[name]=model.evaluate(features)
    value, support=predictions["V1context"]
    shared=np.logical_and.reduce([gate for _,gate in predictions.values()])
    shared_lin=predictions["U0"][1]&predictions["V1"][1]&support
    variants={"all":np.ones(len(routes),bool),"context_support":support,"all_models_common":shared,"linear_context_common":shared_lin}
    train_eligible=rows.primary.to_numpy(dtype=bool)
    reports={}
    frame_records=[]
    player_records=[]
    mechanical_error=0.
    scale_error=0.
    balance_error=0.
    legacy_collective_matches=0
    support_total=int(support.sum())
    prior_start=0
    for pos,f in enumerate(rows.itertuples(index=False)):
        end=prior_start+int(f.compatible)
        j=slice(prior_start,end)
        prior_start=end
        k=f.source
        team=int(f.attacking_team)
        assert np.all(teams[actor_idx[j]]==team)
        ix=np.flatnonzero(teams==1-team)
        hist=xy[k-3:k+1,ix]
        ix=ix[np.isfinite(hist).all(axis=(0,2))&(np.linalg.norm(np.diff(hist,axis=0),axis=2).max(0)*10<=12)]
        assert len(ix)==11
        masks=np.zeros((int(f.compatible),4),dtype=np.int32)
        native.calc(len(masks),11,doubles(ball[k]),doubles(xy[k,ix]),doubles((xy[k,ix]-xy[k-3,ix])/.3),doubles(routes.iloc[j][["x","y","speed"]].to_numpy()),q,pr,params,profile,masks)
        robust=np.where((masks>0).all(axis=1),np.bitwise_or.reduce(masks,axis=1),0)
        restricted=robust>0
        allocation=allocated[robust]
        pp=100*allocation.mean(axis=0)
        collective=100*restricted.mean()
        ref=refs.loc[(f.period,f.frame)].reindex(ids[ix])
        assert ref.role.notna().all() and ref.routes.eq(len(robust)).all()
        mechanical_error=max(mechanical_error,np.max(abs(pp-ref.suppression_pp)),np.max(abs(collective-ref.collective_pp)))
        legacy_collective_matches+=abs(collective-100*frames.loc[k,"restricted"]/len(robust))<=1e-10
        def report(variant, contribution, collective_dw, mass, gate):
            archived=h.get((f.period,f.frame))
            if archived is None:
                return
            for tag,mass_key,pp_key,count_key in [("shared","mass","value_pct","shared"),("specific","specific_mass","specific_pct","specific_count")]:
                if archived.get(mass_key) is None or not np.isfinite(collective_dw):
                    continue
                old=archived[pp_key]
                if not isinstance(old,dict):
                    continue
                identifier=f"{variant}_vs_{tag}{('_primary' if f.primary else '_nonprimary')}"
                r=reports.setdefault(identifier,{"frames":0,"max_mass_error":0.,"max_player_error_pp":0.,"mass_matches":0,"count_matches":0,"player_matches":0})
                dm=abs(mass-archived[mass_key])
                dp=max(abs(x-old.get(str(i),0.)) for i,x in zip(ids[ix],contribution))
                r["frames"]+=1
                r["max_mass_error"]=max(r["max_mass_error"],dm)
                r["max_player_error_pp"]=max(r["max_player_error_pp"],dp)
                r["mass_matches"]+=int(dm<1e-10)
                r["count_matches"]+=int(gate.sum()==archived[count_key])
                r["player_matches"]+=int(dp<1e-10)
                if variant=="context_support" and tag=="specific" and f.primary and dm>=1e-10:
                    print("PRIMARY_DIFF",f.period,f.frame,f.cohort,"actor",f.actor,archived.get("actor"),"mass",mass,archived[mass_key],"gate",int(gate.sum()),archived[count_key],flush=True)
        for variant,gates in variants.items():
            gate=gates[j]
            weighted, dw, mass=aggregate(value[j]*gate,restricted,allocation)
            report(variant,weighted,dw,mass,gate)
            if variant!="context_support":
                continue
            if not f.primary:
                frame_records.append([int(f.period),int(f.frame),int(f.actor),str(f.cohort),False,int(len(robust)),None,None,None,None,float(collective),None,None,"historical_context_not_qualified"])
                if output is not None:
                    for i,p in enumerate(ids[ix]):
                        player_records.append([int(f.period),int(f.frame),int(p),float(pp[i]),None,str(ref.role.iloc[i]),int(ref.team.iloc[i]),str(ref.phase_join.iloc[i]),None if pd.isna(ref.defend_phase.iloc[i]) else str(ref.defend_phase.iloc[i])])
                continue
            if mass>0:
                check=aggregate(7.5*value[j]*gate,restricted,allocation)
                scale_error=max(scale_error,float(np.max(abs(check[0]-weighted))),abs(check[1]-dw))
                balance_error=max(balance_error,abs(weighted.sum()-dw))
                assert 0<=dw<=100+1e-10 and (weighted>=0).all()
            supported_equal_pp=aggregate(gate,restricted,allocation)[1]
            if not np.isfinite(supported_equal_pp):
                supported_equal_pp=None
            frame_records.append([int(f.period),int(f.frame),int(f.actor),str(f.cohort),bool(train_eligible[pos]),int(len(robust)),int(gate.sum()),float(mass),float(np.maximum(value[j][gate&restricted],0).sum()),float(np.maximum(value[j][gate&~restricted],0).sum()),float(collective),supported_equal_pp,float(dw) if mass>0 else None,"qualified" if mass>0 else "no_supported_positive_mass"])
            if output is not None:
                for i,p in enumerate(ids[ix]):
                    player_records.append([int(f.period),int(f.frame),int(p),float(pp[i]),float(weighted[i]) if mass>0 else None,str(ref.role.iloc[i]),int(ref.team.iloc[i]),str(ref.phase_join.iloc[i]),None if pd.isna(ref.defend_phase.iloc[i]) else str(ref.defend_phase.iloc[i])])
    err=float(mechanical_error)
    assert err<1e-10 and scale_error<1e-10 and balance_error<1e-10
    summary=dict(native_binary_sha256=binary_hash,match=match,sample=sample,frames=len(rows),players=11*len(rows),routes=len(routes),primary_frames=int(train_eligible.sum()),support_routes_all_diagnostic=support_total,support_routes=sum(r[6] or 0 for r in frame_records),positive_frames=sum(r[-1]=="qualified" for r in frame_records),mechanical_error_pp=err,legacy_collective_matches=int(legacy_collective_matches),scale_error_pp=float(scale_error),balance_error_pp=float(balance_error),viewer=reports,cohorts=rows.cohort.value_counts().to_dict())
    if output is not None:
        attrs={"frame_columns":["period","frame","actor","cohort","prior_primary","routes","supported_routes","positive_mass","restricted_mass","surviving_mass","mechanical_pp","equal_support_pp","weighted_pp","status"],"player_columns":["period","frame","player","mechanical_pp","weighted_pp","role","team","phase_join","defend_phase"],"frames":frame_records,"players":player_records}
        source_hashes={"source_packet":SOURCE_HASH,"route_member":route_hash,"frame_member":frame_hash,"physics":PHYSICS_HASH,"valuation":MODEL_HASH,"kernel_source":KERNEL_HASH,"native_binary":binary_hash,"target":a23_manifest[targets_path.name],"implementation":file_hash(Path(__file__))}
        tmp=output.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(json.dumps({"summary":summary,"input_sha256":source_hashes,**attrs},allow_nan=False,separators=(",",":")).encode(),mtime=0))
        tmp.replace(output)
        checkpoint=output.with_suffix(".checkpoint.json")
        tmp=checkpoint.with_suffix(".tmp")
        tmp.write_text(json.dumps({"status":"complete","output_sha256":file_hash(output),"input_sha256":source_hashes,"bytes":output.stat().st_size,"summary":summary},allow_nan=False,indent=2))
        tmp.replace(checkpoint)
    return summary

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,default=Path.cwd())
    parser.add_argument("--calibration",type=Path,default=Path.home()/"Downloads/PressLens_AR8G7ZC_Deployment_Calibration_Delta.zip")
    parser.add_argument("--match",type=int,choices=MATCHES,default=MATCHES[0])
    parser.add_argument("--sample",action="store_true")
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    print(json.dumps(historical(args.repo,args.calibration,args.match,args.sample,args.output),allow_nan=False,indent=2))
