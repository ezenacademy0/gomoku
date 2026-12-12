"""The setup observer rejects profile changes before running a binary."""
import argparse
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import probe_empty_assets as subject
from test_rapfi_pro_match import fixture
from rapfi_match import pack, sha


class EmptyAssetTests(unittest.TestCase):
    def test_profile_binding(self):
        m, raw = fixture("long-pro")
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            args = argparse.Namespace(run=out, baseline=None, candidate=None, config_dir=None,
                                      manifest_sha256=sha(pack(m)))
            (out/"openings.json").write_bytes(raw)
            (out/"manifest.json").write_bytes(pack(m))
            with patch.object(subject.core,"inputs",return_value=m):
                self.assertEqual(subject.profile(args)[1],m)
            for name, bad in (("cpus",[1]), ("hash_kib",8192), ("assets",{}),
                              ("turn_ms",20000), ("candidate_sha256","0"*64)):
                with self.subTest(name=name), patch.object(subject.core,"inputs",return_value={
                        **m,name:bad}), self.assertRaises(ValueError):
                    subject.profile(args)
            (out/"manifest.json").write_bytes(pack(m)+b"\n")
            with self.assertRaises(ValueError):
                subject.profile(args)


if __name__ == "__main__":
    unittest.main()
