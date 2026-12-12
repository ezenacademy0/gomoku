#!/usr/bin/env python3
"""Reproduce F1 selection from the disclosed inputs, without executing an engine.

A private source-index file originally bound local file names to source hashes.
This entry point does not claim to reconstruct those labels. They are preflight
metadata, not inputs to drawing, excluding, evaluating or choosing openings.
The original verifier still checks that file unmodified on the originating host.
"""
from pathlib import Path
import json
import re
import screen_freestyle as s
from rapfi_match import need, pack, parse, sha, filehash

FOLDER = Path(__file__).resolve().parents[1]/"analysis/freestyle-f1"
PIN = "68f7af391ce9b819c102aac04a0d4bfc14f44a9b61a13a5123e3b30493428787"
PRE = "03828cddfb22818316b72ad35ce82c3451620f02fc30cd7a5deb8ac292bc4d23"
POST = "8e445391ab42b7e122d97760adde888ed4f8778c536ba51f972ba077af9ef747"
SPLIT = "ade10752b2c1e1ced3b4b3351088f9cc6e7a8523cd8473e55758dcd1aaafe488"
JOURNAL = "13e67b7fa284eb0e20d72dca865487d34540dd6b775fda8ca2fe313312c5ffc0"


def checked(name, digest):
    f = FOLDER/name
    need(f.is_file() and not f.is_symlink() and filehash(f)==digest,"changed "+name)
    return f.read_bytes()


def verify():
    pre=parse(checked("preregistration.json",PRE))
    reg=parse(checked("registration.json",PIN))
    need(pre.keys()=={"protocol.md","seed.bin","blocked.json","scope.json"}, "unexpected prerequisites")
    need(reg["preregistration_sha256"]==PRE and reg["selector_sha256"]==filehash(Path(s.__file__)),
         "selector")
    for module in (s.core,s.core.renju_referee):
        path = Path(module.__file__)
        need(filehash(path)==reg["tools"][path.name],"shared source changed")
    checked("protocol.md",pre["protocol.md"])
    checked("receipt.json",POST)
    checked("openings.json",SPLIT)
    checked("stock.jsonl",JOURNAL)
    txt=(FOLDER/"seed.hex").read_bytes()
    need(re.fullmatch(rb"[a-f0-9]{64}\n",txt), "seed encoding")
    seed=bytes.fromhex(txt.decode("ascii"))
    need(sha(seed)==pre["seed.bin"],"seed digest")
    blocked=parse(checked("blocked.json",pre["blocked.json"]))
    need(len(blocked)==1948 and blocked==sorted(set(blocked)), "exclusion set")
    with (FOLDER/"stock.jsonl").open("rb") as file:
        picker=s.replay(file,s.stream(seed,set(blocked)),PIN)
    need(picker.complete() and picker.total==122, "screen incomplete")
    s.materialize(FOLDER,picker,PIN,False)
    return dict(chosen=5,excluded=len(blocked),read_only=True,engine_started=False,
                scope_index_verified=False,private_scope_sha256=pre["scope.json"])


if __name__=="__main__":
    print(json.dumps(verify(),sort_keys=True))
