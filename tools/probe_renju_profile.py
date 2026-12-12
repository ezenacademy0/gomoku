#!/usr/bin/env python3
"""Observe both exact R1 setup profiles, one process at a time; never play a move."""
import argparse
from pathlib import Path
import re
import struct
import tempfile

import probe_rapfi_assets as observer
from rapfi_match import need, pack, sha, filehash

core = observer.core
MANIFEST = "4de0890be5c57e877f8adeceb0b46f6666c9bd8f1a805a569d1993f75ad78cc5"
SPLIT = "7c3cdbfc5e4bcee6f69da1de466dbd9e097ecc767e4f89ef936d54b16966142e"
SCREEN = dict(registration_sha256="a9012c5e63cfc3704f79d93da3d676532d6bbc7a230c051dd04f4bd82644126f",
              receipt_sha256="0526319a20df6f2e8e6390ae95d12396e3c64127808fafa19925e8e471287abd")
OBS = "30ab86f663984ddb6e44024401f52a7289d78c9dabc553632df318e944cc512f"
CODE = {**observer.V1,
        "verify_rapfi.py": "f42158798ac64435b861d48e4afc9d01f6934f4e99afbf1fdb86aa1fc9ca6710",
        "screen_renju.py": "abccf076faf6b93cd31829add010ff26b471c283ecbe064784be2b23fdd7d8a7",
        "rapfi_renju_match.py": "8f1b634c4f2a10c5c04d139d9af55ffb9f07fbf7e6771ff8ef5360b7d3c19ddc"}
BINS = dict(baseline="ee00dc311805257b583ad825d78e0d0738828d610ea765e368420615808f6468",
            candidate="6600175b328f9b3cec60ef4f399b29545da3473c939dbd1f24524647e649d52b")
ASSETS = {**core.PINNED, core.MODEL: core.CLASSICAL["0.44.01"]}
ACTIVE = core.NETWORKS["renju"]
SETTINGS = dict(rule="renju", size=15, strength=100, threads=9, hash_kib=1048576,
                turn_ms=20000, margin_ms=500, engine_ms=19500, pondering=False,
                cpus=list(range(9)))
IDENTITY = dict(schema=3, mode="renju-moves-20s", code=CODE, screen=SCREEN,
                openings_sha256=SPLIT, assets=ASSETS, **SETTINGS,
                **{role+"_sha256": pin for role, pin in BINS.items()})


def fields(record, expected):
    need(type(record) is dict and
         all(k in record and pack(record[k]) == pack(v) for k, v in expected.items()),
         "wrong R1 binding or setup evidence")


def read(path, limit=1 << 20):
    need(path.is_file() and not path.is_symlink(), "missing or linked evidence")
    with path.open("rb") as f:
        data = f.read(limit+1)
    need(0 < len(data) <= limit, "empty or oversized evidence")
    return data


def check_source():
    tools = Path(observer.__file__).parent
    for name, digest in {**CODE, "probe_rapfi_assets.py": OBS}.items():
        need(sha(read(tools/name)) == digest, "source drift: " + name)
    need(filehash(Path(core.__file__)) == CODE["rapfi_match.py"]
         and filehash(Path(core.renju_referee.__file__)) == CODE["renju_referee.py"],
         "wrong imported v1 modules")


def metadata(raw):
    # The exact canonical hash is checked first. Do not deserialize, stage,
    # transmit or print the match's opening array, even in the setup process.
    need(sha(raw) == MANIFEST, "not the registered R1 manifest")
    prefix, left, remaining = raw.partition(b',"openings":')
    _, right, suffix = remaining.rpartition(b',"openings_sha256":')
    need(left and right, "missing R1 canonical boundaries")
    return core.parse(prefix+right+suffix)


def bind(args):
    fields(metadata(read(args.manifest)), IDENTITY)
    # Only this local dummy descriptor reaches core.inputs(), which computes
    # executable, runtime, affinity and source hashes. It does not start a game.
    a = argparse.Namespace(baseline=args.baseline, candidate=args.candidate,
                           config_dir=args.config_dir, mode="diagnostic",
                           allow_selfplay=False, **SETTINGS)
    spec = pack(dict(rule="renju", size=15, openings=[dict(id="setup-only", moves=[])]))
    m = core.inputs(a, spec)
    fields(m, dict(code=observer.V1, assets=ASSETS, **SETTINGS,
                   **{r+"_sha256": h for r, h in BINS.items()}))
    return a, m


def header():
    return dict(kind="rapfi-r1-profile-setup-v1", source_manifest_sha256=MANIFEST,
                binding="profile", source_schema=3, source_mode=IDENTITY["mode"],
                settings=SETTINGS, observer_sha256=OBS, code=CODE,
                adapter_sha256=filehash(Path(__file__)), competitive_plies=0,
                engine_roles="sequential", per_game_attestation=False,
                thread_utilization_measured=False, exclusive_access_attested=False)


def check_role(role, report):
    fields(report, dict(cwd_and_exe_checked=True, hashes_checked_before_and_after=True,
                        selected_weights=ACTIVE, setup=core.commands(SETTINGS),
                        additional_setup=observer.EXTRA,
                        close=dict(t="close", role=role, exit=0, clean=True, stderr_sha256=core.EMPTY)))
    need(core.ABOUT.fullmatch(report["about"]) and 'version="0.44.01' in report["about"],
         "unexpected engine version")
    expected = {"engine": BINS[role], **ASSETS}
    files = report["files"]
    need(set(files) == set(expected), "unexpected staged files")
    events = {}
    for name, h in expected.items():
        row = files[name]
        fields(row, dict(raw_sha256=h))
        need(type(row["bytes"]) is int and row["bytes"] > 0 and type(row["events"]) is list,
             "invalid file evidence")
        events[name] = row["events"]
    observer.evidence(events, [core.CFG, core.MODEL, *ACTIVE])
    others = sorted(name for name in ASSETS if name.endswith(".lz4")
                    and name not in ACTIVE and "access" in events[name])
    fields(report, dict(other_weights_accessed=others,
                        reported_paths={name: "absolute" for name in (core.CFG, *ACTIVE)}))
    markers = report["load_markers"]
    allowed = {observer.CONFIG + "<cwd>/" + core.CFG, "MESSAGE Evaluator set to mix9svq.",
               *(observer.WEIGHT + "<cwd>/" + name for name in ACTIVE)}
    timing = re.compile(r"MESSAGE mix9svq nnue: weight loaded in [0-9.]+(?:ms|s)")
    need(type(markers) is list and any(timing.fullmatch(line) for line in markers)
         and {line for line in markers if not timing.fullmatch(line)} == allowed,
         "unconfirmed load or unredacted path")
    vals = report["evaluator_by_side_to_move"]
    need(set(vals) == {"black", "white"}, "missing side-to-move evaluator trace")
    for line in vals.values():
        observer.evaluation([line])
    return vals


def verify(doc):
    fields(doc, header())
    need(set(doc) == set(header()) | {"utc", "roles"} and type(doc["utc"]) is str
         and set(doc["roles"]) == set(BINS), "wrong receipt shape")
    left, right = (check_role(role, doc["roles"][role]) for role in core.ROLES)
    need(left == right, "unequal static evaluator traces")
    return True


def observe(args):
    out = args.output
    need(not out.exists() and not out.is_symlink(), "refusing to overwrite evidence")
    need(not out.resolve().is_relative_to(args.manifest.resolve().parent),
         "keep setup evidence outside the sealed game directory")
    need(not out.resolve().is_relative_to(args.config_dir.resolve()), "keep runtime read-only")
    a, m = bind(args)
    reports = {}
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        root = Path(tmp).resolve()
        core.stage(root, a, m)
        for role in core.ROLES:
            reports[role] = observer.observe(root, role, m)
            check_role(role, reports[role])
        core.check_stage(root, m)
    check_source()
    fields(metadata(read(args.manifest)), IDENTITY)
    doc = dict(header(), utc=core.utc(), roles=reports)
    verify(doc)
    raw = pack(doc)
    core.once(out, raw)
    return sha(raw)


def audit(path, digest):
    raw = read(path)
    need(sha(raw) == digest, "wrong external receipt pin")
    doc = core.parse(raw)
    need(pack(doc) == raw, "noncanonical report")
    verify(doc)
    return digest


def main():
    p = argparse.ArgumentParser(description=__doc__)
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--run-setup", action="store_true", help="explicitly run two warm-ups, no moves")
    mode.add_argument("--audit", type=Path, help="existing receipt, no engine or manifest required")
    p.add_argument("--receipt-sha256")
    inputs = ("manifest", "baseline", "candidate", "config-dir", "output")
    for name in inputs:
        p.add_argument("--"+name, type=Path)
    a = p.parse_args()
    try:
        live = [getattr(a, k.replace("-", "_")) for k in inputs]
        check_source()
        if a.run_setup:
            need(all(live) and not a.receipt_sha256, "supply all setup input and output paths")
            h = observe(a)
        else:
            need(not any(live) and a.receipt_sha256, "audit requires only receipt and its external pin")
            h = audit(a.audit, a.receipt_sha256)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, struct.error) as exc:
        p.error(str(exc))
    print("R1 profile: both roles; setup only, zero competitive plies. Receipt SHA-256:", h)


if __name__ == "__main__":
    main()
