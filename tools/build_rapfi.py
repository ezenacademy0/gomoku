#!/usr/bin/env python3
"""Reproduce the Linux/GCC protocol build. Does not download or modify the source."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

UPSTREAM = "1387d11312190ec66665d361ff07a7c70221b78a"
ORIGINAL_TREE = "5a506c21eda356315d2cfb650db0332dcc760b2f"
ROOT = Path(__file__).resolve().parent.parent


def gitobject(kind, data):
    return hashlib.sha1(kind + b" " + str(len(data)).encode() + b"\0" + data).digest()


def source_tree(folder):
    # Fail on symlink, empty/extra files and unusual modes rather than letting a
    # build from an unexpected checkout masquerade as the untouched comparator.
    entries = []
    for p in folder.iterdir():
        name = os.fsencode(p.name)
        if p.is_symlink():
            raise ValueError(f"unexpected symlink {p}")
        if p.is_dir():
            mode, body = b"40000", source_tree(p)
        elif p.is_file():
            mode = b"100755" if p.stat().st_mode & 0o111 else b"100644"
            body = gitobject(b"blob", p.read_bytes())
        else:
            raise ValueError(f"unexpected entry {p}")
        key = name + (b"/" if mode == b"40000" else b"")
        entries.append((key, mode + b" " + name + b"\0" + body))
    return gitobject(b"tree", b"".join(rec for _, rec in sorted(entries)))


def run(args):
    src = args.source.resolve() / "Rapfi"
    out = args.output.resolve()
    if out.is_relative_to(src):
        raise ValueError("build outside Rapfi/ to keep the source clean")
    tree = source_tree(src).hex()
    if args.expect_upstream and tree != ORIGINAL_TREE:
        raise ValueError(f"not the pinned Rapfi source: {tree}")
    print("Source tree:", tree, flush=True)
    core = re.search(r"^set\(CORE_SOURCES\s+(.*?)\)", (src / "CMakeLists.txt").read_text(),
                     re.MULTILINE | re.DOTALL).group(1).split()
    if len(core) != 42 or any(not re.fullmatch(r"[A-Za-z0-9_/]+\.cpp", s) for s in core):
        raise ValueError("review the new upstream file list before building")
    files = ["external/lz4/src/lz4_all.c", "external/lz4/src/xxhash.c", *core]
    cc = [args.cc, "-O3", "-DNDEBUG"]
    cxx = [args.cxx, "-std=gnu++17", "-O3", "-DNDEBUG", "-DMULTI_THREADING",
           "-DUSE_SSE", "-DUSE_AVX2"]
    if args.isa == "avx512vnni":
        cxx += ["-DUSE_AVX512", "-DUSE_BMI2", "-DUSE_VNNI", "-ffp-contract=off",
                "-mavx512f", "-mavx512dq", "-mavx512bw", "-mavx512vnni", "-mavx512vl", "-mbmi2"]
    else:
        cxx += ["-ffp-contract=off", "-mavx2", "-mfma"]
    inc = ["-Iexternal/" + lib + "/include" for lib in ("cpptoml", "cxxopts", "lz4", "simde")]
    versions = [subprocess.check_output([x[0], "--version"], text=True).splitlines()[0]
                for x in (cc, cxx)]
    out.mkdir(parents=True, exist_ok=False)

    def compile_one(name):
        obj = out / (name.replace("/", "_") + ".o")
        cmd = cc if name.endswith(".c") else cxx
        subprocess.run([*cmd, *inc, "-c", name, "-o", obj], cwd=src, check=True)
        return obj

    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        objs = list(pool.map(compile_one, files))
    binary = out / "pbrain-rapfi"
    subprocess.run([args.cxx, "-O3", *objs, "-lpthread", "-latomic", "-o", binary],
                   cwd=src, check=True)
    if source_tree(src).hex() != tree:
        raise RuntimeError("source changed during build; do not use this result")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    manifest = dict(source_tree=tree, stock=tree == ORIGINAL_TREE, based_on=UPSTREAM,
                    flags={"c": cc, "cxx": cxx}, compiler=versions, isa=args.isa,
                    binary_sha256=digest, objects=files, modules=False, threading=True)
    (out / "build.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print("Executable:", binary, digest, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT, help="parent of Rapfi/")
    p.add_argument("--output", type=Path, required=True, help="new directory")
    p.add_argument("--cc", default="gcc-14")
    p.add_argument("--cxx", default="g++-14")
    p.add_argument("--isa", choices=("avx2", "avx512vnni"), default="avx2")
    p.add_argument("--jobs", type=int, choices=range(1, 33), default=2)
    p.add_argument("--expect-upstream", action="store_true")
    run(p.parse_args())
