#!/usr/bin/env python3
"""Build one pinned Lab 1 experiment, never stacking changes on the checkout."""
from argparse import ArgumentParser, Namespace
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

import build_rapfi as compiler

ROOT = Path(__file__).resolve().parents[1]
BASE = "4fa323e8b9d04193f994b6a90325d7d33fee9462"
# One base, one patch, one expected Git tree for Rapfi/. Not an arbitrary patch reader.
EXPERIMENTS = {
    "lab1": (None, BASE),
    "lab2-rc1": ("70d4f96d036cd7d310bf22b9a374c98e58f5bae79628c570210c3382a2ab5546",
                 "a48e99d8de28587bf5c6bc3659156d6e34fa8aeb"),
    "lab2-preview": ("8ff238db6fbf6b9f30ea328c34d48b6a45adb091b01114764a545fffcdeab75f",
                     "bc10cf1b892527176389def672ab1df9b6c77d1c"),
    "standard-proof": ("252c83cadc3dceab53d119d90a8d0a293ec350918ab11d29ec06acc105f293da",
                       "cbabdca0adba185bb679f36591812731853d6758"),
    "standard-shield": ("1c911df9dbb1f9db46d9c79ed50bc5eacb4524e429cac5d015cc08dd9e605cbd",
                        "ee2e240b443778a9b2b16ebf6f93b73c18a5c938"),
    "tail-oracle": ("fee1da4de6ebb57d914b35f4668a8b9982c5cf5bc6cf55ea3d7d78685ee0193d",
                    "05ab1928468106d1ae5e696f2f0c2f380655b816"),
    "caro-root": ("4f1bff234e051169105df26d2595cbb06754f4f8e47e5d5911b37429e1084a3e",
                  "97153419bc16f978203d0c53724576d3c6563939"),
    "swap2-ranked": ("43649553ce568fb2e8b675e63e7104ffa16609422faaa3783d54a26e13bb1578",
                     "704139aa18ade609c096ce7ee51d5e1635c02792"),
}


def read_patch(root, variant):
    if variant not in EXPERIMENTS:
        raise ValueError("unknown variant")
    digest, _ = EXPERIMENTS[variant]
    if digest is None:
        return None
    path = root/"patches"/(variant+".patch")
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or linked patch")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("review changed patch first: "+variant)
    return data


def output_path(root, out):
    dest = out.resolve()
    if out.is_symlink() or dest.exists() or dest.is_relative_to((root/"Rapfi").resolve()):
        raise ValueError("choose a new output directory outside Rapfi/")
    return dest


@contextmanager
def prepared(root, variant):
    source = root/"Rapfi"
    patch = read_patch(root, variant)
    if source.is_symlink() or compiler.source_tree(source).hex() != BASE:
        raise ValueError("expected a clean pinned Lab 1 tree; local changes were not touched")
    with TemporaryDirectory(prefix="gomoku-lab-") as work:
        home = Path(work).resolve()
        if home.is_relative_to(source.resolve()):
            raise ValueError("choose a temporary directory outside Rapfi/")
        clone = home/"Rapfi"
        shutil.copytree(source,clone,symlinks=True)
        if compiler.source_tree(clone).hex() != BASE:
            raise ValueError("source changed during copy")
        if patch is not None:
            # Never inherit a Git index or a worktree path pointing to the caller.
            env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
            env.update(GIT_CEILING_DIRECTORIES=str(home.parent),
                       GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull)
            subprocess.run(["git","apply","--whitespace=error","-"],
                           cwd=home,env=env,input=patch,check=True)
        expected = EXPERIMENTS[variant][1]
        if compiler.source_tree(clone).hex() != expected:
            raise ValueError("unexpected patched source: "+variant)
        yield home


def run(args):
    target = output_path(ROOT,args.output) if args.output else None
    with prepared(ROOT,args.variant) as source:
        patch,tree = EXPERIMENTS[args.variant]
        result = dict(variant=args.variant, base_tree=BASE, patch_sha256=patch, source_tree=tree)
        if target:
            compiler.run(Namespace(source=source,output=target,isa=args.isa,jobs=args.jobs,
                                   cc="gcc-14",cxx="g++-14",expect_upstream=False))
            built = json.loads((target/"build.json").read_bytes())
            if built["source_tree"] != tree:
                raise ValueError("compiled source differs")
            result["binary_sha256"] = built["binary_sha256"]
            with (target/"variant.json").open("x",encoding="utf-8") as f:
                json.dump(result,f,indent=2,sort_keys=True)
                f.write("\n")
        print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--variant",required=True,choices=sorted(EXPERIMENTS))
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check",action="store_true",help="verify the temporary source only")
    mode.add_argument("--output",type=Path,help="compile into a new folder")
    p.add_argument("--isa",choices=["avx2","avx512vnni"],default="avx2")
    p.add_argument("--jobs",type=int,choices=range(1,33),default=2)
    try:
        run(p.parse_args())
    except (OSError,ValueError,subprocess.CalledProcessError) as e:
        p.error(str(e))
