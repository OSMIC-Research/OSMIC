"""Stage the six public USENIX CFDR distributions. No path extraction, no execution."""
from pathlib import Path
import requests,hashlib,json,os,tarfile,re,sys
from zipfile import BadZipFile
def get(root):
    file=Path("catalog/cray-sources.json")
    items=json.loads(file.read_text())['items']
    assert len(items)==6 and [x['index']for x in items]==list(range(6))
    root.mkdir(exist_ok=True,parents=True)
    summary=[]
    for item in items:
        name=item['name'];url=item['link']
        assert re.fullmatch('[0-9-]+[.]tar[.]gz',name) and url=='https://files.usenix.org/s3fs-public/cdn/'+name
        dest=root/name
        if not dest.exists():
            stage=dest.with_suffix(dest.suffix+'.inprogress')
            with requests.get(url,headers={'Accept-Encoding':'identity'},timeout=(12,90),stream=True)as r:
                r.raise_for_status()
                assert r.status_code==200 and r.url==url
                with stage.open('xb')as out:
                    for b in r.iter_content(2**20):
                        if b:
                            assert out.tell()+len(b)<=item['size']
                            out.write(b)
            assert stage.stat().st_size==item['size']
            stage.replace(dest)
        assert dest.is_file() and not dest.is_symlink()and dest.stat().st_size==item['size']
        with dest.open('rb')as h:key=hashlib.file_digest(h,'sha256').hexdigest()
        if 'sha256'in item:assert item['sha256']==key
        row={**item,'sha256':key}
        summary.append(row)
        print('receipt',item['index'],item['size'],flush=True)
    return summary
if __name__=='__main__':
    get(Path('inputs/comparison-sources/Cray'))
