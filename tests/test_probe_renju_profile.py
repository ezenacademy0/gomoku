"""Synthetic R1 receipt/adapter checks only. No live engines or registered openings."""
import argparse
from copy import deepcopy
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import probe_renju_profile as app

core = app.core
observer = app.observer


def role(name):
    marker = "MESSAGE Evaluator Eval[Black]: 99 WR: 0.8000 LR: 0.1000 DR: 0.1000"
    return dict(files={k: dict(raw_sha256=h, bytes=1, events=["open","access","close_nowrite"])
                       for k, h in dict(app.ASSETS, engine=app.BINS[name]).items()},
                cwd_and_exe_checked=True, hashes_checked_before_and_after=True,
                selected_weights=list(app.ACTIVE), setup=core.commands(app.SETTINGS),
                additional_setup=list(observer.EXTRA),
                close=dict(t="close", role=name, exit=0, clean=True, stderr_sha256=core.EMPTY),
                about='name="Rapfi", version="0.44.01 (stub)", author="test", country="test"',
                other_weights_accessed=sorted(k for k in app.ASSETS if k.endswith(".lz4") and k not in app.ACTIVE),
                reported_paths={k:"absolute" for k in (core.CFG,*app.ACTIVE)},
                load_markers=[observer.CONFIG+"<cwd>/config.toml", "MESSAGE Evaluator set to mix9svq.",
                              *[observer.WEIGHT+"<cwd>/"+n for n in app.ACTIVE],
                              "MESSAGE mix9svq nnue: weight loaded in 2ms"],
                evaluator_by_side_to_move=dict(black=marker,white=marker))


def report():
    return dict(app.header(), utc="synthetic", roles={k:role(k) for k in app.BINS})


class ProfileTests(unittest.TestCase):
    def test_metadata_never_deserializes_the_opening_array(self):
        doc = dict(app.IDENTITY, openings=["SYNTHETIC-HIDDEN"])
        raw = core.pack(doc)
        with self.assertRaises(ValueError):
            app.metadata(raw)
        with patch.object(app, "MANIFEST", core.sha(raw)), patch.object(core, "parse", wraps=core.parse) as parser:
            self.assertEqual(app.metadata(raw), app.IDENTITY)
            self.assertNotIn(b"SYNTHETIC-HIDDEN", parser.call_args.args[0])

    def test_v1_contract_remains_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"mock.json"
            p.write_bytes(core.pack(app.IDENTITY))
            a = argparse.Namespace(manifest=p, manifest_sha256=core.filehash(p),
                                   rule=None, engine_sha256=None, role="baseline", assets_only=False)
            with self.assertRaisesRegex(ValueError, "unsupported manifest"):
                observer.source_profile(a)

    def test_no_downgrade_or_role_substitution(self):
        for key, wrong in (("schema", 1), ("threads", 1), ("hash_kib", 131072),
                           ("margin_ms", 100), ("cpus", [0]), ("candidate_sha256", app.BINS["baseline"]),
                           ("screen", None), ("mode", "renju-moves-diagnostic")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                app.fields(dict(app.IDENTITY, **{key:wrong}), app.IDENTITY)
        bad = role("candidate")
        with self.assertRaises(ValueError):
            app.check_role("baseline", bad)

    def test_tampered_weight_path_events_or_evaluation(self):
        initial = report()
        self.assertTrue(app.verify(initial))
        for section, key, value in (("reported_paths",app.ACTIVE[1],"cwd-relative"),
                                    ("close","clean",False),
                                    ("evaluator_by_side_to_move","white","Static Eval")):
            altered = deepcopy(initial)
            altered["roles"]["candidate"][section][key] = value
            with self.assertRaises(ValueError):
                app.verify(altered)
        altered = deepcopy(initial)
        altered["roles"]["baseline"]["files"][app.ACTIVE[1]]["events"] = []
        with self.assertRaises(ValueError):
            app.verify(altered)

    def test_both_roles_must_agree_no_plies(self):
        wrong = report()
        wrong["roles"]["candidate"]["evaluator_by_side_to_move"]["white"] = (
            "MESSAGE Evaluator Eval[Black]: 91 WR: 0.7000 LR: 0.2000 DR: 0.1000")
        for data in (wrong, dict(report(),competitive_plies=1), dict(report(),source_schema=1)):
            with self.assertRaises(ValueError):
                app.verify(data)

    def test_sequential_observers_and_external_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base/"sealed").mkdir()
            a = argparse.Namespace(output=base/"output.json", config_dir=base/"runtime",
                                   manifest=base/"sealed"/"manifest.json")
            a.manifest.write_bytes(b"synthetic")
            visited = []
            def fake_observe(root, name, m):
                visited.append(name)
                return role(name)
            with patch.object(app,"bind",return_value=(a, {})), \
                    patch.object(app,"check_source"), patch.object(core,"stage"), \
                    patch.object(core,"check_stage"), patch.object(app,"metadata",return_value=app.IDENTITY), \
                    patch.object(observer,"observe",side_effect=fake_observe):
                digest = app.observe(a)
                self.assertEqual(visited, ["baseline","candidate"])
                self.assertEqual(app.audit(a.output,digest),digest)
                with self.assertRaises(ValueError):
                    app.audit(a.output,"0"*64)
                with self.assertRaises(ValueError):
                    app.observe(a)
                a.output = base/"sealed"/"receipt.json"
                with self.assertRaises(ValueError):
                    app.observe(a)

    def test_binding_uses_inert_fixture_and_rejects_wrong_affinity(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            args = argparse.Namespace(manifest=folder/"manifest.json",config_dir=folder/"assets",
                                      baseline=folder/"stock",candidate=folder/"variant")
            raw = core.pack(dict(app.IDENTITY, openings=["SYNTHETIC-HIDDEN"]))
            args.manifest.write_bytes(raw)
            pins = {args.config_dir/name:h for name,h in app.ASSETS.items()}
            pins.update({getattr(args,role):h for role,h in app.BINS.items()})
            realhash = core.filehash
            def fixture(path):
                return pins[path] if path in pins else realhash(path)
            with patch.object(app, "MANIFEST", core.sha(raw)), \
                    patch.object(core, "filehash", side_effect=fixture), \
                    patch.object(core.os, "sched_getaffinity", return_value=set(range(9))) as cpus:
                _, m = app.bind(args)
                self.assertEqual(m["openings"], [dict(id="setup-only",moves=[])])
                self.assertEqual(m["mode"], "diagnostic")
                self.assertNotIn(b"SYNTHETIC-HIDDEN",core.pack(m))
                cpus.return_value = set(range(10))
                with self.assertRaises(ValueError):
                    app.bind(args)
