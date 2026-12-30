"""Materialize the byte-verified original runtime; never edit its manifest."""
from pathlib import Path,PurePosixPath
import argparse,base64,hashlib,io,json,zipfile
ROOT=Path(__file__).resolve().parents[1]
def bootstrap(input_path):
 lock=json.loads((ROOT/'config/runtime.lock.json').read_text());raw=Path(input_path).read_bytes()
 if hashlib.sha256(raw).hexdigest()!=lock['input_sha256']:raise ValueError('INPUT_SHA_CHANGED')
 with zipfile.ZipFile(io.BytesIO(raw)) as z:payload=base64.b64decode(z.read(lock['payload_name']),validate=True)
 target=ROOT/'private/runtime';target.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(io.BytesIO(payload)) as z:
  for n in z.namelist():
   p=PurePosixPath(n)
   if p.is_absolute() or '..' in p.parts or not p.parts or p.parts[0]!=lock['tool_name'] or ':' in n or chr(92) in n:raise ValueError('UNSAFE_PAYLOAD_PATH')
  if z.testzip():raise ValueError('BAD_PAYLOAD_ZIP')
  z.extractall(target)
 tool=target/lock['tool_name'];manifest=json.loads((tool/'TOOL_MANIFEST.json').read_text())
 for name,expected in manifest['files'].items():
  p=(tool/name).resolve()
  if not p.is_relative_to(tool.resolve()) or hashlib.sha256(p.read_bytes()).hexdigest()!=expected:raise ValueError('RUNTIME_HASH_CHANGED:'+name)
 print('BOOTSTRAP_OK',tool);return tool
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--input',default=str(ROOT/'private/RAGDONGY_LG06_TEXT_INPUT.zip'));a=p.parse_args();bootstrap(a.input)
