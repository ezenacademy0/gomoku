"""No engines or real weights: check the supplementary probe's hard failure paths."""
import argparse
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import probe_rapfi_assets as probe

core = probe.core
ST = core.NETWORKS["standard"][0]
DIR = Path("/private/role")


class AssetProbeTest(unittest.TestCase):
    def test_path_forms(self):
        cfg = probe.CONFIG + '"config.toml"'
        self.assertEqual(probe.selected([cfg, probe.WEIGHT + ST], DIR, "standard"),
                         {core.CFG: "cwd-relative", ST: "cwd-relative"})
        expected = [core.CFG, *core.NETWORKS["renju"]]
        absolute = [(probe.CONFIG if k == core.CFG else probe.WEIGHT)+str(DIR/k) for k in expected]
        self.assertEqual(probe.selected(absolute, DIR, "renju"), dict.fromkeys(expected, "absolute"))
        with self.assertRaises(ValueError):
            probe.selected(absolute[:-1], DIR, "renju")

    def test_foreign_same_basename_and_wrong_rule(self):
        other = core.NETWORKS["freestyle"][0]
        for cfg, net in (("../config.toml", ST), (core.CFG, f"/other/{ST}"),
                         (core.CFG, other), (core.CFG, f"a/../{ST}")):
            with self.subTest(cfg=cfg, net=net), self.assertRaises(ValueError):
                probe.selected([probe.CONFIG + cfg, probe.WEIGHT + net], DIR, "standard")
        with self.assertRaises(ValueError):
            probe.selected([probe.CONFIG + core.CFG, "MESSAGE test: load weight from " + ST],
                           DIR, "standard")

    def test_access_sequence(self):
        good = ["open", "access", "close_nowrite"]
        probe.evidence({ST: good, "other": []}, [ST])
        for bad in ([], ["open", "close_nowrite"], good[1:], good[:-1], ["access"], ["write"]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                probe.evidence({ST: bad, "other": good}, [ST])

    def test_mutation_and_overflow(self):
        for wd, mask in [(1, 2), (1, 0x200), (-1, 0x4000), (3, 1)]:
            event = probe.EVENT.pack(wd, mask, 0, 4) + b"foo\0"
            with patch.object(probe.os, "read", side_effect=[event, BlockingIOError()]), \
                    self.assertRaises(ValueError):
                probe.read_events(9, 1, {"foo"})

    def test_evaluator_is_not_static(self):
        sample = "MESSAGE Evaluator Eval[Black]: -7 WR: 0.5000 LR: 0.2000 DR: 0.3000"
        self.assertEqual(probe.evaluation([sample]), sample)
        for rows in ([], [sample, sample], [sample.replace("0.5000", "0.9900")],
                     [sample.replace("Evaluator", "Static")], [sample.replace("0.3000", "nan")]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                probe.evaluation(rows)

    def test_manifest_pin_and_binding(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"manifest.json"
            src = dict(schema=1, mode="acceptance", code=probe.V1, rule="standard",
                       assets={"test": "x"}, candidate_sha256="abc", size=15, hash_kib=1048576,
                       strength=100, turn_ms=20000, engine_ms=19500, margin_ms=500, pondering=False,
                       cpus=[0, 1, 2], threads=3)
            raw = core.pack(src)
            path.write_bytes(raw)
            args = argparse.Namespace(role="candidate", manifest=path, manifest_sha256=core.sha(raw),
                                      engine_sha256=None, rule=None, engine=None, config_dir=None,
                                      assets_only=False)
            other = dict(src, cpus=[2], threads=1, hash_kib=131072)
            with patch.object(core, "inputs", return_value=other):
                with self.assertRaises(ValueError):
                    probe.profile(args)
                args.assets_only = True
                self.assertEqual(probe.profile(args)[1], other)
                other["assets"] = {"test": "y"}
                with self.assertRaises(ValueError):
                    probe.profile(args)
            path.write_bytes(raw+b" ")
            with self.assertRaises(ValueError):
                probe.source_profile(args)


if __name__ == "__main__":
    unittest.main()
