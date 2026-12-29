"""Diagnostic probes of support bounds and initial guesses. Use the same 16 central frames as the timings."""
from pathlib import Path
import subprocess,sys,json
import pandas as pd
fields='dataset frame values active wide escapes covered point bracket middle envelope first_hit max_bracket max_middle max_envelope'.split()
def check(z):
    assert z.dataset.nunique()==len(z)==16 and z.notna().all().all()
    assert (z[fields[1:]]>=0).all().all()
    assert (z.covered+z.escapes<=z['values']).all()and (z.first_hit<=z.covered).all()
    assert (z.wide<=z.active).all()and(z.point<=z.first_hit).all()
    for lab,cap in [('bracket',4),('middle',4),('envelope',60)]:
        assert z['max_'+lab].le(cap).all()and (z[lab]>=z.covered).all()
        assert (z[lab]<=z['max_'+lab]*z.covered).all()
    assert ((z.bracket-z.first_hit)>=2*(z.covered-z.first_hit)).all()
def run(exe,e):
    data=Path('inputs/Center')
    p=e/'primary/v2_mix/run1'
    out=e/'probe_counts.csv'
    with out.open('xb')as w:
        w.write((','.join(fields)+'\n').encode())
        for k in sorted(x.name for x in p.iterdir()if x.is_dir()):
            j=json.loads((data/k/'origin.json').read_text())['first_chunk']
            b=subprocess.check_output([exe,p/k/'frames'/f'chunk_{j}.ilc',data/k/(k+'.log')])
            assert int(b.split(b',',1)[0])==j
            w.write((k+',').encode()+b);w.flush()
    z=pd.read_csv(out);check(z)
    print('active frames',int(z.active.gt(0).sum()),'wide',int(z.wide.gt(0).sum()))
    print(z[fields[2:12]].sum().to_string())
    print(z[fields[12:]].max().to_string())
if __name__=='__main__':
    assert __debug__
    run(Path(sys.argv[1]),Path(sys.argv[2]))
