"""Prepare the stated six transfer samples from the verified distributions."""
from pathlib import Path
import json,hashlib,tarfile,io,gzip
import pandas as pd
from bench.trial import persist,now
from cray_get import get
def run():
    root=Path('inputs/comparison-sources/Cray')
    rec=get(root)
    assert len(rec)==6
    seen=set(pd.read_csv('evidence/ledgers/inputs.csv').sha256)
    cases=[];first_refs=set()
    for item in rec:
        pos=item['index'];name=f'XT{pos:02}'
        origin=root/item['name']
        with tarfile.open(origin,'r:gz')as z:
            files=z.getmembers()
            choices=[(u,x)for u,x in enumerate(files)if x.isfile()and Path(x.name).name.lower().endswith('.log')]
            u,s=max(choices,key=lambda t:(t[1].size,-t[0]))
            assert s.size>0
            target=Path('inputs/Independent')/name;target.mkdir(exist_ok=False)
            total=lines=0;cap=64*2**20
            state=hashlib.sha256()
            with z.extractfile(s)as stream,(target/(name+'.log')).open('xb')as out:
                while lines<100000 and total<cap:
                    b=stream.readline(cap-total+1)
                    if not b or len(b)+total>cap:break
                    if not b.endswith(b'\n'):assert len(b)+total==s.size
                    out.write(b);state.update(b);lines+=1;total+=len(b)
            assert lines and total>0 and total<=min(s.size,cap)
            key=state.hexdigest()
            assert key not in seen
            row=dict(dataset=name,distribution=pos,role='post-selection',member_rank=u,member_bytes=s.size,
                     member_count=len(choices),sources=1,size=total,lines=lines,sha256=key,duplicate=key in first_refs)
            first_refs.add(key);cases.append(row)
            persist(target/'origin.json',row)
            print(name,total,lines,row['duplicate'],flush=True)
    d=pd.DataFrame(cases);d.to_csv('evidence/ledgers/XT_inputs.csv',index=False,mode='x')
    print('sealed',len(d),len(first_refs),int(d['size'].sum()),int(d.lines.sum()))
if __name__=='__main__':run()
