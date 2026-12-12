"""Source isolation, allow-list and fresh-directory checks. No compiler or download required."""
from pathlib import Path
import os
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import build_variant as variants


class VariantTests(unittest.TestCase):
    def test_registered_sources_match_and_avoid_checkout(self):
        base = variants.ROOT/"Rapfi"
        for key,(_,tree) in variants.EXPERIMENTS.items():
            with self.subTest(key=key), patch.dict(os.environ, {"GIT_DIR":"/missing-variant-repo"}):
                with variants.prepared(variants.ROOT,key) as work:
                    self.assertNotEqual(work/"Rapfi",base)
                    self.assertEqual(variants.compiler.source_tree(work/"Rapfi").hex(),tree)
                self.assertFalse(work.exists())
        self.assertEqual(variants.compiler.source_tree(base).hex(),variants.BASE)

    def test_unknown_or_tampered_patch_and_changed_base(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            (root/"Rapfi").mkdir()
            (root/"patches").mkdir()
            (root/"patches/tail-oracle.patch").write_text("not the registered patch")
            with self.assertRaisesRegex(ValueError,"unknown"):
                variants.read_patch(root,"../unknown")
            with self.assertRaisesRegex(ValueError,"changed patch"):
                variants.read_patch(root,"tail-oracle")
            with self.assertRaisesRegex(ValueError,"clean pinned"):
                with variants.prepared(root,"lab1"):
                    self.fail("must not build from a modified source")

    def test_caro_prerequisites_are_checked_in_order(self):
        self.assertEqual(variants.recipe("caro-search"), ("caro-root","caro-proof","caro-search"))
        self.assertEqual(variants.recipe("caro-proof"), ("caro-root","caro-proof"))
        self.assertEqual(variants.recipe("fast-threat"), ("fast-threat",))
        with self.assertRaisesRegex(ValueError, "unknown"):
            variants.recipe("../caro-root")
        with patch.dict(variants.EXPERIMENTS,
                        {"caro-proof":(variants.EXPERIMENTS["caro-proof"][0],"0"*40)}):
            with self.assertRaisesRegex(ValueError,"unexpected patched source: caro-proof"):
                with variants.prepared(variants.ROOT,"caro-search"):
                    self.fail("intermediate tree mismatch was ignored")

    def test_caro_missing_dependency_fails_before_copy(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            (root/"patches").mkdir()
            (root/"patches"/"caro-search.patch").write_bytes(
                variants.read_patch(variants.ROOT, "caro-search"))
            with self.assertRaisesRegex(ValueError,"missing or linked patch"):
                with variants.prepared(root,"caro-search"):
                    self.fail("unregistered dependency was used")

    def test_existing_or_nested_output_is_rejected(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            for dest in [root,root/"Rapfi/build"]:
                with self.assertRaises(ValueError):
                    variants.output_path(root,dest)
            self.assertEqual(variants.output_path(root,root/"build"),(root/"build").resolve())


if __name__ == "__main__":
    unittest.main()
