#!/usr/bin/env python3
"""D1 post-close match replay and private staging. No engine, selector or network."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re

import verify_rapfi as v
from verify_rapfi import fields, require

ID = "lab2-standard-d1-3s"
GAMES = Path("benchmarks")/ID
SCREEN = Path("analysis/lab2-d1/closed-v1")
TOOLS = Path(v.__file__).resolve().parent
REG = "9e05e049c772be1e61d0543bc1575bb3597d24361c49d99ff52eb94d4ff4a994"
JOURNAL = "5a616b9b92f58ce28479017df7accea415d2996590409fc1b64ca7235d3eca24"
SPLIT = "b3d1179e51ef5de74e6e477bb0d44ffa6f974808f317dfb1e11a715a09927cab"
RECEIPT = "9a7e869d8e6cb10e1d23bbd31c64129d6ee38c0a7338ccca9107209552e5e5dd"
PRE = "a46d315d2d3ff1cc6dd49a59e1201cb1d5389884305885c910b3bd803bf7e400"
DEV = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
RC1 = "f2ac731523b96654130ed7dc21880b2b179802c244c8535568f380d139404bcd"
TREE = "a48e99d8de28587bf5c6bc3659156d6e34fa8aeb"
WIRE = "f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710"
SCREEN_FILES = {"registration.json":REG, "stock.jsonl":JOURNAL,
                "openings.json":SPLIT, "receipt.json":RECEIPT}
WLD = ("win","loss","draw")
LABELS = {"candidate_advantage":"RC1 우세", "baseline_advantage":"원본 우세",
          "black_sweeps":"흑 두 번 승", "white_sweeps":"백 두 번 승", "both_drawn":"두 판 무승부"}


def pack(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def pinned(path,h):
    data = v.read(path,64 << 20)
    require(hashlib.sha256(data).hexdigest()==h, "wrong external seal: "+path.name)
    return data


def pair_label(a,b):
    if a==b=="draw":
        return "both_drawn"
    if {a,b}=={"win","loss"}:
        return "black_sweeps" if a=="win" else "white_sweeps"
    return "candidate_advantage" if "win" in (a,b) else "baseline_advantage"


def aggregate(report,post):
    fields(report,audit="consistent",mode="diagnostic",rule="standard",manifest_sha256=PRE,
           summary_sha256=post,openings_sha256=SPLIT,baseline_sha256=DEV,candidate_sha256=RC1,
           checked_inputs=["code"],external_pins_matched=True,execution_provenance_verified=False,
           planned=8,completed=8,unstarted=0,invalid=0,black=4,white=4,
           recorded_threshold_met=False,pinned_threshold_met=False)
    versions = report["versions"]
    require(' Gomoku-Lab 2 RC1"' in versions["candidate"] and
            "Gomoku-Lab" not in versions["baseline"], "wrong RC1 or stock identity")
    games = report["games"]
    require(type(games) is list and len(games)==8,"need eight verified games")
    counts, pairs = Counter(), []
    for i,g in enumerate(games):
        fields(g,game=i+1,candidate_color=1+i%2,opening_id=f"d1-{1+i//2:02d}")
        require(g["result"] in WLD and type(g["plies"]) is int and 10<g["plies"]<=225
                and (g["result"]!="draw" or g["plies"]==225)
                and type(g["peak_turn_ns"]) is int and 0<g["peak_turn_ns"]<=3_000_000_000,
                "unfinished or inconsistent D1 game")
        if i%2:
            first = games[i-1]
            verdict = pair_label(first["result"],g["result"])
            counts[verdict] += 1
            pairs.append(dict(id=g["opening_id"],black=first["result"],white=g["result"],
                              plies=[first["plies"],g["plies"]],verdict=verdict))
    def tally(subset):
        records = Counter(g["result"] for g in subset)
        return [records[key] for key in WLD]
    b,w = tally(games[::2]),tally(games[1::2])
    wins,losses,draws = [x+y for x,y in zip(b,w)]
    sweeps = {k:counts[k] for k in LABELS}
    fields(report,wins=wins,losses=losses,draws=draws,pairs=sweeps)
    return dict(id=ID,rule="standard",category="diagnostic",status="verified",qualified=False,
                pooled=False,execution_attested=False,stock_journal_pins_checked=True,
                selector_replayed_by_this_tool=False,baseline_sha256=DEV,candidate_sha256=RC1,
                registration_sha256=REG,screen_receipt_sha256=RECEIPT,journal_sha256=JOURNAL,
                manifest_sha256=PRE,openings_sha256=SPLIT,summary_sha256=post,
                completed=8,invalid=0,turn_ms=3000,engine_ms=2800,threads=2,hash_kib=131072,
                candidate_record=[wins,losses,draws],candidate_black=b,candidate_white=w,
                sweeps=sweeps,opening_pairs=pairs,max_elapsed_ns=max(g["peak_turn_ns"] for g in games))


def replay(run,screen,post):
    # Require the externally recorded final receipt and a complete run BEFORE
    # reading the sealed screen. A quarantined or partial series has no row.
    require(v.is_sha(post) and post not in (PRE,REG,JOURNAL,SPLIT,RECEIPT), "external POST required")
    require(run.is_dir() and not run.is_symlink(), "bad match folder")
    summary = pinned(run/"summary.json",post)
    s = v.parse(summary)
    fields(s,state="complete",planned=8,completed=8,invalid=0,manifest_sha256=PRE)
    manifest = pinned(run/"manifest.json",PRE)
    m = v.parse(manifest)
    fields(m,schema=1,mode="diagnostic",rule="standard",strength=100,size=15,pondering=False,
           baseline_sha256=DEV,candidate_sha256=RC1,threads=2,cpus=[0,1],hash_kib=131072,
           turn_ms=3000,margin_ms=200,engine_ms=2800,openings_sha256=SPLIT)
    pinned(Path(v.__file__),WIRE)
    report = aggregate(v.audit(run,PRE,post,SPLIT,code=TOOLS),post)
    blobs = {GAMES/"summary.json":summary, GAMES/"manifest.json":manifest,
             GAMES/"openings.json":pinned(run/"openings.json",SPLIT)}
    ledger = []
    for i in range(1,9):
        name = f"game-{i:03d}.jsonl"
        h = s["files"][name]
        blobs[GAMES/name] = pinned(run/name,h)
        ledger.append(pack(dict(file=name,manifest_sha256=PRE,sha256=h)))
    lock = v.read(run/".lock")
    require(lock==b"".join(ledger),"changed or noncanonical eight-game ledger")
    blobs[GAMES/".lock"] = lock
    require(screen.is_dir() and not screen.is_symlink(), "bad selector folder")
    for name,h in SCREEN_FILES.items():
        blobs[SCREEN/name] = pinned(screen/name,h)
    reg = v.parse(blobs[SCREEN/"registration.json"])
    fields(reg,format="lab2-d1-v1",candidate_tree=TREE,qualification=False)
    fields(m,**reg["match"])
    fields(v.parse(blobs[SCREEN/"receipt.json"]),state="complete",registration=REG,
           journal_sha256=JOURNAL,split_sha256=SPLIT)
    for name,h in reg["modules"].items():
        pinned(TOOLS/name,h)
    pinned(TOOLS/"lab2_d1.py",reg["selector"])
    pinned(TOOLS.parent/"docs/lab2-d1.md",reg["protocol"])
    seed = v.read(screen/"seed.hex",65)
    require(re.fullmatch(rb"[0-9a-f]{64}\n",seed) and
            hashlib.sha256(bytes.fromhex(seed.decode())).hexdigest()==reg["seed_sha256"],
            "wrong D1 seed transport")
    blobs[SCREEN/"seed.hex"] = seed
    return report,blobs


def markdown(r):
    def score(k):
        return "·".join(map(str,r[k]))
    labels = dict(win="승",loss="패",draw="무")
    lines = ["# Lab 2 RC1 · 표준룰 D1 단축 진단","",
             f"RC1 기준 **승·패·무 {score('candidate_record')}**. 흑 {score('candidate_black')}, "
             f"백 {score('candidate_white')}. 무효 0판.",
             "개발판 원본과 15×15 표준룰에서 네 국면의 색을 바꿔 총 8판을 두었습니다. "
             "강도 100, CPU 0·1, 2스레드, 해시 128 MiB, 한 수 외부 3초·내부 2.8초입니다.",
             "", "| 국면 | RC1 흑 · 총수 | RC1 백 · 총수 | 쌍 결과 |", "|---|---:|---:|---|"]
    for p in r["opening_pairs"]:
        lines.append(f"| {p['id']} | {labels[p['black']]} {p['plies'][0]} | "
                     f"{labels[p['white']]} {p['plies'][1]} | {LABELS[p['verdict']]} |")
    lines += ["", " · ".join(f"{LABELS[k]} {n}쌍" for k,n in r["sweeps"].items())+".",
              "", "총수에는 시작 배치도 포함합니다. 쌍 우세는 해당 두 판에서 더 많이 이겼다는 "
              "뜻입니다. 원본이 선별한 작은 표본입니다. 20초 본 비교, 9승 기준, 기력 배수와 "
              "별개이며 A·B·F1·R1 또는 타 빌드와 합산하지 않습니다.",
              "", "[사전 규약](../../../docs/lab2-d1.md) · "
              f"[원본 기록](../../../benchmarks/{ID}) · [집계 JSON](audit.json)",
              "", "## SHA-256 및 검산", "",
              "아래 값은 사전 고정한 자료와 별도로 보관한 마지막 영수증을 대조한 결과입니다. "
              "기록의 일관성을 검사하며 실행 환경 자체를 공증하지 않습니다. 이 도구는 선별 자료의 "
              "해시만 검사합니다. 원본 선별 과정의 재생은 별도 절차입니다.", ""]
    for k in ("registration","journal","screen_receipt","openings","manifest","summary"):
        lines.append(f"- {k}: `{r[k+'_sha256']}`")
    lines += ["", "저장소 루트에서 외부에 고정한 POST를 사용합니다.", "", "```sh",
              "sha256sum -c analysis/lab2-d1/closed-v1/SHA256SUMS",
              'python3 -B tools/close_lab2_d1.py --check-root . --post "$POST"',
              "```",""]
    return "\n".join(lines).encode()


def archive(run,screen,post):
    r,blobs = replay(run,screen,post)
    blobs[SCREEN/"audit.json"] = pack(r)
    blobs[SCREEN/"README.md"] = markdown(r)
    blobs[SCREEN/"SHA256SUMS"] = "".join(
        f"{hashlib.sha256(data).hexdigest()}  {p.as_posix()}\n"
        for p,data in sorted(blobs.items(),key=lambda item:item[0].as_posix())).encode()
    return r,blobs


def check(root,post):
    r,blobs = archive(root/GAMES,root/SCREEN,post)
    for folder in (GAMES,SCREEN):
        require({p.name for p in (root/folder).iterdir()} ==
                {p.name for p in blobs if p.parent==folder},"unregistered or missing archive files")
    for p,data in blobs.items():
        require(v.read(root/p,64 << 20)==data, "nonreproducible file: "+p.name)
    return r


def stage(dest,run,screen,post):
    require(not dest.exists() and not dest.is_symlink() and
            not any(dest.resolve().is_relative_to(p.resolve()) for p in (run,screen)),
            "use a new destination outside source evidence")
    report,blobs = archive(run,screen,post)
    dest.mkdir(mode=0o700)
    for p,data in blobs.items():
        out = dest/p
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open("xb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
    require(v.exact(check(dest,post),report),"staged replay changed")
    return report


def row(series,root):
    require((series.path,series.kind,series.rule,series.pre,series.split)==
            (ID,"diagnostic","standard",PRE,SPLIT),"wrong D1 row")
    r = check(root,series.post)
    keys = ("id","rule","category","manifest_sha256","openings_sha256","summary_sha256",
            "qualified","status","turn_ms","completed","invalid","candidate_record",
            "candidate_black","candidate_white","sweeps","max_elapsed_ns")
    return dict(label=series.label,**{k:r[k] for k in keys})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--post",required=True,help="reviewed external final summary SHA-256")
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check-root",type=Path)
    mode.add_argument("--new-stage",type=Path)
    p.add_argument("--source-match",type=Path)
    p.add_argument("--source-screen",type=Path)
    p.add_argument("--confirm-closed-and-releasable",action="store_true")
    a = p.parse_args()
    try:
        if a.check_root:
            require(not (a.source_match or a.source_screen or a.confirm_closed_and_releasable),
                    "offline check takes no private inputs")
            report = check(a.check_root,a.post)
        else:
            require(a.source_match and a.source_screen and a.confirm_closed_and_releasable,
                    "release approval and both source paths required")
            report = stage(a.new_stage,a.source_match,a.source_screen,a.post)
    except (ValueError,OSError,TypeError,KeyError,IndexError,OverflowError) as exc:
        p.error(str(exc))
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=="__main__":
    main()
