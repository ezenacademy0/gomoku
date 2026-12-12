#!/usr/bin/env python3
"""Replay the original R1 screen directly; read-only, no match, no engine.

Set PYTHONPATH to the repository's tools directory. Output is aggregate only.
All digests below are fixed to this one screen, not a generic selector.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import argparse
import json

import verify_renju_match as match
import verify_rapfi as v
import audit_renju_screen as r1

COMMIT = "73e810b91979c5a677824cd8d5b38423bb7c454f"
REG = "a9012c5e63cfc3704f79d93da3d676532d6bbc7a230c051dd04f4bd82644126f"
SPLIT = "7c3cdbfc5e4bcee6f69da1de466dbd9e097ecc767e4f89ef936d54b16966142e"
JOURNAL = "5320c57bc06e14c3e4fb4d10fbfa335d4f0e9d3b046c04ac577ad9644fa93bd9"
RECEIPT = "0526319a20df6f2e8e6390ae95d12396e3c64127808fafa19925e8e471287abd"
VERIFIERS = {"renju_trace.py":"92f79598921ff0e56797f07c33ce2064574554ffd0256f04d5ccd8c126367210",
             "verify_renju_match.py":"cc035c90d0984a0a4b47afdff267693537317f4df16b5bae7c25112290ce971a",
             "audit_renju_screen.py":"3513e1996d982f82107326631ad68356b2bf036e32af0aef35282d58e9a1acd7"}

def audit(folder):
    directory = Path(match.__file__).parent
    for name,h in {**match.CODE,**VERIFIERS}.items():
        r1.checked(directory/name,h)
    opening_raw = r1.checked(folder/"openings.json",SPLIT)
    raw = r1.canonical(opening_raw)
    r1.shape(raw,"size rule openings")
    v.fields(raw,size=15,rule="renju")
    rh = r1.checked(folder/"registration.json",REG)
    result = r1.checked(folder/"receipt.json",RECEIPT)
    # The sidecar verifier requires two metadata names. Temporarily stage those
    # bytes only, not a fabricated match manifest, game, candidate or result.
    binding = dict(screen=dict(registration_sha256=REG,receipt_sha256=RECEIPT),
                   code=match.CODE,openings_sha256=SPLIT,openings=raw["openings"])
    with TemporaryDirectory() as tmp:
        d = Path(tmp)
        (d/"screen-registration.json").write_bytes(rh)
        (d/"screen-receipt.json").write_bytes(result)
        reg,receipt = r1.sidecars(d,binding)
    v.fields(receipt,journal_sha256=JOURNAL)
    blocked = r1.exclude(r1.checked(folder/"blocked.json",reg["blocked_sha256"]))
    extra = r1.exclude(r1.checked(folder/"additional.json",reg["additional_sha256"]))
    v.require(len(blocked)==1948 and len(extra)==413 and not blocked&extra,"wrong exclusions")
    v.require(r1.audit_screen(folder,binding,reg,receipt,opening_raw),"screen mismatch")
    rawjournal = r1.checked(folder/"stock.jsonl",JOURNAL,128<<20)
    messages = rawjournal.splitlines(keepends=True)
    # Independent end-state accounting in addition to the full replay:
    # raw trial order, qualifying counts and first feasible five by strata.
    all_rows = [r1.canonical(row) for row in messages[2::2]]
    classes = Counter()
    qualified = []
    first = {}
    for n,row in enumerate(all_rows,1):
        k = r1.canonical(messages[2*n-1])["k"]
        reason,depths = r1.gate(row["decision"]["messages"])
        classes[reason] += 1
        if reason=="eligible":
            qualified.append(n)
            first.setdefault((r1.LENGTHS[k%6]%2,depths[2]>0),n)
    chosen = set(first.values())
    chosen.add(next(i for i in qualified if i not in chosen))
    v.require(len(chosen)==5 and sorted(chosen)==[a["trial"] for a in receipt["chosen"]]
              and max(chosen)==len(all_rows)==receipt["trials"] and
              all(classes[k]==n for k,n in receipt["counts"].items()),"count or stopping mismatch")
    strata = []
    for item in receipt["chosen"]:
        black_turn = r1.LENGTHS[item["k"]%6]%2==0
        value = item["depths"][2]
        strata.append((black_turn,(value>0)==black_turn,abs(value)))
    v.require(len({pair[:2] for pair in strata})==4,"strata missing")
    return dict(scope="renju-r1-stock-only",registration_commit=COMMIT,registration_sha256=REG,
                receipt_sha256=RECEIPT,openings_sha256=SPLIT,journal_sha256=JOURNAL,
                verifier_sha256=VERIFIERS,stock_sha256=reg["stock_sha256"],cpus=reg["profile"]["cpus"],
                counts=receipt["counts"],trials=len(all_rows),selected=len(chosen),strata=4,
                excluded_prior=len(blocked),excluded_additional=len(extra),
                black_to_move=sum(a for a,b,c in strata),black_favored=sum(b for a,b,c in strata),
                min_abs_d13=min(c for a,b,c in strata),max_abs_d13=max(c for a,b,c in strata),
                arbiters=["span","window","padded-line"],stock_replay="consistent",
                competitive_plies=0,candidate_used=False,execution_attested=False,rif_acceptance=False)

if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("screen",type=Path)
    print(json.dumps(audit(parser.parse_args().screen),sort_keys=True,indent=2))
