# 20-second Standard, endgame-only W/D/L audit

**Result:** The depth-10 control and depth-16 opt-in both chose the *same* unique winning move on both admitted boards, 2/2 each. No measured W/D/L gain. The two harder, separately registered strata did not produce an eligible board. No substitution, no matches, no claim about early or ordinary play. See [preregister.md](preregister.md).

| Vacancies | Next | Proposals | Full-labelled quiet proposals | Accepted | True optimal move (0-index) | Other legal root moves |
|---|---|---:|---:|---:|---|---|
|11|Black|369|23|1|(4,11), W in 3|10 draws, reaching ply 11 |
|12|White|58|3|1|(14,5), W in 3|11 draws, reaching ply 12 |
|13|Black|384|10|0|No qualifying mixed-W/D/L board with any decisive move needing at least 11 plies|Not scored|
|14|White|384|11|0|Same criterion; no qualifying board|Not scored|

Generation uses independently seeded no-five boards; per-color row-major alternating insertion yields the included legal history. 427 prefix plies and every available move on the accepted boards were verified. Ordinary unrestricted exact-five is applied (an overline alone is legal but does not win). The generator's C++ ray-based full-width terminal search and an independent Python five-window/two-endpoint terminal search agree on all 23 root W/D/L labels **and** moves-to-terminal. Python examined 38,786 + 111,781 memoized states respectively. Each decisive move's distance reflects quick wins against maximum resistance; draws go to board exhaustion, not a time cutoff. The long draws by themselves are not evidence a winning move required search past depth 10.

The two conditions use the same frozen production PBrain. One worker, 20,000ms, fresh process per position; exact per-condition profile handshake, identical board payload within each pair. All four responses arrived in 1.8–7.4ms, all clean exits; this is not a reliable speed comparison, nor is a selected cap a measured completed depth.

## Reproduce on Linux

Requires a C++17 GNU compiler (generator uses a compiler bit-scan intrinsic) and Python 3.10+. No third-party Python packages, network, weights or opponent binary.

    g++ -O2 -std=c++17 freeze.cpp -o freeze
    ./freeze > reconstructed-raw.txt
    cmp raw.txt reconstructed-raw.txt
    python3 -B verify_freeze.py reconstructed-raw.txt frozen.json
    taskset -c 1 python3 -B compare.py frozen.json /path/to/pbrain-opt new-comparison.json

The oracle verifier checks an existing frozen JSON byte-for-byte. Its SHA-256 is 28ee326d1dbd8f0a01c0b43ecbfaf1f002abdc8a189d65c829f28eb1accb7b0e. The run used 0.54 CPU seconds to generate the raw strata, about 0.37 to independently verify the complete labels, and less than 0.11 seconds wall time for the four decision probes combined. If core 1 is unavailable adjust affinity for a new local experiment. The grader checks SHA-256 bcf3b8d8c8ee8673cfc246bece4fa9b1e33d8b8aad4a273571975dccc3fd799a for the production binary and refuses to retest unseen variants as the original preregistered comparison. The same option-off executable is the control, not a second timing run of a previously published binary.
