"""Verify independent generated cases with repeated, overlapping and separated centres."""
import sys,os,itertools,subprocess
from pathlib import Path
import numpy as np,pandas as pd
def verify(d):
    grid=set(itertools.product([1841,1842,1843],[0,1,4,8,32],[0,1,4],[0,1,2],[0,2]))
    assert len(d)==len(grid)==270 and set(map(tuple,d[['seed','spacing','tail','offset','shape']].values))==grid
    assert d.length.eq(8192).all()and d.length.equals(d.covered+d.escapes)
    assert (d.covered>=d.overlap).all()and (d.overlap>=d.several).all()and (d.several>=0).all()
    assert np.isfinite(d.to_numpy()).all()and (d.ideal>0).all()
    assert (d.group_bits>=0).all()and (d.fine_bits>=d.group_bits).all()
    assert (d.fine_bits<=4*d.overlap+1e-6).all()and (d.group_bits<=3*d.several+1e-6).all()
    assert (d[['full','grouped','fine']].min(axis=1)>d.tail_bytes).all()
    separate=d[(d.spacing==0)|(d.spacing>=8)]
    assert (separate.group_bits==0).all()and separate.full.equals(separate.grouped)
    assert d[d['tail']==0].escapes.eq(0).all()
    assert d.groupby(['seed','spacing','tail','offset']).escapes.nunique().eq(1).all()
    assert (d[d.spacing.between(1,4)].several>0).all()
if __name__=='__main__':
    assert __debug__
    folder=Path(sys.argv[2]);folder.mkdir(exist_ok=False,parents=True)
    name=folder/'grid.csv'
    with name.open('xb')as h:subprocess.run([sys.argv[1]],stdout=h,check=True)
    d=pd.read_csv(name,float_precision='round_trip')
    verify(d)
    print('PASS',len(d),'panels',int(d.length.sum()),'inputs and',len(d)*3,'lossless transmissions')
    print(d.groupby('spacing')[['full','grouped','fine','overlap','several','tail_bytes']].sum().to_string())
