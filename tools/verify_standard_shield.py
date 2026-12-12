#!/usr/bin/env python3
"""Check a fixed 3x2x8 development probe; count moves, NOT games or proved wins."""
from collections import Counter
import argparse
import json
from pathlib import Path
import re

import inspect_standard_shield as study
import rapfi_match as core
from rapfi_match import need

ATTACK = re.compile(r'MESSAGE Standard proof \| Win within (\d+) plies \| Nodes (\d+) \| Time (\d+)ms')
SHIELD = re.compile(r'MESSAGE Standard shield \| Refuted (\d+),(\d+) by (\d+),(\d+) within (\d+) plies \| '
                    r'Alternative (\d+),(\d+) at depth (\d+) \| Probe budget used (\d+)ms')
SUFFIX = {"lab1": "Gomoku-Lab 1", "cert": "Gomoku-Lab 1 Cert-1", "shield": "Gomoku-Lab 1 Cert Shield"}


def coord(point, i):
    x, y = next((x,y) for y in range(15) for x in range(15)
                if study.transform([x,y],i) == point)
    return chr(65+x)+str(y+1)


def integer(v, low, high):
    return type(v) is int and low <= v <= high


def verify(path, expected):
    raw = path.read_bytes()
    need(core.sha(raw) == expected and raw.endswith(b"\n"), "digest/record ending")
    rows = [core.parse(r) for r in raw.splitlines()]
    need(len(rows)==49 and raw == b"".join(map(core.pack, rows)), "3 arms x 2 turns x 8 orientations")
    cfg = rows[0]
    keys = dict(mode="development-positions-only",threads=1,hash_kib=131072,rule="standard",games=0,
                history_sha256=study.HISTORY, manifest_sha256=study.MANIFEST,
                script_sha256=core.filehash(Path(study.__file__)),
                harness_sha256=core.filehash(Path(core.__file__)),
                assets={**core.PINNED,core.MODEL:core.CLASSICAL["0.44.01"]})
    for key, value in keys.items():
        need(core.pack(cfg[key]) == core.pack(value), "changed "+key)
    need(len(cfg["cpus"])==1 and integer(cfg["cpus"][0],0,65535), "CPU affinity")
    need(integer(cfg["turn_ms"],10,20000) and integer(cfg["margin_ms"],0,cfg["turn_ms"]-1),
         "clock specification")
    builds = cfg["builds"]
    labels = list(SUFFIX)
    need(set(builds)==set(labels) and len(set(builds.values()))==3 and
         builds["lab1"]==study.STOCK_LAB and all(re.fullmatch(r"[0-9a-f]{64}", h)
                                                  for h in builds.values()),"builds")
    moves = study.prefix()
    plan = [(i, arm, before) for i in range(8) for arm in labels[i%3:]+labels[:i%3]
            for before in (70, 71)]
    count = {label:Counter(dict(calls=0, chose_D12=0, chose_I10=0,
                                 attack_messages=0, redirects=0, refuted_D12_by_I10=0))
             for label in labels}
    for r,(i,arm,n) in zip(rows[1:],plan,strict=True):
        need(core.pack([r["symmetry"],r["engine"],r["before"]]) == core.pack([i,arm,n]),"order")
        need(r["binary_sha256"]==builds[arm] and core.ABOUT.fullmatch(r["about"]) and
             SUFFIX[arm]+'", author=' in r["about"],"identity")
        need(integer(r["elapsed_ns"],1,cfg["turn_ms"]*1000000), "timing")
        need(r["close"] == dict(t="close",role="baseline",exit=0,stderr_sha256=core.EMPTY,clean=True)
             and core.HASH.fullmatch(r["queue_marker"]) and integer(r["about_seen"],1,100000),
             "engine cleanup or queue fence")
        history = [study.transform(p,i) for p in moves[:n]]
        need(core.sha(core.pack(history))==r["prefix_sha256"], "wrong starting position")
        reply = r["reply_xy"]
        need(type(reply) is list and len(reply)==2 and all(integer(v,0,14) for v in reply)
             and reply not in history and coord(reply,i)==r["selected"],"reply orientation")
        c = count[arm]
        c["calls"] += 1
        c["chose_D12"] += int(n==70 and r["selected"]=="D12")
        c["chose_I10"] += int(n==71 and r["selected"]=="I10")
        markers = r["markers"]
        need(type(markers) is list and len(markers)<=1,"multiple claims")
        for msg in markers:
            if m := ATTACK.fullmatch(msg):
                d,nodes,ms = map(int,m.groups())
                need(arm!="lab1" and 1<=d<=39 and d%2==1 and 1<=nodes<=65536
                     and ms<=cfg["turn_ms"], "attack marker")
                c["attack_messages"] += 1
            elif m := SHIELD.fullmatch(msg):
                x,y,u,v,bound,ax,ay,depth,ms = map(int,m.groups())
                need(arm=="shield" and [x,y] not in history and [u,v] not in history
                     and all(0<=k<=14 for k in (x,y,u,v)) and [x,y]!=[u,v] and [ax,ay]==reply
                     and reply!=[x,y] and 2<=bound<=40 and bound%2==0
                     and depth>=8 and ms<=cfg["turn_ms"],"redirect marker")
                c["redirects"] += 1
                c["refuted_D12_by_I10"] += int(n==70 and coord([x,y],i)=="D12"
                                                  and coord([u,v],i)=="I10")
            else:
                raise ValueError("unrecognized proof marker")
    return dict(mode=cfg["mode"], games=0, verified_calls=48, counts=count, builds=builds,
                turn_ms=cfg["turn_ms"],margin_ms=cfg["margin_ms"],sha256=expected)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("log",type=Path)
    p.add_argument("--sha256",required=True)
    p.add_argument("--root",type=Path,default=study.ROOT)
    args=p.parse_args()
    study.ROOT=args.root.resolve()
    print(json.dumps(verify(args.log,args.sha256),sort_keys=True,indent=2))
