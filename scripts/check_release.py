"""Verify source release file hashes without private books or model weights."""
from pathlib import Path
import json,hashlib,sys
ROOT=Path(__file__).resolve().parents[1]
def verify():
    m=json.loads((ROOT/'RELEASE_MANIFEST.json').read_text(encoding='utf-8'))
    for relative,sha in m['files_sha256'].items():
        p=ROOT/relative
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
            raise RuntimeError('RELEASE_SOURCE_CHANGED: '+relative)
    found={p.relative_to(ROOT).as_posix() for p in ROOT.rglob('*') if p.is_file() and '.git' not in p.parts and '__pycache__' not in p.parts and not p.name.endswith('.pyc') and p.name!='RELEASE_MANIFEST.json'}
    if found!=set(m['files_sha256']):
        raise RuntimeError('RELEASE_FILE_SET_CHANGED: '+str(sorted(found-set(m['files_sha256']))))
    print('RELEASE_OK:', len(m['files_sha256']), 'files')
if __name__=='__main__':
    verify()
