#!/usr/bin/env python3
"""Setup-only inotify evidence for the frozen Pro, Long Pro and Swap2 diagnostic profiles."""
import argparse
from pathlib import Path
import tempfile

import probe_rapfi_assets as probe
import rapfi_match as core
import verify_empty_match as checker
from rapfi_match import need

PROBE = "30ab86f663984ddb6e44024401f52a7289d78c9dabc553632df318e944cc512f"


def profile(args):
    need(core.filehash(Path(probe.__file__)) == PROBE, "unexpected probe implementation")
    raw = checker.read(args.run/"manifest.json")
    m = checker.parse(raw)
    need(core.sha(raw) == args.manifest_sha256, "wrong manifest pin")
    checker.validate(m, checker.read(args.run/"openings.json"))
    checker.v.verify_inputs(m, code=Path(__file__).resolve().parent, assets=args.config_dir,
                            baseline=args.baseline, candidate=args.candidate)
    spec = core.pack(dict(rule="standard", size=15, openings=[dict(id="setup-only", moves=[])]))
    params = argparse.Namespace(baseline=args.baseline, candidate=args.candidate,
                                config_dir=args.config_dir, mode="diagnostic", allow_selfplay=False,
                                rule="standard", threads=m["threads"], hash_kib=m["hash_kib"],
                                turn_ms=m["turn_ms"], margin_ms=m["margin_ms"])
    template = core.inputs(params,spec)
    keys = (*probe.SETTINGS,"assets","baseline_sha256","candidate_sha256")
    need(all(core.pack(template[k]) == core.pack(m[k]) for k in keys), "changed setup profile")
    return params, m


def run(args):
    need(not args.output.exists() and not args.output.is_symlink(), "output already exists")
    params, m = profile(args)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as folder:
        root = Path(folder).resolve()
        core.stage(root, params, m)
        readings = {role:probe.observe(root,role,m) for role in core.ROLES}
    return dict(kind="empty-series-asset-probe-v1", competitive_plies=0,
                source_manifest_sha256=args.manifest_sha256, utc=core.utc(),
                source_schema=m["schema"], binding="profile", variant=m["variant"],
                checked_probe_sha256=PROBE, script_sha256=core.filehash(Path(__file__)),
                settings={k:m[k] for k in probe.SETTINGS}, readings=readings)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for flag in ("baseline", "candidate", "config-dir", "run", "output"):
        p.add_argument("--"+flag, type=Path, required=True)
    p.add_argument("--manifest-sha256", required=True)
    a = p.parse_args()
    try:
        report = core.pack(run(a))
        core.once(a.output,report)
        print("setup only; 0 competitive plies; sha256:",core.sha(report))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        p.error(str(exc))
