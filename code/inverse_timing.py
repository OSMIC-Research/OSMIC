"""Balanced process-level timing of two inverse functions on identical full archive frames."""
import argparse,json,os,random,time,subprocess,csv
from pathlib import Path
from filecmp import cmp
from bench.compare import exact_sign
import numpy as np,pandas as pd
def order_for(names):
    rng=random.Random(259313)
    for name in names:
        rows=[0,1]*3
        rng.shuffle(rows)
        for pair,flip in enumerate([0]+rows):
            yield name,pair,('envelope','pivot')if flip else ('pivot','envelope')
def verify(d):
    assert d.notna().all().all()and d.dataset.nunique()==16 and len(d)==224
    assert d['match'].eq(True).all() and d.elapsed_ns.gt(0).all() and d["size"].gt(0).all()
    assert d.groupby('dataset').size().eq(14).all()and d.groupby('dataset').frame.nunique().eq(1).all()
    assert (d.frame==((d.chunks-1)//2)).all()and d.cpu.nunique()==1
    for i,(k,p,order)in enumerate(order_for(sorted(d.dataset.unique()))):
        seg=d.iloc[2*i:2*i+2]
        assert seg.dataset.eq(k).all()and seg.pair.eq(p).all()
        assert tuple(seg.engine)==order and tuple(seg.position)==(1,2)
    z=d[d.pair>0].pivot(index=['dataset','pair'],columns='engine',values='elapsed_ns')
    assert z.shape==(96,2)and not z.isna().values.any()
    z['ratio']=z['envelope']/z['pivot']
    g=z.groupby('dataset').median().reset_index()
    v=g.ratio.to_numpy()
    rng=np.random.default_rng(268317)
    bounds=np.exp(np.quantile(np.log(v)[rng.integers(0,len(v),size=(32768,len(v)))].mean(axis=1),[.025,.975]))
    w=int((v>1).sum());l=int((v<1).sum())
    s=pd.DataFrame([dict(datasets=len(v),pairs=len(z),wins=w,losses=l,ties=len(v)-w-l,
        p=exact_sign(w,w+l),gm=np.exp(np.log(v).mean()),low=bounds[0],high=bounds[1],
        smallest=v.min(),largest=v.max())])
    return g,s
def run(a):
    if not __debug__:raise RuntimeError('enable assertions')
    affinity=os.sched_getaffinity(0)
    if len(affinity)!=1:raise RuntimeError('use taskset with a single core')
    exes={'pivot':a.pivot.resolve(strict=True),'envelope':a.envelope.resolve(strict=True)}
    assert not cmp(*exes.values(),shallow=False)
    base=a.base/'primary'/a.method/'run1'
    dest=a.base/'inverse'
    dest.mkdir(exist_ok=False)
    decoded=dest/'restored'
    decoded.mkdir()
    data=Path('inputs/Center')
    names=sorted(x.name for x in base.iterdir()if x.is_dir())
    assert len(names)==16
    obs=dest/'observations.csv'
    with obs.open('x',newline='')as f:
        writer=csv.writer(f)
        writer.writerow('dataset pair position engine frame chunks size elapsed_ns match cpu'.split())
        for name,pair,order in order_for(names):
            k=base/name
            chunks=json.loads((k/'measured.json').read_text())['chunks']
            i=(chunks-1)//2
            s=data/name
            assert json.loads((s/'origin.json').read_text())['first_chunk']==i
            ref=s/(name+'.log')
            inc=k/'frames'/('chunk_%d.ilc'%i)
            for j,engine in enumerate(order,1):
                out=decoded/(name+'_%d_%d.log'%(pair,j))
                command=[exes[engine],'one',inc,out]
                assert inc.read_bytes()
                start=time.perf_counter_ns()
                r=subprocess.run(command,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                elapsed=time.perf_counter_ns()-start
                if r.returncode:raise RuntimeError((name,pair,engine,r.returncode,r.stderr))
                ok=cmp(ref,out,shallow=False)
                writer.writerow([name,pair,j,engine,i,chunks,ref.stat().st_size,elapsed,ok,min(affinity)])
                f.flush()
                assert ok
    g,s=verify(pd.read_csv(obs))
    g.to_csv(dest/'by_source.csv',index=False);s.to_csv(dest/'summary.csv',index=False)
    print(g.to_string(index=False))
    print(s.to_string(index=False))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('pivot',type=Path)
    p.add_argument('envelope',type=Path)
    p.add_argument('base',type=Path)
    p.add_argument('--method',default='v2_mix')
    run(p.parse_args())
