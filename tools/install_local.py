"""Install the authenticated private application in an ignored runtime directory."""
import argparse, hashlib, json, pathlib, tempfile, zipfile, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]

def digest(f):
    h=hashlib.sha256()
    for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def install(archive, target):
    pin=json.loads((ROOT/'tools/release_pin.json').read_text())
    with archive.open('rb') as f:
        if digest(f)!=pin['sha256']: raise ValueError('Archive SHA-256 mismatch')
    if target.exists(): raise ValueError('Target already exists; choose a new directory')
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staging=pathlib.Path(tmp)/'site'; staging.mkdir()
        with zipfile.ZipFile(archive) as z:
            if len(z.namelist())!=len(set(z.namelist())): raise ValueError('Duplicate archive entries')
            for member, expected in pin['site'].items():
                rel=pathlib.PurePosixPath(member).relative_to('site')
                if rel.is_absolute() or '..' in rel.parts: raise ValueError('Unsafe path')
                p=staging.joinpath(*rel.parts); p.parent.mkdir(parents=True,exist_ok=True)
                with z.open(member) as src,p.open('wb') as dst: shutil.copyfileobj(src,dst)
                with p.open('rb') as f:
                    if digest(f)!=expected: raise ValueError('Payload hash mismatch: '+member)
        staging.rename(target)
    print('Verified and installed',len(pin['site']),'site files into',target)

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('archive',type=pathlib.Path);p.add_argument('--target',type=pathlib.Path,default=ROOT/'runtime'/'site');a=p.parse_args();install(a.archive,a.target)
