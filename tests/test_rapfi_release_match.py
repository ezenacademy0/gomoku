"""Cross-release driver tests use synthetic programs and temporary asset pins only."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "tools"), str(HERE)]
import rapfi_release_match as release
from test_rapfi_match import BRAIN, OPEN, opening_set

core = release.core


@unittest.skipUnless(sys.platform == "linux", "native protocol tests require Linux")
class ReleaseDiagnostic(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.a = argparse.Namespace(
            baseline=self.d / "stable", candidate=self.d / "dev",
            baseline_config_dir=self.d / "stable-assets",
            candidate_config_dir=self.d / "dev-assets",
            openings=self.d / "open.json", output=self.d / "run", rule="standard",
            threads=1, hash_kib=1024, turn_ms=500, margin_ms=150,
            stop_after=None, prepare_only=False, resume=False, manifest_sha256=None)
        self.a.openings.write_bytes(opening_set([OPEN]))
        for role, version in release.VERSION.items():
            folder = getattr(self.a, role + "_config_dir")
            folder.mkdir()
            for f in core.PINNED:
                (folder / f).write_bytes(f.encode())
            (folder / core.MODEL).write_text(version)
            # Engine asserts only its own model is present in its cwd.
            path = getattr(self.a, role)
            path.write_text(f"#!{sys.executable}\nfault = 'ok'\n"
                            f"assert open({core.MODEL!r}).read() == {version!r}\n"
                            + BRAIN.replace("0.44.01", version))
        for p in (patch.dict(core.PINNED, {f: core.sha(f.encode()) for f in core.PINNED}),
                  patch.dict(core.CLASSICAL, {v: core.sha(v.encode()) for v in release.VERSION.values()}),
                  patch.object(release, "STOCK", core.filehash(self.a.baseline))):
            p.start()
            self.addCleanup(p.stop)

    def launch(self):
        with contextlib.redirect_stdout(io.StringIO()):
            return release.run(self.a)

    def read(self, name):
        return json.loads((self.a.output / name).read_bytes())

    def test_release_mode_and_dual_identity(self):
        self.assertEqual(self.launch(), 0)
        m = self.read("manifest.json")
        self.assertEqual((m["mode"], m["schema"]), ("release-diagnostic", 2))
        self.assertEqual((m["baseline_release"], m["engine_ms"]), ("250615", 350))
        self.assertEqual({k for k in m["assets"]["baseline"]
                          if m["assets"]["baseline"][k] != m["assets"]["candidate"][k]},
                         {core.MODEL})
        summary = self.read("summary.json")
        self.assertEqual((summary["mode"], summary["completed"], summary["invalid"]),
                         ("release-diagnostic", 2, 0))
        for name, digest in summary["files"].items():
            self.assertEqual(digest, core.filehash(self.a.output / name))
            rows = [core.parse(r) for r in (self.a.output / name).read_bytes().splitlines()]
            self.assertEqual(rows[1]["commands"], rows[2]["commands"])
            self.assertIn('version="0.43.01', rows[1]["about"])
            self.assertIn('version="0.44.01', rows[2]["about"])

    def test_asset_or_role_mismatch(self):
        dev = self.a.candidate_config_dir
        with self.subTest("wrong ABI"):
            self.a.candidate_config_dir = self.a.baseline_config_dir
            with self.assertRaisesRegex(ValueError, "incompatible classical model"):
                self.launch()
        self.a.candidate_config_dir = dev
        with self.subTest("wrong shared NNUE"):
            (dev / core.NETWORKS["standard"][0]).write_bytes(b"other")
            with self.assertRaisesRegex(ValueError, "network hash"):
                self.launch()
        self.assertFalse(self.a.output.exists())

    def test_forged_stock_refused_before_play(self):
        self.a.baseline.write_text(self.a.baseline.read_text() + "# changed\n")
        with self.assertRaisesRegex(ValueError, "official release executable"):
            self.launch()
        self.assertFalse(self.a.output.exists())

    def test_wrong_engine_version_is_not_a_win(self):
        p = self.a.candidate
        p.write_text(p.read_text().replace('version="0.44.01', 'version="0.43.01'))
        self.assertEqual(self.launch(), 2)
        s = self.read("summary.json")
        self.assertEqual((s["wins"], s["losses"], s["completed"], s["invalid"]), (0, 0, 0, 1))

    def test_prior_pin_required_at_resume(self):
        self.a.stop_after = 1
        self.assertEqual(self.launch(), 0)
        self.a.stop_after = None
        self.a.resume = True
        with self.assertRaisesRegex(ValueError, "pin"):
            self.launch()
        self.a.manifest_sha256 = core.filehash(self.a.output / "manifest.json")
        first = core.filehash(self.a.output / "game-001.jsonl")
        self.assertEqual(self.launch(), 0)
        self.assertEqual(core.filehash(self.a.output / "game-001.jsonl"), first)
        self.assertEqual(self.read("summary.json")["completed"], 2)

    def test_no_acceptance_option(self):
        with patch.object(sys, "argv", ["release", "--mode", "acceptance",
            "--baseline", "a", "--candidate", "b", "--baseline-config-dir", "a",
            "--candidate-config-dir", "b", "--threads", "1", "--output", "out",
            "--openings", "o"]), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as ex:
                release.main()
            self.assertEqual(ex.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
