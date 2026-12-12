#!/usr/bin/env python3
"""Check the two standalone Renju warm-up records. No engine is launched."""
from pathlib import Path
import argparse
import hashlib
import json
import struct

PINS = {
 "baseline": ("ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468",
              "5f6455ba45704de507af3deec1560b1ddb14077e470a17f770aaf484daeb0823"),
 "candidate": ("6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b",
               "861c2cb247e9113200ebe3b39fb6ff263ac1ed04aedfd60e3650057c787816df")}
PROBE = "30ab86f663984ddb6e44024401f52a7289d78c9dabc553632df318e944cc512f"
REGISTRATION = "a9012c5e63cfc3704f79d93da3d676532d6bbc7a230c051dd04f4bd82644126f"
ACTIVE = ["mix9svqrenju_bs15_black.bin.lz4","mix9svqrenju_bs15_white.bin.lz4"]
OTHERS = ["mix9svqfreestyle_bsmix.bin.lz4","mix9svqstandard_bs15.bin.lz4"]

def need(ok):
    if not ok:
        raise ValueError("Renju setup evidence mismatch")

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def mask(raw):
    # Only these pinned input files, all LZ4 frames with a 20+ byte initial
    # literal. Decode RawHeaderData from eval/weightloader.h, not model data.
    need(raw[:6]==bytes.fromhex("04224d184440"))
    first = int.from_bytes(raw[7:11],"little")
    i = 11
    if not first & (1<<31):
        literals = raw[i]>>4
        i += 1
        if literals==15:
            while True:
                k = raw[i]
                literals += k
                i += 1
                if k != 255:
                    break
        need(literals>=20)
    magic,arch,rules,sizes,_ = struct.unpack_from("<5I",raw,i)
    need(magic==0xacd8cc6a and arch==0x84e275f6 and sizes & (1<<14))
    return rules

def run(records,registration,assets):
    r = registration.read_bytes()
    need(digest(r)==REGISTRATION)
    pins = json.loads(r)["assets"]
    masks = {}
    for name,h in pins.items():
        data = (assets/name).read_bytes()
        need(digest(data)==h)
        if name.endswith(".lz4"):
            masks[name] = mask(data)
    need(masks=={OTHERS[0]:1,OTHERS[1]:2,ACTIVE[0]:4,ACTIVE[1]:4})
    evaluations = []
    for role,(engine,record_hash) in PINS.items():
        raw = (records/f"renju-{role}.json").read_bytes()
        need(digest(raw)==record_hash)
        d = json.loads(raw)
        need(d["kind"]=="rapfi-asset-probe-v1" and d["role"]==role and d["binding"]=="standalone"
             and d["probe_sha256"]==PROBE and d["competitive_plies"]==0
             and d["source_manifest_sha256"] is None and d["cwd_and_exe_checked"]
             and d["hashes_checked_before_and_after"] and d["close"]["exit"]==0
             and d["close"]["clean"] and d["close"]["stderr_sha256"]==digest(b""))
        need(d["settings"]==dict(cpus=[6],engine_ms=19500,hash_kib=131072,margin_ms=500,
             pondering=False,rule="renju",size=15,strength=100,threads=1,turn_ms=20000))
        need(d["selected_weights"]==ACTIVE and d["other_weights_accessed"]==OTHERS)
        need(set(d["reported_paths"])=={"config.toml",*ACTIVE})
        labels = [x.split("/")[-1] for x in d["load_markers"] if "load weight from " in x]
        need(labels==ACTIVE)
        for name,h in dict(pins,engine=engine).items():
            row = d["files"][name]
            need(row["raw_sha256"]==h and row["events"]==["open","access","close_nowrite"])
        evaluations.append(d["evaluator_by_side_to_move"])
    need(evaluations[0]==evaluations[1] and set(evaluations[0])=={"black","white"})
    return dict(scope="standalone-setup-only",competitive_plies=0,r1_registration_sha256=REGISTRATION,
                probe_sha256=PROBE,receipts={k:v[1] for k,v in PINS.items()},cpus=[6],threads=1,
                hash_kib=131072,reported_renju_networks=ACTIVE,also_read=OTHERS,
                rule_masks=masks,board_size_supported=15,both_evaluations=evaluations[0],
                exclusive_access=False,per_game_attestation=False)

if __name__=="__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("records",type=Path)
    ap.add_argument("registration",type=Path)
    ap.add_argument("assets",type=Path)
    a = ap.parse_args()
    print(json.dumps(run(a.records,a.registration,a.assets),sort_keys=True,indent=2))
