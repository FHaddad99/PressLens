"""Archive-free synthetic demonstration of existing PressLens kernel components."""
import ctypes as C
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import numpy as np
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from presslens.expected import predict

def demo():
    # All inputs below are invented, not fitted calibration or match data.
    origin = np.array([0., 0.])
    defenders = np.array([[5.,0.],[12.,0.],[8.,-8.],[12.,-8.],[16.,-8.], [20.,-8.],[24.,-8.],[28.,-8.],[32.,-8.],[36.,-8.],[40.,-8.]])
    velocity = np.zeros((11,2))
    routes = np.array([[20.,0.,1.],[15.,18.,1.],[25.,-8.,1.],[30.,20.,1.]])
    q = np.tile([.06,.08,.10],(3,1)); pr = np.tile(np.linspace(0,1,5),(3,1))
    phys = np.array([7.,3.,3.,3.,3.])
    h = np.array([0,.2,.5,1,1.5,2,2.5,3,3.5,4,4.5,5,6])
    prof = np.tile(np.array([h*.8,h*1.3,h*2.]),(4,1,1))
    ptr = C.POINTER(C.c_double); iptr = C.POINTER(C.c_int); kptr = C.POINTER(C.c_int64)
    def p(a): return a.ctypes.data_as(ptr)
    with tempfile.TemporaryDirectory() as td:
        def compile_lib(source, name):
            out=Path(td)/name
            flags=['-dynamiclib'] if sys.platform=='darwin' else ['-shared','-fPIC']
            subprocess.run([os.environ.get('CXX','c++'),'-std=c++17','-O2',*flags,str(source),'-o',str(out)],check=True)
            return C.CDLL(str(out))
        lib=compile_lib(ROOT/'science/r14c_work/native/sources/kernel.cpp','reach.so')
        lib.calc.argtypes=[C.c_int,C.c_int]+[ptr]*8+[iptr]; lib.calc.restype=None
        masks=np.zeros((len(routes),4),dtype=np.intc)
        lib.calc(len(routes),11,*map(p,[origin,defenders,velocity,routes,q,pr,phys,prof]),masks.ctypes.data_as(iptr))
        ex=compile_lib(ROOT/'science/d4_reference/src/aware/exposure.cpp','exposure.so')
        ex.exposure.argtypes=[C.c_int64,kptr]+[ptr]*5; ex.exposure.restype=None
        v=np.ascontiguousarray(routes[:,:2]-origin); b=np.tile(origin,(len(routes),1)); norm=np.sum(v*v,axis=1); keys=np.zeros(len(routes),dtype=np.int64); sums=np.zeros(11)
        ex.exposure(len(routes),keys.ctypes.data_as(kptr),*map(p,[b,v,norm,defenders,sums]))
    blocked=(masks>0).all(axis=1)
    union=np.where(blocked,np.bitwise_or.reduce(masks,axis=1),0)
    members=(union[:,None] & (1<<np.arange(11)))>0
    alloc=members/np.maximum(members.sum(1),1)[:,None]
    weights=np.array([1.,4.,2.,3.]) # illustrative positive danger weights
    app=100*alloc.mean(0); dw=100*weights@alloc/weights.sum()
    exposure=100*sums/len(routes)
    # Independent finite-segment distance formula for the exposure kernel.
    delta=defenders[None,:,:]-b[:,None,:]; t=np.clip(np.sum(delta*v[:,None,:],axis=2)/norm[:,None],0,1)
    logits=-np.sum((delta-t[:,:,None]*v[:,None,:])**2,axis=2)/200
    shares=np.exp(logits-logits.max(1,keepdims=True)); shares/=shares.sum(1,keepdims=True)
    np.testing.assert_allclose(exposure,100*shares.mean(0),rtol=0,atol=1e-10)
    # Original expected-value allocator, with invented coefficients and context.
    model={'n':1,'coef':[[1.]],'roles':['synthetic'],'team_coef':[55.]}
    epp,total=predict(np.ones((1,1)),np.zeros((1,11),dtype=int),model); epp=epp[0]
    np.testing.assert_allclose([app.sum(),dw.sum(),exposure.sum(),epp.sum()], [100*blocked.mean(),100*weights[blocked].sum()/weights.sum(),100,total[0]],rtol=0,atol=1e-10)
    np.testing.assert_array_equal(blocked, [True,False,True,False])
    np.testing.assert_allclose([app.sum(),dw.sum(),total[0]], [50,30,55],rtol=0,atol=1e-10)
    if not np.all((app>=0)&(dw>=0)): raise ValueError('Negative allocation')
    return dict(status='PASS_SYNTHETIC_COMPONENT_DEMO',scope='Invented inputs and coefficients; not calibrated match inference',route_masks=masks.tolist(),collectively_restricted=blocked.tolist(),mechanical_app=app.tolist(),illustrative_danger_app=dw.tolist(),reference_exposure=exposure.tolist(),illustrative_mechanical_epp=epp.tolist(),illustrative_mechanical_sae=(app-epp).tolist(),team_mechanical_app=float(app.sum()),team_illustrative_danger_app=float(dw.sum()),team_illustrative_epp=float(total[0]))

if __name__=='__main__': print(json.dumps(demo(),indent=2))
