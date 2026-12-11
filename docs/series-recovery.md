For the current refusal rules and read-only old-scope inspection, see [recovery protocol 2](series-recovery-v2.md).

# Reproducible recovery of a dropped match manager

This Linux tool (Python 3.11+, POSIX process support) recovers a *specified* 15×15 Standard series, not its
former transient process. It does not schedule jobs or promise that a VM keeps
running. Store the series directory in a persistently backed workspace, not
/tmp, and retain its independently reported scope SHA-256. Protect the directory
as a private working copy: it can hold original paths and third-party executables
and weights. Do not commit it to a public repository.

## Import and inspect (does not start a game)

1. Confirm the old manager is stopped. An advisory file lock from this tool
   prevents duplicate **new** controllers; it cannot lock an unrelated legacy
   process. Pin the exact original aggregate/harness SHA-256 from independent
   evidence. Choose the original candidate and opponent executables and the
   verified opponent config/weight files. Never import an untrusted harness.
2. Use `python3 -B tools/series_recover.py import --help` for the parameters.
   Supply an absent `--state` path, the original aggregate and per-game journals
   directory `--legacy`, candidate, opponent, harness and both fingerprints,
   plus one `--asset NAME=SHA256` per referenced config/model/weight file.
   The tool copies and checks every sealed byte, independently replays all
   finished games and checks the per-move journals and final winners before
   sealing the scope. An import with any mismatch fails closed; it will not
   overwrite an existing destination. An interrupted **import** can leave an
   unsealed staging directory; preserve it and choose a new destination.
3. Check `python3 -B tools/series_recover.py status --state STATE --scope SCOPE_SHA`.
   A nonterminal legacy partial is listed as void and preserved byte-for-byte.
   A terminal journal without a final official aggregate, conflicting result,
   torn JSON line or unexpected hash requires manual reconciliation. A partial
   is never called a draw or loss, and an actual completed loss is never deleted.

## Resume exactly the next fixture, only if justified

```sh
python3 -B tools/series_recover.py resume --state STATE --scope SCOPE_SHA --max-games 1
```

Original candidate, opponent, neural config/weights, time controls, rule, board
size, thread settings, paired fixtures and final colors remain pinned. The
historical fixture-5 pair (games 9 and 10) is `(7,7) (8,8) (6,7) (7,6)`;
game 9 has the candidate Black and game 10 White. A restart discards no files;
it begins the **abandoned game** anew from the planned opening, not its last
saved ply. This avoids pretending to restore engine caches or remaining time.
Do not mix a different engine, rule, time limit or opening into the ledger.
If nine wins out of ten are mathematically impossible, normal resume refuses
to launch anything. `--finish-failed-series` is for an **explicitly requested**
archival completion, never a way to erase the losses or claim success.

## Fresh candidate, isolated short diagnostic

```sh
NEW_SCOPE=$(python3 -B tools/series_recover.py new-smoke \
  --state NEW_STATE --prior-state OLD_STATE --prior-scope OLD_SCOPE_SHA \
  --candidate /absolute/path/to/new-engine --candidate-sha NEW_ENGINE_SHA256)
# Initializing above launched no engine. After approval to run:
python3 -B tools/series_recover.py resume --state NEW_STATE --scope "$NEW_SCOPE" --max-games 2
python3 -B tools/series_recover.py status --state NEW_STATE --scope "$NEW_SCOPE"
```

This stages a *different* candidate SHA, same opponent/harness/assets, strength
100, one thread, pondering off, 500 ms/move, one pair from an empty 15×15
Freestyle board, Black once/White once. The two results are diagnostic only;
they cannot satisfy 10-game, 20-second acceptance. The original ledger is
read-only to the new series. `init --help` exposes native Standard/Freestyle
parameters for other explicitly chosen new scopes.

## Crash behavior and verification

- A single nonblocking `flock` serializes the active controller and its live
  worker. Linux parent-death signals stop workers/engine children if their
  controller disappears. Do not circumvent a held lock or terminate unrelated
  processes. Restart the same command after the lock releases; never run two
  independent managers or change scores by hand.
- Each attempt writes its own append-only move/heartbeat logs, engine input,
  output/error streams and engine and worker exit metadata where a normal exit
  is observable. A hard kill may leave a **missing** exit record, not an
  assumed exit reason. The heartbeat identifies an observed process, not a
  durable remote job ID; do not use a guessed PID after a host restart.
- Complete records are verified then atomically installed once. On interruption
  after clean recording but before publication, a later resume promotes the
  same record without replaying that fixture. Interrupted nonterminal attempts
  are retained and visibly voided. A terminal position without enough evidence
  to certify it is quarantined for review, not discarded for a convenient retry.
- `python3 -B tests/test_series_recover.py -v` exercises a real SIGKILL of a
  fake-engine series, duplicate writer refusal, clock/manifest integrity,
  terminal quarantine, immutable previous losses, exactly-once promotion,
  5th-pair Black/White selection and a separate new two-game series. It does
  not invoke Rapfi. To test the exact archived driver set
  `SERIES_TEST_MATCH=/path/to/archived/harness.py`.
