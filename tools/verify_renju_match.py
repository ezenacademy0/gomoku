#!/usr/bin/env python3
"""Replay schema-3 ordinary Renju records offline. Never grants RIF acceptance."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import audit_renju_screen as r1
import renju_trace as trace
import verify_rapfi as v
from audit_renju_screen import canonical, shape
from verify_rapfi import require

DIAG, STUDY = "renju-moves-diagnostic","renju-moves-20s"
CODE = {**v.V1_CODE,
        "verify_rapfi.py":"f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710",
        "screen_renju.py":"abccf076faf6b93cd31829add010ff26b471c283ecbe064784be2b23fdd7d8a7",
        "rapfi_renju_match.py":"8f1b634c4f2a10c5c04d139d9af55ffb9f07fbf7e6771ff8ef5360b7d3c19ddc"}
SEMANTICS = dict(version="renju-ordinary-v1",passes=False,negotiations=False,
                 forbidden="quarantine",black="exact-five-before-fouls",
                 white="five-or-more",draw="full-board")


def pinned(value, expected, name):
    if expected is not None:
        require(v.is_sha(expected) and value==expected,"wrong "+name+" pin")


def check_manifest(m, raw):
    v.fields(m,schema=3,rule="renju",size=15,semantics=SEMANTICS,code=CODE,
             baseline_sha256=r1.STOCK,assets=r1.DEV_ASSETS)
    require(m["mode"] in (DIAG,STUDY) and m["candidate_sha256"]!=r1.STOCK,"wrong mode/selfplay")
    require(all(map(v.is_sha,CODE.values())),"runner pins not frozen")
    for mod in (v,trace.span):
        p = Path(mod.__file__)
        require(v.digest(v.read(p))==CODE[p.name],"local adjudicator changed")
    # Project the common v1 fields for transport and input validation only.
    # Never use that schema to score a Renju series as an acceptance match.
    common = dict(m,mode="diagnostic",schema=1,code=v.V1_CODE)
    del common["semantics"],common["screen"]
    v.validate_manifest(common,raw)
    shape(v.parse(raw),"rule size openings")
    for e in m["openings"]:
        shape(e,"id moves")
        trace.Position(e["moves"])
    if m["mode"]==STUDY:
        require(len(m["openings"])==5 and m["turn_ms"]==20_000 and 0<=m["margin_ms"]<=500,
                "R1 requires five pairs, 20s wall and at most 500ms margin")
        require(type(m["screen"]) is dict,"missing screen evidence")
    else:
        require(m["screen"] is None,"diagnostic cannot claim R1")


def judge_rows(data,m,mhash,number,versions):
    require(data.endswith(b"\n"),"truncated game")
    rows = [canonical(raw) for raw in data.splitlines(keepends=True)]
    require(3<=len(rows)<=682,"bad event count")
    opening = m["openings"][(number-1)//2]
    col = 1+(number-1)%2
    require(v.exact(rows[0],dict(t="start",game=number,manifest_sha256=mhash,
                   opening_id=opening["id"],candidate_color=col)), "incorrect start receipt")
    state = trace.Position(opening["moves"])
    expected = dict(t="opening",plies=len(state.history),position_sha256=state.digest())
    require(v.exact(rows[1],expected),"missing/wrong opening receipt")
    result = rows[-1]["result"]
    require(rows[-1]["t"]=="end" and result in ("win","loss","draw","invalid"),"bad end")
    require(all(row["t"] in ("ready","intent","move","referee","close") for row in rows[2:-1]),
            "unexpected event")
    invalid = result=="invalid"
    if not invalid:
        require(10<=len(rows)<=679,"wrong completed event count")
        for ready in rows[2:4]:
            require(any(line.startswith("MESSAGE mix9svq nnue: weight loaded in ")
                        for line in ready["messages"]),"missing Renju network completion")
    # v1 fields are byte-stable; remove precisely the v3 additions AFTER
    # recomputing every referee row. Never alter source files or digests.
    core,paired = [rows[0]],0
    pending = None
    for row in rows[2:-1]:
        if row["t"]=="referee":
            require(pending is not None,"referee without a preceding move")
            expected = state.place(pending["xy"])
            require(v.exact(expected,row),"referee trace mismatch")
            require(expected["accepted"] or invalid,"quarantined move treated as valid")
            pending = None
            paired += 1
        else:
            if pending is not None:
                require(invalid and row["t"]=="close","unpaired move")
                pending = None
            if row["t"]=="move":
                require(core[-1].get("t")=="intent","move without intent")
                require(state.terminal is None,"extra move after terminal state")
                ply = len(state.history)+1
                color = 1+(ply-1)%2
                role = "candidate" if color==col else "baseline"
                v.fields(row,role=role,ply=ply,color=color)
                pending = row
            core.append(row)
    require(invalid or (pending is None and paired and state.terminal in
                         ("black-five","white-five-or-more","full")),"incomplete adjudication")
    v.fields(rows[-1],plies=len(state.history))
    core.append(rows[-1])
    summary = v.replay(b"".join(map(trace.packed,core)),m,mhash,number,versions)
    summary.update(referee_rows=paired,terminal=state.terminal,
                   valid_game_replayed=not invalid,position_sha256=state.digest())
    return summary


def audit(directory,manifest_sha256=None,summary_sha256=None,openings_sha256=None,
          screen_registration_sha256=None,screen_receipt_sha256=None,screen_dir=None,**paths):
    root = Path(directory)
    require(root.is_dir() and not root.is_symlink(),"bad match folder")
    raw = v.read(root/"manifest.json")
    summary_raw = v.read(root/"summary.json")
    openings = v.read(root/"openings.json",1<<20)
    mh,sh = v.digest(raw),v.digest(summary_raw)
    pinned(mh,manifest_sha256,"manifest")
    pinned(sh,summary_sha256,"summary")
    pinned(v.digest(openings),openings_sha256,"openings")
    m,s = canonical(raw),canonical(summary_raw)
    check_manifest(m,openings)
    checked = v.verify_inputs(m,**paths)
    study = m["mode"]==STUDY
    require({p.name for p in root.glob("screen-*")} ==
            ({"screen-registration.json","screen-receipt.json"} if study else set()),
            "unexpected screen sidecar inventory")
    full_screen = False
    if study:
        reg,receipt = r1.sidecars(root,m)
        pinned(m["screen"]["registration_sha256"],screen_registration_sha256,"registration")
        pinned(m["screen"]["receipt_sha256"],screen_receipt_sha256,"screen receipt")
        if screen_dir is not None:
            full_screen = r1.audit_screen(screen_dir,m,reg,receipt,openings)
    else:
        require(screen_dir is None and screen_registration_sha256 is None
                and screen_receipt_sha256 is None and
                not any((root/filename).exists() for filename in
                        ("screen-registration.json","screen-receipt.json")),
                "screen evidence on diagnostic")
    shape(s,"manifest_sha256 schema mode files planned completed wins losses draws invalid state")
    planned = len(m["openings"])*2
    v.fields(s,schema=3,mode=m["mode"],planned=planned,manifest_sha256=mh)
    files = s["files"]
    require(type(files) is dict and 1<=len(files)<=planned,"wrong game count")
    names = [f"game-{i:03d}.jsonl" for i in range(1,len(files)+1)]
    require(set(names)==set(files)=={p.name for p in root.iterdir() if p.name.startswith("game-")},
            "non-contiguous or extra journals")
    ledger = v.read(root/".lock").splitlines(keepends=True)
    require(len(ledger)==len(names),"wrong receipt count")
    results,identities = [],{}
    for n,name in enumerate(names,1):
        data = r1.checked(root/name,files[name],64<<20)
        row = dict(manifest_sha256=mh,file=name,sha256=files[name])
        require(ledger[n-1]==trace.packed(row),"receipt mismatch")
        item = judge_rows(data,m,mh,n,identities)
        require(item["result"]!="invalid" or n==len(names),"retry after invalid")
        results.append(item)
    points = Counter(row["result"] for row in results)
    colors = Counter(row["candidate_color"] for row in results if row["result"]!="invalid")
    completed = sum(colors.values())
    invalid = points["invalid"]
    v.fields(s,completed=completed,wins=points["win"],losses=points["loss"],
             draws=points["draw"],invalid=invalid,state="invalid" if invalid else "complete")
    require(invalid or completed==planned,"partial series")
    pins = all(h is not None for h in
               (manifest_sha256,summary_sha256,openings_sha256,screen_registration_sha256,
                screen_receipt_sha256))
    # Counts describe what is archived. A result qualifies only with a fully
    # reconstructed, externally anchored R1 screen. Not a tournament result.
    met = (study and pins and full_screen and not invalid and completed==10 and
           colors[1]==colors[2]==5 and points["win"]>=9)
    return dict(audit="consistent",schema=3,rule="renju",mode=m["mode"],
                scope="center-first-ordinary-placements-only",negotiated_opening=False,
                pass_supported=False,rif_acceptance=False,execution_provenance_verified=False,
                manifest_sha256=mh,summary_sha256=sh,openings_sha256=v.digest(openings),
                baseline_sha256=m["baseline_sha256"],candidate_sha256=m["candidate_sha256"],
                checked_inputs=checked,versions=identities,screen=m["screen"],
                external_pins_matched=pins,stock_screen_replayed=full_screen,
                planned=planned,completed=completed,invalid=invalid,unstarted=planned-len(names),
                black=colors[1],white=colors[2],wins=points["win"],draws=points["draw"],
                losses=points["loss"],pairs=v.paired_results(results),games=results,
                pinned_move_only_threshold_met=met)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("directory",type=Path)
    for label in ("manifest","summary","openings","screen-registration","screen-receipt"):
        ap.add_argument("--"+label+"-sha256")
    for label in ("baseline","candidate","assets","code","screen-dir"):
        ap.add_argument("--"+label,type=Path)
    try:
        result = audit(**vars(ap.parse_args()))
    except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError,OverflowError,RecursionError,StopIteration) as e:
        print(f"REJECTED: {e}",file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
