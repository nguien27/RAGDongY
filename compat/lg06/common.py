"""File integrity and atomic experiment records."""
from pathlib import Path
import hashlib,json,sys,os

ROOT=Path(__file__).resolve().parent
UPSTREAM=ROOT/'upstream'
sys.path.insert(0,str(UPSTREAM))
os.environ['TIKTOKEN_CACHE_DIR']=str(ROOT/'tokenizer_cache')

def read(path):return json.loads(Path(path).read_text())
def digest(value):return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()
def file_hash(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def write(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix(path.suffix+'.tmp')
    temp.write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n');temp.replace(path)
def verify():
    m=read(ROOT/'TOOL_MANIFEST.json')
    for name,sha in m['files'].items():
        p=(ROOT/name).resolve()
        if not p.is_relative_to(ROOT) or not p.is_file() or file_hash(p)!=sha:raise ValueError('TOOL_CHANGED:'+name)
    import lightrag
    from lightrag._version import __version__
    if not Path(lightrag.__file__).resolve().is_relative_to(UPSTREAM) or __version__!=read(ROOT/'UPSTREAM_PIN.json')['version']:raise ValueError('UPSTREAM_IMPORT_CHANGED')
    return digest(m)
