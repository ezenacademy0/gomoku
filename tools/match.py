#!/usr/bin/env python3
"""POSIX pbrain paired match runner. No packages, network, or shell required."""
import argparse
from collections import Counter
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import selectors
import signal
import subprocess
import sys
import time

RULES = {"freestyle": 0, "standard": 1}
SIZE = 15
# Five deterministic, distinct, nonterminal opening positions, each used twice.
# These are neutral in *allocation*, not asserted to be equal in theoretical value.
OPENINGS = ((), ((7,7),(7,8)), ((7,7),(8,8)), ((7,7),(7,8),(6,8),(8,7)),
            ((7,7),(8,8),(6,7),(7,6)))
DIRECTIONS = ((1,0),(0,1),(1,1),(1,-1))
DEFAULT_MS = 20000


class MatchError(Exception):
    """An unavailable engine/invalid line is not an on-board win."""


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def wins(board, x, y, rule):
    if rule not in RULES:
        raise ValueError(f"unsupported rule {rule}")
    c = board[x,y]
    for dx,dy in DIRECTIONS:
        length = 1
        for sign in [-1,1]:
            xx,yy = x+sign*dx,y+sign*dy
            while board.get((xx,yy)) == c:
                length += 1
                xx,yy = xx+sign*dx,yy+sign*dy
        if length == 5 or (rule == "freestyle" and length > 5):
            return True
    return False


class Brain:
    """Each game starts fresh, with its own process group and hard response deadline."""
    def __init__(self, argv, cwd):
        self.p = subprocess.Popen(argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, bufsize=0, start_new_session=True)
        self.sel = selectors.DefaultSelector()
        self.sel.register(self.p.stdout, selectors.EVENT_READ)
        self.buf = bytearray()
        self.last_info = ""
        self.info = []
        self.warning = ""

    def send(self, text):
        try:
            self.p.stdin.write((text + "\n").encode("ascii"))
        except OSError as e:
            raise MatchError("engine closed stdin") from e

    def response(self, deadline):
        while True:
            if time.monotonic_ns() >= deadline:
                raise MatchError("engine response exceeded wall-clock deadline")
            pos = self.buf.find(b"\n")
            if pos < 0:
                if len(self.buf) >= 1 << 16:
                    raise MatchError("overlong engine output")
                remaining = max(0.0,(deadline - time.monotonic_ns()) / 1e9)
                if not self.sel.select(remaining):
                    raise MatchError("engine response exceeded wall-clock deadline")
                raw = os.read(self.p.stdout.fileno(), 4096)
                if not raw:
                    raise MatchError("engine exited before response: " + self.last_info[:180])
                self.buf.extend(raw)
                continue
            line = bytes(self.buf[:pos]).decode("utf8", "replace").strip()
            del self.buf[:pos+1]
            if not line or line.split(None,1)[0].upper() in ("MESSAGE","DEBUG","SUGGEST"):
                self.last_info = line
                if line and len(self.info)<8: self.info.append(line[:256])
                if any(w in line.lower() for w in ("failed","fallback","cannot load","unable to load")):
                    self.warning = line[:256]
                continue
            return line

    def close(self):
        try:
            if self.p.poll() is None:
                try:
                    self.send("END")
                    self.p.wait(timeout=.20)
                except (MatchError, subprocess.TimeoutExpired):
                    pass
        finally:
            try: os.killpg(self.p.pid, signal.SIGKILL)
            except ProcessLookupError: pass
            self.p.wait()
            self.p.stdin.close()
            self.p.stdout.close()
            self.sel.close()


def req(b, command, ms):
    start = time.monotonic_ns()
    b.send(command)
    result = b.response(start + ms * 1000000)
    elapsed = time.monotonic_ns() - start
    if elapsed > ms * 1000000:
        raise MatchError("engine response exceeded wall-clock deadline")
    return result, elapsed


def play(args, index, cargs, oargs, journal=None):
    pair = index // 2
    candidate = 1 + index % 2
    opening = OPENINGS[pair]
    g = dict(type="game", id=index+1, pair=pair+1, candidate_color=candidate,
             opening=list(opening), moves=[], winner=0, status="incomplete")
    pieces = {pt:1+i%2 for i,pt in enumerate(opening)}
    board_moves = list(opening)
    try:
        with ExitStack() as stack:
            brains = {}
            for color in (1,2):
                own = color == candidate
                b = Brain(cargs if own else oargs, args.candidate_cwd if own else args.opponent_cwd)
                stack.callback(b.close)
                brains[color] = b
                g["to_move"] = color
                result,_ = req(b, f"START {SIZE}", args.start_ms)
                if result.upper() != "OK":
                    raise MatchError(f"START: {result[:160]}")
                b.send(f"INFO rule {RULES[args.rule]}")
                b.send(f"INFO timeout_turn {args.turn_ms}")
                b.send("INFO timeout_match 0")
                for option in (args.candidate_info if own else args.opponent_info):
                    b.send("INFO " + option)
                # Identical unscored tactical priming for both programs. NNUE weights
                # can load lazily. No information from the actual game is provided.
                warm = "BOARD\n7,7,1\n1,1,2\n8,7,1\n3,1,2\n9,7,1\n1,3,2\n10,7,1\n3,3,2\nDONE"
                result,_ = req(b, warm, args.start_ms)
                if result not in ("6,7","11,7"):
                    raise MatchError(f"warm-up missed legal immediate win: {result[:160]}")
                if (args.candidate_hashclear if own else args.opponent_hashclear):
                    b.send("YXHASHCLEAR") # documented silent command of Rapfi
                result,_ = req(b,"RESTART",args.start_ms)
                if result.upper() != "OK":
                    raise MatchError(f"RESTART: {result[:160]}")
                if b.warning:
                    raise MatchError("engine reported configuration failure: "+b.warning)
                g.setdefault("diagnostics",{})["candidate" if own else "opponent"] = list(b.info)
            seen = set()
            while len(board_moves) < SIZE*SIZE:
                color = len(board_moves)%2+1
                g["to_move"] = color
                b = brains[color]
                if color not in seen:
                    if not board_moves:
                        cmd = "BEGIN"
                    else:
                        cmd = "BOARD\n" + "".join(f"{x},{y},{1 if pieces[x,y]==color else 2}\n"
                                                    for x,y in board_moves) + "DONE"
                    seen.add(color)
                else:
                    x,y = board_moves[-1]
                    cmd = f"TURN {x},{y}"
                reply,elapsed = req(b, cmd, args.turn_ms)
                m = re.fullmatch(r"(\d{1,3}),(\d{1,3})",reply)
                if not m:
                    raise MatchError("invalid move response: "+reply[:160])
                x,y = map(int,m.groups())
                if not (0<=x<SIZE and 0<=y<SIZE) or (x,y) in pieces:
                    raise MatchError("illegal move: "+reply[:160])
                board_moves.append((x,y)); pieces[x,y]=color
                g["moves"].append([x,y,elapsed])
                if journal: jsonline(journal,{"ply":len(board_moves),"color":color,"xy":[x,y],"ns":elapsed})
                if b.warning: raise MatchError("engine reported configuration failure: "+b.warning)
                if wins(pieces,x,y,args.rule):
                    g.update(winner=color, status="won"); break
            else:
                g["status"]="draw"
        g.pop("to_move", None)
    except (MatchError, OSError) as e:
        g["error"] = str(e)
    return g


def jsonline(f, obj):
    f.write(json.dumps(obj, ensure_ascii=False)+"\n")
    f.flush()


def run(args):
    ca = [str(Path(args.candidate).resolve(strict=True))] + args.candidate_arg
    oa = [str(Path(args.opponent).resolve(strict=True))] + args.opponent_arg
    # INFO overrides must not weaken timing/rule or inject extra commands.
    for v in args.candidate_info + args.opponent_info:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]* [ -~]+",v) or v.split()[0].lower() in {
                "rule","timeout_turn","timeout_match","time_left"}:
            raise ValueError("invalid or reserved INFO option")
    manifest = dict(type="manifest",schema=1,created_utc=datetime.now(timezone.utc).isoformat(),
                    rule=args.rule,size=SIZE,games=args.games,turn_ms=args.turn_ms,start_ms=args.start_ms,
                    platform=platform.platform(),cpu_count=os.cpu_count(),
                    cpu_affinity=sorted(os.sched_getaffinity(0)) if hasattr(os,"sched_getaffinity") else None,
                    candidate_sha256=sha(ca[0]),opponent_sha256=sha(oa[0]),candidate_argv=ca,
                    opponent_argv=oa,candidate_info=args.candidate_info,opponent_info=args.opponent_info,
                    candidate_cwd=str(Path(args.candidate_cwd or ".").resolve()),
                    opponent_cwd=str(Path(args.opponent_cwd or ".").resolve()),
                    unscored_symmetric_warmup=True, candidate_hashclear=args.candidate_hashclear,
                    opponent_hashclear=args.opponent_hashclear,
                    note="A suite score is not a certification of opponent provenance, weights, or strength.")
    with open(args.out,"x",encoding="utf8") as f:
        jsonline(f,manifest)
        for i in range(args.games):
            with open(str(args.out)+f".game{i+1:02d}.jsonl","x",encoding="utf8") as journal:
                jsonline(journal,{"game_id":i+1,"opening":OPENINGS[i//2],"candidate_color":1+i%2})
                g=play(args,i,ca,oa,journal)
                jsonline(journal,{"status":g["status"],"winner":g["winner"],"error":g.get("error")})
            jsonline(f,g)
            print(f"{g['id']}: {g['status']}; winner={g['winner']}",flush=True)
            if g['status']=="incomplete":
                print(g["error"],file=sys.stderr); return 2
    return 0


def validate_game(g, manifest, idx):
    if g.get("type")!="game" or g.get("id") != idx+1 or g.get("pair")!=idx//2+1 or g.get("candidate_color")!=idx%2+1:
        raise ValueError("duplicate/missing/out-of-sequence game, pair, or color")
    opening = list(map(list, OPENINGS[idx//2]))
    if g["opening"]!= opening:
        raise ValueError("opening does not match precommitted pair")
    rule=manifest["rule"]
    board={tuple(pt):i%2+1 for i,pt in enumerate(opening)}
    winner=0
    for stone in g["moves"]:
        if (not isinstance(stone,list) or len(stone)!=3 or
            any(type(n) is not int for n in stone)):
            raise ValueError("malformed move")
        x,y,elapsed = stone
        if winner or not (0<=x<SIZE and 0<=y<SIZE and 0<elapsed<=manifest["turn_ms"]*1000000) or (x,y) in board:
            raise ValueError("illegal, post-terminal, or overtime move")
        color=len(board)%2+1
        board[x,y]=color
        if wins(board,x,y,rule):
            winner=color
    if g["status"]=="incomplete":
        if winner or len(board)==SIZE*SIZE: raise ValueError("incomplete record already terminal")
        return "incomplete"
    if g["winner"]!=winner: raise ValueError("declared winner mismatches move history")
    if g["status"]=="won" and winner:
        return "win" if winner==g["candidate_color"] else "loss"
    if g["status"]=="draw" and len(board)==SIZE*SIZE and not winner:
        return "draw"
    raise ValueError("record lacks a terminal position")


def audit(path):
    with open(path,encoding="utf8") as f: data=[json.loads(l) for l in f]
    if not data: raise ValueError("empty log")
    m=data[0]; games=data[1:]
    if (m.get("schema")!=1 or m.get("type")!="manifest" or m.get("rule") not in RULES
            or m.get("size")!=SIZE or type(m.get("games")) is not int or not 1<=m["games"]<=10
            or type(m.get("turn_ms")) is not int or m["turn_ms"]<=0 or len(games)>m["games"]):
        raise ValueError("invalid manifest or extra games")
    c=Counter(validate_game(g,m,i) for i,g in enumerate(games))
    complete=(len(games)==m["games"]==10 and not c['incomplete'] and m["turn_ms"]==DEFAULT_MS)
    return {"rule":m["rule"],"recorded_games":len(games),"counts":dict(c),
            "ten_game_score":("met" if c["win"]>=9 else "not_met") if complete else "ineligible",
            "opponent_provenance":"not certified by this tool",
            "target_certified":False}


def main():
    p=argparse.ArgumentParser(description=__doc__); sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("run"); a.add_argument("--candidate", required=True); a.add_argument("--opponent", required=True)
    a.add_argument("--rule",choices=RULES,required=True); a.add_argument("--games",type=int,choices=range(1,11),default=10)
    a.add_argument("--turn-ms",type=int,default=DEFAULT_MS); a.add_argument("--start-ms",type=int,default=15000)
    a.add_argument("--out",required=True)
    for side in ("opponent","candidate"):
        a.add_argument("--"+side+"-arg",action="append",default=[])
        a.add_argument("--"+side+"-info",action="append",default=[])
        a.add_argument("--"+side+"-cwd")
        a.add_argument("--"+side+"-hashclear",action="store_true",help="send silent YXHASHCLEAR before RESTART (Rapfi)")
    b=sub.add_parser("audit"); b.add_argument("path")
    args=p.parse_args()
    if args.action=="run" and min(args.turn_ms,args.start_ms)<=0: p.error("time budgets must be positive")
    try:
        if args.action=="run": return run(args)
        print(json.dumps(audit(args.path),indent=2)); return 0
    except (ValueError, OSError, KeyError, TypeError, IndexError) as e:
        print(f"invalid run/log: {e}",file=sys.stderr); return 2

if __name__=="__main__": sys.exit(main())
