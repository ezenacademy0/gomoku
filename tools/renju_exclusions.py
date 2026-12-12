#!/usr/bin/env python3
"""Extract only prior final-position fingerprints from alternating intent records."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re

BASE = "c1b8e311b1899d73c6ddd94468f777a38c0e0a44422055300dc41ac776b74497"


def need(value, why):
    if not value:
        raise ValueError(why)


def encode(x):
    return (json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n").encode("ascii")


def keys(path, standard):
    """Never decode or retain any response line, position, score or seed."""
    seen = set()
    count = 291 if standard else 122
    field = "board_sha256" if standard else "key"
    expected = {"index", "proposal", "board_sha256", "registration"} if standard else {
        "t", "trial", "k", "key"}
    with path.open("rb") as records:
        if not standard:
            need(next(records, None) is not None, "missing F1 preamble")
        for i in range(count):
            raw = next(records, None)
            need(raw is not None and raw.endswith(b"\n"), "missing intent")
            item = json.loads(raw)
            need(set(item) == expected and encode(item) == raw, "unexpected intent shape")
            if standard:
                need(type(item["index"]) is int and item["index"] == i, "B index mismatch")
            else:
                need(item["t"] == "intent" and type(item["trial"]) is int
                     and item["trial"] == i+1, "F1 index mismatch")
            key = item[field]
            need(type(key) is str and re.fullmatch("[a-f0-9]{64}", key)
                 and key not in seen, "invalid or repeated fingerprint")
            seen.add(key)
            need(next(records, None) is not None, "missing paired row")
        need(next(records, None) is None, "unexpected record count")
    return seen


def combine(base_path, standard_b, freestyle_f1):
    base = base_path.read_bytes()
    need(sha256(base).hexdigest() == BASE, "wrong base inventory")
    original = set(json.loads(base))
    b, f = keys(standard_b, True), keys(freestyle_f1, False)
    raw = encode(sorted(b | f))
    return raw, dict(base=len(original), standard_b=len(b), freestyle_f1=len(f),
                     prior_overlap=len(original & (b | f)), b_f_overlap=len(b & f),
                     additional=len(b | f), total_unique=len(original | b | f),
                     additional_sha256=sha256(raw).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("blocked", "standard-b", "freestyle-f1", "output"):
        p.add_argument("--" + name, type=Path, required=True)
    args = p.parse_args()
    try:
        data, stats = combine(args.blocked, args.standard_b, args.freestyle_f1)
        with args.output.open("xb") as f:
            f.write(data)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        p.error(str(exc))
    print(json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
