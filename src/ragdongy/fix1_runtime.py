"""Import the exact GD09_FIX1 files after checking hashes against evaluation artifacts."""
from pathlib import Path
import hashlib,json,sys

def verify_and_import(root):
    root=Path(root).resolve();folder=root/'fix1_backend'
    pin=json.loads((root/'config/provenance/GD09_FIX1_CODE_PIN.json').read_text())
    for name,sha in pin['code_sha256'].items():
        path=folder/name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
            raise RuntimeError('FIX1_CODE_HASH_MISMATCH: '+name)
    sys.path.insert(0,str(folder))
    import improved_backend
    if Path(improved_backend.__file__).resolve()!= (folder/'improved_backend.py').resolve():
        raise RuntimeError('FIX1_BACKEND_IMPORT_CONFLICT')
    return improved_backend.Service
