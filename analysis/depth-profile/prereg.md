Production-20s cap utilization, one bounded, exploratory Standard search diagnostic.
Four opening/midgame Standard positions from public benchmarks/standard-20s-interrupted.jsonl.
G1 ply9, G2 ply6, G3 ply17, G4 ply16. Each program receives the historical board before
that turn, fresh START15 and live INFO timeout_turn 20000, correct self color.
One low priority CPU0. Only if a baseline actually stops by depth10 (not root mate,
proved attack, time guard, forced win/block, etc.) perform one paired conditional cap16.
Budget at most ca. 90 total CPU seconds for compile and tests; leave worst case 20s in
reserve when starting a run; if truncated, do not substitute positions. No moves graded.
Unmeasured split not inferred. For archive, eight games: times only, not attributed to caps.
