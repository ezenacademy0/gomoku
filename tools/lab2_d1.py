#!/usr/bin/env python3
"""D1: stock-only Standard screen + offline link to immutable v1 diagnostics."""
import argparse
from collections import Counter
from contextlib import contextmanager, nullcontext
import fcntl
from hashlib import shake_256
from itertools import combinations
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

import rapfi_match as core
import verify_rapfi as verify
import screen_freestyle as geo
import screen_standard as legacy
from rapfi_match import need, pack, parse, sha

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT/"tools"
STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
RC1 = "f2ac731523b96654130ed7dc21880b2b179802c244c8535568f380d139404bcd"
TREE = "a48e99d8de28587bf5c6bc3659156d6e34fa8aeb"
CODE = {**verify.V1_CODE,
        "verify_rapfi.py": "f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710",
        "screen_freestyle.py": "ff4277a0bede5f1e4b9e7f03eb2fa8fcaa400851459feada2c740ce59b1a86f0",
        "screen_standard.py": "9771330faed12f7e61b063003755da0a320c8de195565219a7a43bac96a34d9e"}
KNOWN = {
    "openings/standard-holdout.json": "22dd1c8f1e4968742d5a78c68df3decdc4ea0be8ae92b2c47a61c7064d68d582",
    "openings/standard-development-v3.json": "e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d",
    "openings/standard-smoke.json": "ff59b5204c46bfd439b2e2134d3e0485e0798f189b16cdc2c3a56612f9af3547",
    "analysis/standard-development-v3.json": "a81f57c04e1e4cc17471714ade00a8788e00e100b14ef4a3a2a64ad5b98f32c0",
    "analysis/standard-b/standard-B.json": "3c764472f14d955878af2879893af464ce3677d3215fc25328f2580da23a2ece",
    "analysis/standard-b/stock-only.jsonl": "77f17840e5bca25e740d943738bccd6fcc6a4296f45c69519f994bc7599d30d1",
    "analysis/build-lab2-rc1.json": "c6ff7af45036a1ba3405b8d9554b46d93d6447844972da3b70c37f7fde88dab3"}
ASSETS = {**core.PINNED, core.MODEL: core.CLASSICAL["0.44.01"]}
BASE = dict(size=15, rule="standard", strength=100, pondering=False, assets=ASSETS,
            schema=1, mode="diagnostic", code=verify.V1_CODE, baseline_sha256=STOCK)
MATCH = dict(**BASE, candidate_sha256=RC1, threads=2, hash_kib=131072, turn_ms=3000,
             engine_ms=2800, margin_ms=200)
SCREEN = dict(schema=1, rule="standard", size=15, strength=100, pondering=False,
              assets=ASSETS, baseline_sha256=STOCK, threads=1, hash_kib=32768,
              turn_ms=10000, engine_ms=0)
STAGES = ("gate", "root", "after1", "after2")
LIMITS = ((13, 200_000), (18, 2_500_000), (18, 2_500_000), (18, 2_500_000))
BUDGET, RESERVE = 420_000_000_000, 50_000_000_000


def registration(seed, cpu, pair):
    need(type(cpu) is int and cpu >= 0 and len(pair) == 2 and
         all(type(n) is int and n >= 0 for n in pair) and pair[0] < pair[1], "CPU profile")
    modules = [core, core.renju_referee, verify, geo, legacy]
    need({Path(m.__file__).name:core.filehash(Path(m.__file__)) for m in modules} == CODE,
         "frozen module drift")
    need(all(sha(verify.read(ROOT/p)) == h for p,h in KNOWN.items()), "public input drift")
    verify.fields(parse((ROOT/"analysis/build-lab2-rc1.json").read_bytes()),
                  source_tree=TREE, binary_sha256=RC1, stock=False)
    return dict(format="lab2-d1-v1", selector=core.filehash(Path(__file__)),
                protocol=core.filehash(ROOT/"docs/lab2-d1.md"), seed_sha256=sha(seed),
                modules=CODE, public_inputs=KNOWN, candidate_tree=TREE,
                stock_probe=dict(SCREEN, cpus=[cpu]), match=dict(MATCH, cpus=pair),
                qualification=False)


def exclusions():
    keys = set()

    def add(moves):
        keys.update(geo.key(moves[:i]) for i in range(6, min(len(moves),14)+1))

    for p in KNOWN:
        if p.startswith("openings/"):
            for entry in parse((ROOT/p).read_bytes())["openings"]:
                add(entry["moves"])
    add([(7,7),(1,1),(8,7),(3,1),(9,7),(1,3),(10,7),(3,3)])
    records = parse((ROOT/"analysis/standard-development-v3.json").read_bytes())["trials"]
    need(len(records) == 740, "v3 inventory")
    for row in records:
        _, n, k = row["id"].split("-")
        add(legacy.propose(int(n),int(k)))
    need(sha(pack(sorted(keys))) == "c1b8e311b1899d73c6ddd94468f777a38c0e0a44422055300dc41ac776b74497",
         "changed prior 1948 exclusion keys")
    b = ROOT/"analysis/standard-b"
    lines = (b/"stock-only.jsonl").read_bytes().splitlines()
    need(len(lines) == 582, "B inventory")
    keys.update(parse(line)["board_sha256"] for line in lines[::2])
    for entry in parse((b/"standard-B.json").read_bytes())["openings"]:
        add(entry["moves"])
    return keys


def stream(seed, blocked):
    seen = set()
    for k in range(100_000):
        n = 10 + k % 5
        raw = shake_256(b"gomoku:standard:D1\0"+seed+k.to_bytes(4,"big")).digest(4*(n-1))
        pts, frontier = [(7,7)], geo.NEAR[(7,7)].copy()
        for i in range(0,len(raw),4):
            pts.append(sorted(frontier)[int.from_bytes(raw[i:i+4],"big") % len(frontier)])
            frontier.update(geo.NEAR[pts[-1]])
            frontier.difference_update(pts)
        if not geo.admissible(pts):
            continue
        prior = {geo.key(pts[:j]) for j in range(6,n+1)}
        if prior & blocked or prior & seen:
            continue
        seen.update(geo.key(pts[:j]) for j in range(8,n+1))
        moves = list(map(list,pts))
        core.board(moves,"standard")
        stones = {1:set(),2:set()}
        for i,p in enumerate(pts):
            need(not verify.play(stones,p,1+i%2,"standard"), "referee disagreement")
        yield k,moves


def classify(lines, stage):
    verify.check_messages(lines)
    depth = LIMITS[stage][0]
    scores, mate = {}, False
    for line in lines:
        m = re.match(r"MESSAGE Depth (\d+)-\d+ \| Eval (\S+) \|",line)
        if m:
            d, val = int(m[1]), m[2]
            need(max(scores,default=0) < d <= depth, "unexpected iteration order")
        elif line.startswith("MESSAGE Speed ") and " | Depth " in line:
            last = re.search(r" \| Depth \d+-\d+ \| Eval (\S+) \|",line)
            need(last, "malformed final depth")
            val = last[1]
        else:
            need("Depth " not in line and " | Eval " not in line, "malformed evaluation")
            continue
        if re.fullmatch(r"[+-]?M(?:\d+|\*)",val):
            mate = True
        else:
            need(re.fullmatch(r"[+-]?\d+",val), "unknown evaluation")
            val = int(val)
        if m:
            scores[d] = val
    if mate:
        return "mate",None
    if not {7,10,13,depth} <= scores.keys():
        return "incomplete",None
    val = scores[depth]
    lo,hi = ((55,270),(60,250),(0,350),(25,320))[stage]
    if max(abs(scores[d]) for d in (7,10,13)) > 400 or not lo <= abs(val) <= hi:
        return "outside",None
    return "finite",val


def adjudicate(row, moves, stage, profile):
    need(set(row)=={"ready","close","decision","work_ns"}, "unexpected probe fields")
    about = verify.setup(row["ready"],"baseline",profile)
    need("Gomoku-Lab" not in about and any(
        s.startswith("MESSAGE mix9svq nnue: weight loaded in ") for s in row["ready"]["messages"]),
        "wrong stock identity or network")
    need(verify.exact(row["close"],dict(t="close",role="baseline",exit=0,clean=True,
                                        stderr_sha256=core.EMPTY)), "unclean exit")
    decision = row["decision"]
    xy = verify.check_move(decision,{},0,profile["turn_ms"])
    need(type(row["work_ns"]) is int and decision["elapsed_ns"] <= row["work_ns"] <= RESERVE,
         "inconsistent stock work clock")
    color = 1+len(moves)%2
    stones = {i:set(map(tuple,moves[i-1::2])) for i in (1,2)}
    victory = verify.play(stones,xy,color,"standard")
    need(core.place(core.board(moves,"standard"), list(xy),color,"standard") == victory,
         "referee disagreement")
    reason, value = classify(decision["messages"],stage)
    return ("terminal" if victory else reason), value, list(xy)


def balanced(pool):
    if len(pool) >= 4:
        for three in combinations(pool[:-1],3):
            group = (*three,pool[-1])
            if (sum(len(moves)%2==0 for moves,score in group) == 2 and
                sum((score>0)==(len(moves)%2==0) for moves,score in group) == 2):
                return [moves for moves,score in group]


class Pause(Exception):
    pass


class Budget(Exception):
    pass


def choose(seed, blocked, probe):
    pool, counts = [], Counter()
    try:
        for k,moves in stream(seed,blocked):
            if counts["gates"] == 512 or counts["finalists"] == 40:
                break
            counts["gates"] += 1
            pos = moves
            for stage,name in enumerate(STAGES):
                reason, score, xy = probe(k,pos,stage)
                if reason != "finite":
                    counts[name+"_"+reason] += 1
                    break
                if stage == 0:
                    counts["finalists"] += 1
                else:
                    if stage == 1:
                        root_score = score
                    pos = pos+[xy]
            else:
                counts["eligible"] += 1
                pool.append((moves,root_score))
                group = balanced(pool)
                if group:
                    entries = [dict(id=f"d1-{i:02d}",moves=p) for i,p in enumerate(group,1)]
                    raw = pack(dict(rule="standard",size=15,openings=entries))
                    core.fixtures(raw,"standard",False)
                    return raw,counts
    except Budget:
        counts["work_guard"] += 1
    return None,counts


@contextmanager
def runtime(args, profile):
    need(sorted(os.sched_getaffinity(0))==profile["cpus"], "screen affinity")
    with TemporaryDirectory(dir=args.folder) as temp:
        root = Path(temp)
        d = root/"baseline"
        d.mkdir(mode=0o700)
        pins = dict(engine=STOCK, **ASSETS)
        for name,h in pins.items():
            raw = verify.read(args.stock if name == "engine" else args.assets/name,256 << 20)
            need(sha(raw)==h, "not pinned stock or assets")
            core.once(d/name,raw)
            (d/name).chmod(0o500 if name=="engine" else 0o400)

        def identity():
            return {p.name:(s.st_dev,s.st_ino,s.st_size,s.st_ctime_ns)
                    for p in d.iterdir() for s in (p.lstat(),)}
        initial = identity()

        def query(pos,stage):
            need(identity()==initial, "staged input drift")
            depth, nodes = LIMITS[stage]
            command = f"INFO max_depth {depth}\nINFO max_node {nodes}\n"+core.decision(pos,True)
            start = core.now()
            engine = core.Engine(root,"baseline",profile)
            try:
                ready = engine.setup()
                move = engine.move(command)
            finally:
                close = engine.close()
            return dict(ready=ready,decision=dict(t="move",**move),close=close,work_ns=core.now()-start)

        yield query
        need(initial==identity() and all(core.filehash(d/n)==h for n,h in pins.items()),
             "stock inputs changed")


def reconstruct(args, seed, profile, journal, query):
    """Only a full intent/result pair is resumable. Replay never repairs evidence."""
    journal.seek(0)
    original = os.fstat(journal.fileno()).st_size
    new = total = spent = 0

    def probe(k,pos,stage):
        nonlocal total, new, spent
        if spent+RESERVE > BUDGET:
            raise Budget
        depth,nodes = LIMITS[stage]
        intent = dict(id=total,registration=args.registration,k=k,key=geo.key(pos),
                      stage=STAGES[stage],depth=depth,max_node=nodes)
        if journal.tell() < original:
            need(journal.readline(4097)==pack(intent), "wrong probe order")
            line = journal.readline(1 << 20)
            need(line, "incomplete stock probe")
            row = parse(line)
            need(pack(row)==line, "noncanonical stock probe")
        else:
            need(query is not None, "short stock screen")
            if new==args.max_new:
                raise Pause
            core.append(journal,intent)
            row = query(pos,stage)
            core.append(journal,row)
            new += 1
        answer = adjudicate(row,pos,stage,profile)
        spent += row["work_ns"]
        total += 1
        return answer

    try:
        split,counts = choose(seed,exclusions(),probe)
    except Pause:
        return None,dict(state="paused",queries=total,work_ns=spent)
    need(not journal.read(1), "unexpected extra probes")
    return split,dict(state="complete" if split else "exhausted",queries=total,work_ns=spent,
                      categories=counts,registration=args.registration,
                      journal_sha256=core.filehash(args.folder/"stock.jsonl"),
                      split_sha256=sha(split) if split else None)


def bound_match(a, match, split):
    need(split and verify.is_sha(a.manifest), "missing split or external match pin")
    raw = verify.read(a.match/"manifest.json")
    need(sha(raw)==a.manifest and verify.read(a.match/"openings.json")==split, "manifest or split")
    m = parse(raw)
    verify.validate_manifest(m,split)
    verify.fields(m,**match)
    if not a.summary:
        return dict(binding="manifest-only",qualification=False)
    r = verify.audit(a.match,a.manifest,a.summary,sha(split),code=TOOLS)
    verify.fields(r,audit="consistent",planned=8,completed=8,black=4,white=4,
                  invalid=0,external_pins_matched=True,pinned_threshold_met=False)
    need(' Gomoku-Lab 2 RC1"' in r["versions"]["candidate"]
         and "Gomoku-Lab" not in r["versions"]["baseline"], "diagnostic identity drift")
    def record(color):
        c = Counter(g["result"] for g in r["games"] if g["candidate_color"]==color)
        return [c["win"],c["loss"],c["draw"]]
    return dict(binding="complete",qualification=False,candidate_black=record(1),
                candidate_white=record(2), **{k:r[k] for k in (
                    "wins","losses","draws","pairs","summary_sha256","manifest_sha256")})


def run(a):
    d = a.folder
    need(not d.is_symlink(), "linked screen folder")
    if a.action=="register":
        d.mkdir(mode=0o700)
        seed = os.urandom(32)
        raw = pack(registration(seed,a.cpu,a.match_cpus))
        core.once(d/"seed.hex",seed.hex().encode()+b"\n")
        core.once(d/"registration.json",raw)
        return dict(registration=sha(raw),seed_sha256=sha(seed))
    live = a.action=="screen"
    raw = verify.read(d/"registration.json")
    encoded = verify.read(d/"seed.hex",65)
    need(sha(raw)==a.registration and re.fullmatch(rb"[0-9a-f]{64}\n",encoded),
         "registration or seed")
    seed = bytes.fromhex(encoded.decode())
    r = parse(raw)
    cpu, = r["stock_probe"]["cpus"]
    pair = r["match"]["cpus"]
    need(raw==pack(registration(seed,cpu,pair)), "registration drift")
    journal, receipt, openings = (d/name for name in ("stock.jsonl","receipt.json","openings.json"))
    need(not any(p.is_symlink() for p in (journal,receipt,openings)), "linked evidence")
    if live:
        need(not receipt.exists() and not openings.exists() and
             (a.max_new is None or a.max_new>0), "sealed screen or bad pause cap")
    else:
        need(sha(verify.read(receipt))==a.receipt, "wrong external screen receipt")
    with journal.open("a+b" if live else "rb") as f:
        fcntl.flock(f, (fcntl.LOCK_EX if live else fcntl.LOCK_SH) | fcntl.LOCK_NB)
        if live:
            need(not receipt.exists() and not openings.exists(), "already sealed")
        with (runtime(a,r["stock_probe"]) if live else nullcontext()) as call:
            split,report = reconstruct(a,seed,r["stock_probe"],f,call)
        need(raw==pack(registration(seed,cpu,pair))==verify.read(d/"registration.json")
             and encoded==verify.read(d/"seed.hex",65), "source changed during screen")
        if report["state"]=="paused":
            return report
        if split is None:
            need(not openings.exists(), "unearned split")
        if live:
            if split:
                core.once(openings,split)
            core.once(receipt,pack(report))
        else:
            need(verify.read(receipt)==pack(report) and (not split or verify.read(openings)==split),
                 "changed screen evidence")
    report["receipt_sha256"] = sha(pack(report))
    if not live and a.match:
        report["diagnostic"] = bound_match(a,r["match"],split)
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action",required=True)
    reg, live, replay = [sub.add_parser(op) for op in ("register","screen","replay")]
    for cmd in (reg,live,replay):
        cmd.add_argument("folder",type=Path)
    reg.add_argument("--cpu",type=int,required=True)
    reg.add_argument("--match-cpus",type=int,nargs=2,required=True)
    for cmd in (live,replay):
        cmd.add_argument("--registration",required=True)
    live.add_argument("--stock",type=Path,required=True)
    live.add_argument("--assets",type=Path,required=True)
    live.add_argument("--max-new",type=int)
    replay.add_argument("--receipt",required=True)
    replay.add_argument("--match",type=Path)
    replay.add_argument("--manifest")
    replay.add_argument("--summary")
    a = p.parse_args()
    try:
        if a.action=="replay":
            need(bool(a.match)==bool(a.manifest) and (not a.summary or a.match),
                 "specify both --match and --manifest for a match check")
        print(pack(run(a)).decode(),end="")
    except (OSError,ValueError,TypeError,KeyError,IndexError,OverflowError) as exc:
        p.error(str(exc))


if __name__=="__main__":
    main()
