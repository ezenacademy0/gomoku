#!/usr/bin/env python3
"""Replay a center-first 15x15 placement trace, without relying on Rapfi.

Input: exactly {"rule":"renju","size":15,"moves":[[x,y], ...]}, Black first.
No negotiated opening, pass, swap or result claims. This never scores a match.
References: https://www.renju.net/rifrules/ sections 3, 4, 5, 9.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

import renju_referee as span
import verify_rapfi as windows


# A padded flat string lets a diagonal, horizontal or vertical be classified
# with exactly the same recognizer. '#' outside the board is NOT a blank.
WIDTH = 25
ORIGIN = 5*WIDTH+5
EMPTY = ("#"*WIDTH*5 + ("#"*5+"."*15+"#"*5)*15 + "#"*WIDTH*5)
AXIS = (1, WIDTH, WIDTH+1, WIDTH-1)
# Look ahead to keep overlapping patterns, including multiple fours on one line.
FOUR = re.compile(r"(?=[^B]([B.]{5})[^B])")
THREE = re.compile(r"(?=[^B]\.([B.]{4})\.[^B])")
SPANS = {"overline":"illegal", "double_three":"illegal", "double_four":"illegal",
         "occupied":"illegal", "win":"win", "legal":"play"}


def packed(obj):
    return (json.dumps(obj, sort_keys=True, separators=(",",":"))+"\n").encode("ascii")


def index(p):
    x,y = p
    return ORIGIN + y*WIDTH + x


def put(board, cell, stone):
    return board[:cell]+stone+board[cell+1:]


def lines(board, cell):
    for stride in AXIS:
        yield stride, "".join(board[cell+i*stride] for i in range(-5,6))


def lengths(board, cell, stone):
    # Five visible spaces on each side suffice to distinguish 5 from >5.
    return [1+len(row[:5])-len(row[:5].rstrip(stone))
            +len(row[6:])-len(row[6:].lstrip(stone)) for _,row in lines(board,cell)]


def patterns(expr, row, stride):
    for m in expr.finditer(row):
        a,b = m.span(1)
        if a <= 5 < b and m[1].count(".")==1:
            support = tuple((k-5)*stride for k in range(a,b) if row[k]=="B")
            yield support, (row.index(".",a,b)-5)*stride


def independent(board, cell, color):
    """Third arbiter: text recognizers, not host span / set-window logic."""
    if board[cell] != ".":
        return "occupied"
    if color==2:
        after = put(board,cell,"W")
        return "win" if max(lengths(after,cell,"W"))>=5 else "legal"

    @lru_cache(maxsize=4096)
    def follow(before, z):
        after = put(before,z,"B")
        runs = lengths(after,z,"B")
        if 5 in runs:
            return "win"  # even when a different line is longer
        if max(runs)>5:
            return "overline"
        supports, choices = set(),defaultdict(set)
        for stride,row in lines(after,z):
            for group,_ in patterns(FOUR,row,stride):
                supports.add(group)
            if len(supports)>=2:
                return "double_four"
            for group,q in patterns(THREE,row,stride):
                choices[group].add(z+q)
        if len(choices)>=2:
            real = 0
            for options in choices.values():
                # A winning extension is not an extension to a straight four.
                # Recheck *all* crossing lines, including nested double threes.
                if any(follow(after,q)=="legal" for q in options):
                    real += 1
                if real>=2:
                    return "double_three"
        return "legal"
    return follow(board,cell)


def padded(black,white):
    cells = list(EMPTY)
    for stones,token in ((black,"B"),(white,"W")):
        for p in stones:
            windows.require(p in windows.CELLS and cells[index(p)]==".","invalid stones")
            cells[index(p)] = token
    return "".join(cells)


def agree(stones, p, color):
    """Never break a three-way disagreement by majority vote."""
    black, white = stones[1],stones[2]
    board = padded(black,white)
    third = independent(board,index(p),color)
    grid = [[1 if (x,y) in black else 2 if (x,y) in white else 0 for x in range(15)]
            for y in range(15)]
    first = span.classify(grid,*p,color)
    if p in black or p in white:
        second = "illegal"
    elif color==1:
        second = windows.black_renju(black,white,p)
    else:
        second = "win" if windows.play({1:set(black),2:set(white)},p,color,"renju") else "play"
    windows.require(first==third and SPANS[first]==second,"Renju adjudicator disagreement")
    return first,second


class Position:
    def __init__(self, moves):
        self.stones = {1:set(),2:set()}
        self.history = []
        self.terminal = None
        windows.require(type(moves) is list and 1<=len(moves)<225,"opening size")
        for raw in moves:
            row = self.place(raw)
            windows.require(row["span"]=="legal","illegal or terminal opening")

    def digest(self):
        return sha256(packed(self.history)).hexdigest()

    def place(self, raw):
        windows.require(self.terminal is None,"play after terminal placement")
        p = windows.point(raw)
        ply = len(self.history)+1
        color = 1+(ply-1)%2
        windows.require(ply!=1 or p==(7,7),"first move must be Black at center")
        a,b = agree(self.stones,p,color)
        accepted = a in ("legal","win")
        if accepted:
            self.stones[color].add(p)
            self.history.append(p)
            if a=="win":
                self.terminal = "black-five" if color==1 else "white-five-or-more"
            elif ply==225:
                self.terminal = "full"
        else:
            self.terminal = "quarantine"
        return dict(t="referee",ply=ply,color=color,xy=list(p),span=a,windows=b,
                    accepted=accepted,position_sha256=self.digest())


def review(raw):
    obj = windows.parse(raw)
    windows.fields(obj,rule="renju",size=15)
    windows.require(set(obj)=={"rule","size","moves"} and type(obj["moves"]) is list
                    and 1<=len(obj["moves"])<=225,"expected a plain placement sequence")
    state = Position(obj["moves"][:1])
    for move in obj["moves"][1:]:
        row = state.place(move)
        windows.require(row["accepted"],"quarantine ply %d: %s"%(row["ply"],row["span"]))
    return dict(scope="ordinary-renju-placements-only", plies=len(state.history),
                position_sha256=state.digest(),trace_sha256=sha256(raw).hexdigest(),
                terminal=state.terminal,adjudicators=["span","window","padded-line"],
                match_score=False)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("trace",type=Path)
    args = ap.parse_args()
    try:
        print(json.dumps(review(windows.read(args.trace,1<<20)),indent=2))
    except (OSError,ValueError,TypeError,KeyError,IndexError,RecursionError,OverflowError) as e:
        print(f"REJECTED: {e}",file=sys.stderr)
        return 2
    return 0


if __name__=="__main__":
    raise SystemExit(main())
