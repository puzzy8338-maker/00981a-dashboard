"""Restore the exact uploaded archive files on first deployment, then discard seed bundles."""
import hashlib
from zipfile import ZipFile
from pathlib import Path
from common import ROOT, DATA, read_json
from portfolio import file_date

def digest(data):
    return hashlib.sha256(data).hexdigest()

def main():
    packs=sorted((ROOT/'archive'/'bootstrap').glob('*.zip'))
    if not packs:
        print('No seed bundles; existing archive remains unchanged.')
        return False
    manifest=read_json(DATA/'bootstrap_manifest.json',{})
    encountered=set()
    for pack in packs:
        with ZipFile(pack) as z:
            for member in z.infolist():
                if member.is_dir():continue
                name=member.filename
                rel=Path(name)
                if rel.is_absolute() or '..' in rel.parts or name not in manifest:
                    raise ValueError(f'Unexpected seed entry: {name}')
                if rel.parts[:2] not in [('archive','portfolio'),('archive','price_cache')]:
                    raise ValueError(f'Unexpected archive location: {name}')
                data=z.read(member)
                if digest(data)!=manifest[name]:
                    raise ValueError(f'Checksum mismatch: {name}')
                p=ROOT/rel
                if p.exists() and digest(p.read_bytes())!=manifest[name]:
                    raise ValueError(f'Will not overwrite differing existing file: {p}')
                if not p.exists():
                    p.parent.mkdir(parents=True,exist_ok=True)
                    temp=p.with_suffix(p.suffix+'.tmp')
                    temp.write_bytes(data)
                    temp.replace(p)
                encountered.add(name)
    if encountered!=set(manifest):
        raise ValueError('Seed contents do not match manifest')
    print(f'Restored and verified {len(encountered)} exact original archive files.')
    for pack in packs:pack.unlink()
    return True

if __name__=='__main__':
    from import_price_cache import main as import_cache
    if main():
        import_cache()
