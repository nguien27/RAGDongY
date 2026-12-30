from pathlib import Path
import json, hashlib, sys, tempfile, unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'src'))
from ragdongy.ui import ChatUI
class FailingBridge:
    def __init__(self, work):
        self.work=Path(work)
        self.service=self
    def export(self):
        p=self.work/'fake_export.zip'
        p.write_bytes(b'synthetic test only')
        return p
    def ask(self, question):
        raise RuntimeError('test-only synthetic failure, no real model')
class TestDiagnostics(unittest.TestCase):
    def test_error_display_and_saved_traceback(self):
        with tempfile.TemporaryDirectory() as d:
            app=ChatUI(FailingBridge(d))
            start=app.load()
            result=list(app.send('kiểm tra lỗi', start[2]))[-1]
            answer=result[0][-1]['content']
            self.assertIn('UI-', answer)
            items=list((Path(d)/'ui_errors').glob('UI-*.json'))
            self.assertEqual(len(items),1)
            saved=json.loads(items[0].read_text(encoding='utf-8'))
            self.assertIn('test-only synthetic failure', saved['traceback'])
    def test_fix1_source_hashes_unchanged(self):
        pin=json.loads((ROOT/'config/provenance/GD09_FIX1_CODE_PIN.json').read_text())
        for name, expected in pin['code_sha256'].items():
            got=hashlib.sha256((ROOT/'fix1_backend'/name).read_bytes()).hexdigest()
            self.assertEqual(got, expected)
if __name__ == '__main__': unittest.main()
