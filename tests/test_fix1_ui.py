from pathlib import Path
import json,hashlib,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from ragdongy.fix1_runtime import verify_and_import
from ragdongy.ui import ChatUI
class Fake:
 def __init__(self,root):self.work=Path(root);self.service=self
 def export(self):
  path=self.work/'fake.zip';path.write_bytes(b'synthetic test only');return path
 def ask(self,question):return 'SYNTHETIC '+question,'Nguồn tổng hợp fixture','TEST_ONLY',str(self.export())
class Tests(unittest.TestCase):
 def test_sha_matches_fix1_evaluation(self):
  # Evaluation state is intentionally not published; compare against the independently pinned SHA values.
  pin=json.loads((ROOT/'config/provenance/GD09_FIX1_CODE_PIN.json').read_text())
  for name,hash_ in pin['code_sha256'].items():
   self.assertEqual(hashlib.sha256((ROOT/'fix1_backend'/name).read_bytes()).hexdigest(),hash_)
 def test_fix1_service_import(self):
  Service=verify_and_import(ROOT)
  self.assertEqual(Service.__module__,'improved_backend')
 def test_ui_chat_roundtrip(self):
  with tempfile.TemporaryDirectory() as temp:
   app=ChatUI(Fake(temp));initial=app.load();cid=initial[2]
   entries=list(app.send('Tỳ có tác dụng gì?',cid))
   self.assertIn('SYNTHETIC',entries[-1][0][-1]['content'])
if __name__=='__main__':unittest.main()
