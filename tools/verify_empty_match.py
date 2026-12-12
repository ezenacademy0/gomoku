#!/usr/bin/env python3
"""Reconstruct Pro/Long Pro and Swap2 clocks, roles, moves & results. No engine or runner import."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import re

import verify_rapfi as v
from verify_rapfi import require, fields, read, digest, parse

STOCK = "ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468"
COMMON = {**v.V1_CODE, "empty_series.py": "4da55144fb5cc801e161fb41935c3851fef30a1bb8492d366a369501a280b039"}
PRO = dict(schema=5, mode="pro-adapter-diagnostic", opponent="stock-standard-with-external-B3-mask",
           candidate="lab1-native-YX",
           candidate_sha256="6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b",
           code={**COMMON, "rapfi_pro_match.py":
                 "bcfa029a2de0d6c64805c4d331e1624bc02b3b775e34e51c56de428ffaaf6d08"})
SWAP2 = dict(schema=6, mode="swap2-native-diagnostic", opponent="stock-native-swap2",
             candidate="lab1-ranked-swap2",
             candidate_sha256="7d0b1e31848bf2819ad67ac4b921c648d57d25b782cfd071cbfcd68b722260be",
             code={**COMMON, "rapfi_swap2_match.py":
                   "78810812e317a5c4c9844912f71440ccadafb6a29572e017d763ed7821ffe933"})
# Immutable order of the nine proposals: upstream search/opening.cpp at 1387d113.
BOOK = ("6,7 6,4 4,2", "3,3 5,5 6,6", "3,2 5,4 4,5", "5,2 1,5 1,6", "8,5 5,8 6,7",
        "5,5 8,8 7,7", "13,12 13,9 10,12", "11,7 10,6 13,5", "3,7 1,8 0,4")


def validate(m, raw):
    variant = m["variant"]
    require(variant in ("pro", "long-pro", "swap2"), "unknown variant")
    fields(m, rule="standard", size=15, baseline_sha256=STOCK, openings_sha256=digest(raw),
           **(SWAP2 if variant == "swap2" else PRO))
    starts = m["openings"]
    require(type(starts) is list and 1 <= len(starts) <= 5, "bad pair count")
    required = [dict(id=f"{variant}-empty-{k:02d}", moves=[]) for k in range(1, 1+len(starts))]
    require(v.exact(starts, required) and v.exact(parse(raw), dict(
        variant=variant, pairs=len(starts), starts=required)), "must repeat from an empty board")
    require(v.MODEL_VERSIONS.get(m["assets"]["model210901.bin"]) == "0.44.01", "wrong classical model")
    # Only the common machine/clock/asset validator is shared. Never produce a v1 game record.
    common = {k:value for k,value in m.items() if k not in ("variant", "opponent", "candidate")}
    template = dict(rule="standard", size=15, openings=[dict(id="empty", moves=[])])
    payload = json.dumps(template).encode()
    common.update(openings=template["openings"], openings_sha256=digest(payload),
                  schema=1, mode="diagnostic", code=v.V1_CODE)
    v.validate_manifest(common, payload)


def inside(variant, x, y):
    low, high = {"pro": (5, 9), "long-pro": (4, 10)}[variant]
    return low <= x <= high and low <= y <= high


def pro_request(variant, role, moves):
    if not moves:
        return "BEGIN"
    if len(moves) > 2:
        return "TURN %d,%d" % moves[-1]
    rows = ["7,7,2"] if len(moves)==1 else ["7,7,1", "%d,%d,2" % moves[1]]
    if role == "candidate":
        mode = "YXPRO" if variant == "pro" else "YXLONGPRO"
        return "\n".join(["YXBOARD", *rows, "DONE", mode])
    prefix = []
    if len(moves)==2:
        center = [f"{x},{y}" for x in range(15) for y in range(15) if inside(variant,x,y)]
        prefix = ["INFO caution_factor 5", "YXBLOCK", *center, "DONE"]
    return "\n".join([*prefix, "BOARD", *rows, "DONE"])


def boundary(row):
    v.check_messages(row["messages"])
    require(not any(re.search(r"No available opening|load weight from|Load config from|Evaluator set to", msg)
                    for msg in row["messages"]), "unexpected reconfiguration or missing book")
    require(type(row["about_seen"]) is int and type(row["about_sent"]) is int
            and 1 <= row["about_seen"] <= row["about_sent"]
            and re.fullmatch(r"MESSAGE Transposition table full: (?:[0-9]{1,2}\.[0-9]|100\.0)%",
                             row["marker"]), "unconfirmed response boundary")


def rank_state(row, m):
    reply = row["reply"]
    require(reply in BOOK, "unrecognized proposal")
    events = [line for line in row["messages"] if "SWAP2_" in line]
    if row["role"] == "baseline":
        require(not events, "unexpected stock ranking")
        return "stock"
    require(1 <= len(events) <= 10, "missing or excessive ranking events")
    count = len(events)-1
    state = "ranked" if count == 9 else "uniform"
    require(events[-1] == f"MESSAGE SWAP2_PICK {state} {BOOK.index(reply)} {count}",
            "ranking marker does not match actual offer")
    depth = 7 if m["engine_ms"] < 800 else 10 if m["engine_ms"] < 3100 else 14
    for index, line in enumerate(events[:-1]):
        require(re.fullmatch(f"MESSAGE SWAP2_RISK {index} {depth} [0-9]+", line), "bad rank details")
    return state


def negotiated(rest, m, seat, stones, moves):
    proposer = "candidate" if seat == 1 else "baseline"
    responder = "candidate" if seat == 2 else "baseline"
    k = peak = last = 0
    choices = []
    for role in (proposer, responder, proposer):
        count = len(moves)
        require(k+1 < len(rest) and count in (0,3,5), "truncated negotiation")
        log = rest[k+1]
        head = "INFO swap2_policy 1\n" if role == "candidate" else ""
        show = 2 if role == "candidate" and count == 0 else 0
        position = "".join("%d,%d,%d\n" % (*p, 1+(j & 1)) for j,p in enumerate(moves))
        cmd = head + f"INFO show_detail {show}\nSWAP2BOARD\n" + position + "DONE"
        fields(rest[k], t="intent", before=count, role=role, command=cmd)
        fields(log, t="choice", before=count, role=role)
        boundary(log)
        times = [log[x] for x in ("start_ns", "read_ns", "elapsed_ns")]
        require(all(type(t) is int for t in times), "nonintegral negotiation clock")
        start, read_at, elapsed = times
        require(last <= start < read_at and read_at-start == elapsed <= m["turn_ms"]*1_000_000,
                "bad opening clock")
        peak, last = max(peak,elapsed), read_at
        text = log["reply"]
        require(type(text) is str, "bad placement")
        if not count:
            ranking = rank_state(log, m)
        else:
            require(not any("SWAP2_" in msg for msg in log["messages"]), "unexpected offer marker")
        choices.append(text)
        k += 2
        if text == "SWAP":
            require(count > 0, "invalid swap")
            black = role
            break
        coords = text.split(" ")
        require(len(coords) in ({0:{3}, 3:{1,2}, 5:{1}}[count]), "wrong placement count")
        for pair in coords:
            require(re.fullmatch(r"(?:[0-9]|1[0-4]),(?:[0-9]|1[0-4])", pair), "bad placement")
            xy = tuple(map(int, pair.split(",")))
            require(not v.play(stones, xy, 1+len(moves)%2, "standard"), "terminal negotiation")
            moves.append(xy)
        if len(coords) == 1:
            black = "baseline" if role == "candidate" else "candidate"
            break
    else:
        raise ValueError("unresolved seats")
    color_lab = 1 if black == "candidate" else 2
    require(k+2 < len(rest), "missing ownership or reset")
    fields(rest[k], t="ownership", black=black, candidate_color=color_lab, plies=len(moves))
    k += 1
    for role in v.ROLES:
        cmd = ("INFO swap2_policy 0\n" if role=="candidate" else "")
        cmd += "INFO show_detail 0\nINFO rule 1\nYXHASHCLEAR\nRESTART"
        fields(rest[k], t="reset", role=role, command=cmd, reply="OK")
        boundary(rest[k])
        require("MESSAGE Transposition table cleared." in rest[k]["messages"], "hash not cleared")
        k += 1
    return k, last, peak, color_lab, dict(candidate_seat=seat, decisions=choices, proposal=ranking)


def replay(data, m, pin, i, versions):
    require(data.endswith(b"\n"), "torn evidence")
    rows = [parse(line) for line in data[:-1].split(b"\n")]
    seat = 1+(i-1)%2
    variant = m["variant"]
    swap = variant == "swap2"
    label = "candidate_seat" if swap else "candidate_color"
    require(2 <= len(rows) <= 460, "unknown event count")
    fields(rows[0], t="start", game=i, manifest_sha256=pin, opening_id=m["openings"][(i-1)//2]["id"],
           **{label:seat})
    require(len(rows[0])==5, "ambiguous seat or colour")
    end = rows[-1]
    fields(end, t="end")
    require(all(r.get("t") not in ("start","end") for r in rows[1:-1]), "multiple games in one file")
    if end["result"] == "invalid":
        require(type(end["reason"]) is str and end["reason"] and type(end["plies"]) is int
                and 0 <= end["plies"] <= 225, "quarantine record missing a reason")
        return dict(game=i, result="invalid", **{label:seat})
    require(len(rows) >= (21 if swap else 24), "nonterminal game")
    for j, role in enumerate(v.ROLES):
        about = v.setup(rows[j+1], role, m)
        require(versions.setdefault(role,about) == about, "identity changed")
        require(("Gomoku-Lab 1" in about) == (role == "candidate"), "wrong engine identity")
        fields(rows[j-3], t="close", role=role, clean=True, exit=0, stderr_sha256=v.EMPTY_DIGEST)
    rest = rows[3:-3]
    stones, moves, used = {1:set(), 2:set()}, [], set()
    winner, last, peak, k, extra, color_lab = None,0,0,0,{},seat
    if swap:
        k, last, peak, color_lab, extra = negotiated(rest, m, seat, stones, moves)
    while k < len(rest):
        require(k+1 < len(rest) and not winner and len(moves)<225, "incomplete or extra decision")
        ply, color = len(moves)+1, 1+len(moves)%2
        role = "candidate" if color == color_lab else "baseline"
        info = dict(ply=ply, color=color, role=role)
        command = v.next_command(moves, role not in used) if swap else pro_request(variant,role,moves)
        fields(rest[k], t="intent", command=command, **info)
        point = v.check_move(rest[k+1], info, last, m["turn_ms"])
        last = rest[k+1]["read_ns"]
        peak = max(peak, rest[k+1]["elapsed_ns"])
        used.add(role)
        k += 2
        if not swap:
            require(ply != 1 or point == (7,7), "noncentral B1")
            require(ply != 3 or not inside(variant, *point), "B3 inside restricted area")
            if ply == 3 and role == "baseline":
                require(k < len(rest), "missing reset")
                fields(rest[k], t="restore", role="baseline", after_ply=3,
                       command="YXBLOCKRESET\nINFO caution_factor 3")
                boundary(rest[k])
                k += 1
        if v.play(stones, point, color, "standard"):
            winner = color
        moves.append(point)
    require(winner or len(moves)==225, "nonterminal draw")
    result = "win" if winner == color_lab else "loss" if winner else "draw"
    fields(end, plies=len(moves), reason="five" if winner else "full", result=result)
    return dict(game=i, candidate_color=color_lab, opening=moves[:3], result=result, plies=len(moves),
                peak_turn_ns=peak, **extra)


def audit(folder, pre, post, **paths):
    require(not folder.is_symlink() and folder.is_dir(), "unsafe evidence root")
    manifest, summary = read(folder/"manifest.json"), read(folder/"summary.json")
    require(digest(manifest)==pre and digest(summary)==post, "evidence does not match independent pins")
    m, s = parse(manifest), parse(summary)
    validate(m, read(folder/"openings.json"))
    checked = v.verify_inputs(m, **paths)
    planned = 2*len(m["openings"])
    fields(s, manifest_sha256=pre, mode=m["mode"], variant=m["variant"], native_stock=(m["variant"]=="swap2"),
           qualification=False, planned=planned)
    require(set(s) == {"manifest_sha256","files","wins","losses","draws","invalid","planned",
                       "completed","state","mode","variant","native_stock","qualification"},
            "unrecognized result labels")
    files = s["files"]
    require(type(files) is dict and 1 <= len(files) <= planned, "file count")
    receipt = read(folder/".lock")
    require(receipt.endswith(b"\n"), "torn ledger")
    ledger = [parse(line) for line in receipt[:-1].split(b"\n")]
    require(len(ledger)==len(files) and set(files)=={p.name for p in folder.glob("game-*")},
            "game inventory mismatch")
    versions, games = {}, []
    for i, row in enumerate(ledger, 1):
        name = f"game-{i:03d}.jsonl"
        blob = read(folder/name, 64 << 20)
        require(files[name] == digest(blob), "changed game")
        fields(row, file=name, manifest_sha256=pre, sha256=files[name])
        game = replay(blob, m, pre, i, versions)
        require(game["result"] != "invalid" or i==len(ledger), "game after quarantine")
        games.append(game)
    counts = Counter(g["result"] for g in games)
    done = len(games) - counts["invalid"]
    fields(s, wins=counts["win"], losses=counts["loss"], draws=counts["draw"],
           completed=done, invalid=counts["invalid"], state="invalid" if counts["invalid"] else "complete")
    require(done==planned or counts["invalid"], "partial series")
    unique = len({v.board_key(g["opening"]) for g in games if "opening" in g})
    valid = [g for g in games if g["result"] != "invalid"]
    black = sum(g["candidate_color"] == 1 for g in valid)
    return dict(audit="consistent", candidate_black=black, candidate_white=len(valid)-black,
                mode=m["mode"], variant=m["variant"], manifest_sha256=pre,
                summary_sha256=post, native_stock=(m["variant"]=="swap2"), qualification=False,
                execution_attested=False, checked_inputs=checked, games=games,
                wins=s["wins"], losses=s["losses"], draws=s["draws"], invalid=s["invalid"],
                completed=done, planned=planned, distinct_three_stone_shapes=unique)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("--manifest-sha256", required=True)
    p.add_argument("--summary-sha256", required=True)
    for flag in ("baseline","candidate","assets","code"):
        p.add_argument("--"+flag, type=Path)
    a = p.parse_args()
    try:
        print(json.dumps(audit(a.folder, a.manifest_sha256,a.summary_sha256, baseline=a.baseline,
                               candidate=a.candidate, assets=a.assets, code=a.code), indent=2))
    except (OSError, KeyError, TypeError, ValueError, IndexError) as exc:
        p.error(str(exc))
