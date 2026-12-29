"""Re-read the locked streams and account for two labelled refinements."""
from pathlib import Path
import sys,os,subprocess,argparse
import pandas as pd,numpy as np
from bench.compare import exact_sign,holm
HEAD=('dataset frame input channels active wide values modelled wide_values escaped overlap several near_only direct '+
      'clock_escapes point_escapes original_tape group_tape fine_tape group_bits fine_bits full grouped fine').split()
def verify(a):
    assert a.index.is_unique and a.notna().all().all()
    assert (a['values']>=a.modelled).all()and (a.modelled>=a.wide_values).all()
    assert (a.wide<=a.active).all()and (a.active<=a.channels).all()
    assert (a.escaped+a.direct+a.near_only==a.modelled).all()
    assert (a.near_only<=a.wide_values).all()and (a.overlap<=a.modelled-a.escaped).all()
    assert (a.several<=a.overlap).all()and (a.several<=a.wide_values).all()
    assert (a.clock_escapes<=a.escaped).all() and (a.point_escapes<=a.escaped).all()
    assert (a.group_bits>=0).all()and (a.fine_bits+1e-6>=a.group_bits).all()
    assert (a.fine_bits<=4*a.overlap+1e-5).all()and (a.group_bits<=3*a.several+1e-5).all()
    assert (a[['full','grouped','fine','input']]>0).all().all()
    assert (a[['original_tape','group_tape','fine_tape']].min(axis=1)>=5*a.active).all()
def effects(d,scope):
    out=[]
    for arm in ['grouped','fine']:
        w=d[arm]/d.full
        best=int((w>1).sum());n=int((w!=1).sum())
        row=dict(policy=arm,files=len(d),full=int(d.full.sum()),alternative=int(d[arm].sum()),wins=best,losses=n-best,ties=len(d)-n,
                 reduction=100*(1-d.full.sum()/d[arm].sum()),gm=np.exp(np.log(w).mean()))
        if scope=='primary':row['p_sign']=exact_sign(best,n)
        out.append(row)
    a=pd.DataFrame(out)
    if scope=='primary':a['p_holm']=holm(a.p_sign)
    return a
def run(exe,base,scope,method):
    dest=base/'refinements'/scope
    dest.mkdir(exist_ok=False,parents=True)
    workers=len(os.sched_getaffinity(0))
    assert 0<workers<=8
    if scope=='external':
        data=Path('inputs/Independent')
        raw=pd.read_csv(base/'external/observations.csv')
        ref=raw[raw['mode']==method].set_index('dataset')
        files=base/'external/proposed/Independent'
    elif scope=='primary':
        data=Path('inputs/Logs')
        ref=pd.read_csv(base/'primary_report/metrics.csv').set_index('dataset')
        files=base/'primary'/method/'run1'
    elif scope=='core':
        data=Path('inputs/Development')
        ref=pd.read_csv(base/(method+'.csv')).set_index('dataset')
        files=base/'trials'/method/'run1'
    else:raise ValueError(scope)
    assert ref.byte_match.eq(True).all()and len(ref)=={'primary':16,'external':6,'core':22}[scope]
    output=dest/'frames.csv'
    with output.open('xb')as fd:
        fd.write((','.join(HEAD)+'\n').encode());fd.flush()
        for k in ref.sort_values('input').index:
            subprocess.run([exe,files,data,k,str(workers)],stdout=fd,check=True)
            print(scope,k,'verified',flush=True)
    a=pd.read_csv(output,float_precision='round_trip')
    assert a.shape==(int(ref.chunks.sum()),len(HEAD))
    verify(a)
    for k,x in a.groupby('dataset'):
        assert x.frame.tolist()==list(range(int(ref.loc[k,'chunks'])))
    b=a.drop(columns='frame').groupby('dataset').sum()
    assert set(b.index)==set(ref.index)
    assert np.array_equal(b.full,ref.loc[b.index,'archive'])and np.array_equal(b.input,ref.loc[b.index,'input'])
    verify(b);b.to_csv(dest/'by_source.csv')
    measures=effects(b,scope);measures.to_csv(dest/'effects.csv',index=False)
    print(scope,len(a),'frames',int(a.input.sum()),'bytes')
    print(measures.to_string(index=False))
    if scope=='external':
        unique=b.drop('XT04')
        assert b.loc['XT03'].equals(b.loc['XT04'])
        effects(unique,scope).to_csv(dest/'distinct.csv',index=False)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('exe',type=Path);p.add_argument('base',type=Path);p.add_argument('scopes',nargs='+',choices=['primary','external','core'])
    p.add_argument('--method',default='v2_mix')
    a=p.parse_args()
    if not __debug__:raise RuntimeError('assertions must be enabled')
    for stage in a.scopes:run(a.exe,a.base,stage,a.method)
