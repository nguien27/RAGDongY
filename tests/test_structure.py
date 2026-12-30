from pathlib import Path
import sys,ast,json,tempfile,unittest,zipfile,subprocess
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from ragdongy.ui import ChatUI
class Fake:
 def __init__(self,w):self.work=Path(w);self.service=self
 def export(self):
  p=self.work/'fixture.zip'
  with zipfile.ZipFile(p,'w') as z:z.writestr('fixture','synthetic')
  return p
 def ask(self,q):return 'SYNTHETIC '+q,'Synthetic source','SYNTHETIC status',str(self.export())
class Tests(unittest.TestCase):
 def test_config_and_modules(self):
  cfg=json.loads((ROOT/'config/local.json').read_text());self.assertEqual(cfg['port'],7860)
  for p in (ROOT/'src').rglob('*.py'):compile(p.read_text(),str(p),'exec')
  from ragdongy.__main__ import main
  self.assertTrue(callable(main))
 def test_chat_roundtrip_and_persistence(self):
  with tempfile.TemporaryDirectory() as td:
   ui=ChatUI(Fake(td));v=ui.load();key=v[2];rows=list(ui.send('Question?',key));self.assertEqual(len(rows[-1][0]),2);self.assertIn('SYNTHETIC',rows[-1][0][-1]['content']);self.assertIn('Synthetic source',ui.source(key,'0'));self.assertEqual(len(ChatUI(Fake(td)).select(key)[0]),2)
 def test_runtime_lock_pins(self):
  x=json.loads((ROOT/'config/runtime.lock.json').read_text());self.assertEqual(x['model'],'gemma3:12b-it-q4_K_M');self.assertEqual(len(x['input_sha256']),64)
if __name__=='__main__':unittest.main()
