import json
import tempfile
import unittest
from pathlib import Path
from core.safety_tools import safe_output, atomic_json_with_backup, load_json_with_backup

class SafetyToolsTests(unittest.TestCase):
    def test_output_protection(self):
        with tempfile.TemporaryDirectory() as t:
            src=Path(t)/'original.mp4'; src.write_bytes(b'video')
            self.assertEqual(safe_output(str(src),str(Path(t)/'new.mp4')).name,'new.mp4')
            with self.assertRaises(ValueError): safe_output(str(src),str(src))
            out=Path(t)/'new.mp4'; out.write_bytes(b'existing')
            with self.assertRaises(FileExistsError): safe_output(str(src),str(out))
            self.assertEqual(src.read_bytes(),b'video')
    def test_backup_recovery(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'project.json'
            atomic_json_with_backup(p,{'v':1})
            atomic_json_with_backup(p,{'v':2})
            self.assertEqual(json.loads(p.with_suffix('.json.bak').read_text())['v'],1)
            p.write_text('{bad json')
            self.assertEqual(load_json_with_backup(p),{'v':1})
            atomic_json_with_backup(p,{'v':3})
            self.assertEqual(load_json_with_backup(p),{'v':3})
            self.assertEqual(json.loads(p.with_suffix('.json.bak').read_text())['v'],1)
if __name__=='__main__': unittest.main()
