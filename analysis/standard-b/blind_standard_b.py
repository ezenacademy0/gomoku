#!/usr/bin/env python3
"""Blind-B Standard. Standalone stdlib; no engine unless --stock is explicit."""
from hashlib import sha256, shake_256
from pathlib import Path
import argparse, itertools, json, os, re, signal, subprocess

ROOT = Path(__file__).resolve().parent
SEED_SHA = "49b62c53d6e27041dcfd0d5446d39b927b2007eb9df1a328e04d8ac54c06b6c3"
STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
ASSETS = {
    "config.toml": "32b9180c91247541d399ceef62906d5ffeb48e34eb5f261612987633820d5d3c",
    "model210901.bin": "b3425ab5dbb73b25aad6f1c816e4700438c1fca265bf7a9c42aa3c2c006444af",
    "mix9svqstandard_bs15.bin.lz4": "84334f5db96f45b3e36ebdde06d2259d878ae1eb347b7cf74574ac908b8d9e7d",
    "mix9svqfreestyle_bsmix.bin.lz4": "6bc0d1b0ff8e1d857f7f412923cd458f38f1a435087c91ae71fec3676c23ef62",
    "mix9svqrenju_bs15_black.bin.lz4": "7ab8c974c30da07717ce6a504616a62ac8c981500503f0ced0fadefd3f46c5ec",
    "mix9svqrenju_bs15_white.bin.lz4": "a31f318518d3b5630489054d9eb013fd5353c553999640c2bcfd8d95e6fe4e4e"}
BUDGET, CAP = 2048, 500_000
DIRECTIONS = ((1,0),(0,1),(1,1),(1,-1))
AREA = tuple(itertools.product(range(4,11), repeat=2))
NEAR = {p:{q for q in AREA if max(abs(p[0]-q[0]),abs(p[1]-q[1])) == 1} for p in AREA}
LINES = {p:{tuple((p[0]+i*dx,p[1]+i*dy) for i in range(-j,5-j))
            for j in range(5) for dx,dy in DIRECTIONS} for p in AREA}

def check(ok, why):
    if not ok:
        raise ValueError(why)

def pack(x):
    return (json.dumps(x, sort_keys=True, separators=(",",":"))+"\n").encode("ascii")

def digest(b):
    return sha256(b).hexdigest()

def key(pts):
    variants = []
    for t,a,b in itertools.product((0,1),(-1,1),(-1,1)):
        v = sorted((a*p[t], b*p[1-t], i%2) for i,p in enumerate(pts))
        x0,y0,_ = v[0]
        variants.append([(x-x0,y-y0,c ^ v[0][2]) for x,y,c in v])
    return digest(pack(min(variants)))

def tactical(moves):
    colors = set(moves[::2]),set(moves[1::2])
    twos, three = [0,0],False
    for line in set().union(*(LINES[p] for p in moves)):
        b,w = (len(s.intersection(line)) for s in colors)
        if b*w:
            continue
        if b+w >= 4:
            return False
        if b+w == 3:
            three = True
        if b+w == 2:
            twos[int(w>0)] += 1
    return three and min(twos) >= 2

def proposals(seed, blocked):
    seen = set()
    for k in range(CAP):
        length = 9 + (k % 6)
        rnd = shake_256(b"ezenacademy0/gomoku/blind-B/1\0"+seed+k.to_bytes(8,"big")).digest(52)
        moves, frontier = [(7,7)], set(NEAR[(7,7)])
        for j in range(length-1):
            p = sorted(frontier)[int.from_bytes(rnd[4*j:4*j+4],"big") % len(frontier)]
            moves.append(p)
            frontier.update(NEAR[p])
            frontier.difference_update(moves)
        if not tactical(moves):
            continue
        h = key(moves)
        if h in seen or any(key(moves[:n]) in blocked for n in range(6,length+1)):
            continue
        seen.add(h)
        yield k, moves
        if len(seen) >= BUDGET:
            return

def eligible(scores):
    check(isinstance(scores,dict) and all(isinstance(d,str) and d in {str(i) for i in range(1,14)}
                         and (type(x) is int or (type(x) is str and re.fullmatch(r"[+-]M(\d+|\*)",x)))
                         for d,x in scores.items()),"malformed or missing depth messages")
    if any(type(x) is str for x in scores.values()):
        return False
    if not {"7","10","13"} <= scores.keys():
        return False  # clean early exit without complete numeric gates is not a pass
    return abs(scores["7"]) <= 350 and abs(scores["10"]) <= 350 and 100 <= abs(scores["13"]) <= 250

def select(stream, ask):
    # Earliest finishing prefix, then lexicographically first tuple of trial ordinals.
    states, passed = {(0,0,0):()}, {}
    for i,(k,moves) in enumerate(stream):
        s = ask(i,k,moves)
        if not eligible(s):
            continue
        black_turn = len(moves)%2 == 0
        black_edge = (s["13"] > 0) == black_turn  # Eval is relative to side to move.
        passed[i] = moves
        for (n,b,t),chosen in list(states.items()):
            dest = (n+1,b+black_edge,t+black_turn)
            if n < 5 and dest[1] <= 3 and dest[2] <= 3:
                new = chosen+(i,)
                states[dest] = min(states.get(dest,new),new)
        valid = [seq for (n,b,t),seq in states.items() if n==5 and min(b,t)>=2]
        if valid:
            return {"rule":"standard","size":15,"openings":[
                {"id":f"blind-B-{j:02d}","moves":passed[x]} for j,x in enumerate(min(valid),1)]}
    return None

def pin(stock, assets):
    check(os.sched_getaffinity(0)=={6} and digest(stock.read_bytes())==STOCK,"wrong CPU/stock")
    for name,h in ASSETS.items():
        check(digest((assets/name).read_bytes())==h,"wrong asset: "+name)

def timeout(sig, frame):
    raise TimeoutError("stock probe exceeded wall budget")

def measure(stock, assets, moves):
    setup = ["START 15","INFO rule 1","INFO timeout_match 0","INFO timeout_turn 15000",
             "INFO time_left 2147483647","INFO strength 100","INFO thread_num 1",
             "INFO pondering 0","INFO hash_size 32768","INFO usedatabase 0","INFO max_depth 13","BOARD"]
    rows = [f"{x},{y},{1+(i+len(moves))%2}" for i,(x,y) in enumerate(moves)]
    scores, ok, net = {}, False, False
    p = subprocess.Popen([str(stock.resolve()),"--config",str((assets/"config.toml").resolve())],
                         stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                         text=True,encoding="utf-8",env={"LANG":"C","LC_ALL":"C","PATH":os.defpath})
    signal.alarm(25)
    try:
        p.stdin.write("\n".join(setup+rows+["DONE",""]))
        p.stdin.flush()
        for line in p.stdout:
            line = line.strip()
            check(not re.search(r"(?i)error|unknown|failed|fallback|internal config",line),"bad runtime")
            ok |= line == "OK"
            if line.startswith("MESSAGE mix9svq nnue: load weight from "):
                check(line.endswith("mix9svqstandard_bs15.bin.lz4"),"unexpected evaluator")
                net = True
            if line.startswith("MESSAGE Depth "):
                m = re.match(r"MESSAGE Depth (\d+)-\d+ \| Eval (\S+) \|",line)
                check(m and m[1] not in scores,"malformed depth")
                scores[m[1]] = int(m[2]) if re.fullmatch(r"[+-]?\d+",m[2]) else m[2]
            if re.fullmatch(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])",line):
                check(tuple(map(int,line.split(","))) not in moves and ok and net,"illegal reply")
                break
        else:
            raise ValueError("missing reply")
        out,err = p.communicate(input="END\n",timeout=3)
        check(p.returncode==0 and not out and not err,"bad exit")
    finally:
        signal.alarm(0)
        if p.poll() is None:
            p.kill()
        p.wait()
    return scores

def freeze():
    files = ("blind_standard_b.py","protocol.md","blocked.json","make_exclusions.py","scope.json")
    values = {p:digest((ROOT/p).read_bytes()) for p in files}
    return dict(files=values,seed_sha256=SEED_SHA,stock=STOCK,format="blind-b-1")

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stock",type=Path)
    ap.add_argument("--assets",type=Path)
    ap.add_argument("--audit",action="store_true")
    ap.add_argument("--registration",help="SHA-256 of preregistered receipt")
    a = ap.parse_args()
    seed = (ROOT/"seed.bin").read_bytes()
    check(len(seed)==32 and digest(seed)==SEED_SHA,"seed mismatch")
    registration = pack(freeze())
    check((ROOT/"registration.json").read_bytes()==registration,"registration mismatch")
    receipt = digest(registration)
    blocked = set(json.loads((ROOT/"blocked.json").read_bytes()))
    if not (a.stock or a.assets or a.audit):
        print("preregistered",receipt,"blocked",len(blocked),"offline only")
        return
    check(a.registration==receipt,"supply the preregistered SHA-256")
    check((a.audit and not a.stock and not a.assets) or
          (not a.audit and a.stock and a.assets),"use --audit or --stock with --assets")
    journal, output = ROOT/"stock-only.jsonl", ROOT/"standard-B.json"
    if not a.audit:
        pin(a.stock,a.assets)
        signal.signal(signal.SIGALRM,timeout)
        check(not output.exists(),"already sealed")
    with journal.open("rb" if a.audit else "xb") as f:
        def emit(row):
            f.write(pack(row))
            f.flush()
            os.fsync(f.fileno())
        def ask(i,k,moves):
            intent = {"index":i,"proposal":k,"board_sha256":key(moves),"registration":receipt}
            if a.audit:
                check(f.readline()==pack(intent),"journal intent mismatch")
                raw = f.readline()
                s = json.loads(raw)["scores"]
                check(raw==pack(dict(index=i,scores=s)),"noncanonical score")
            else:
                emit(intent)
                s = measure(a.stock,a.assets,moves)
                emit(dict(index=i,scores=s))
            return s
        result = select(proposals(seed,blocked),ask)
        if a.audit:
            check(not f.read(1),"extra probes")
        else:
            pin(a.stock,a.assets)
    check(result is not None,"exhausted predeclared budget; no split")
    raw = pack(result)
    if a.audit:
        check(output.read_bytes()==raw,"wrong split")
    else:
        with output.open("xb") as f:
            f.write(raw)
    print("split",digest(raw),"journal",digest(journal.read_bytes()))

if __name__ == "__main__":
    main()

