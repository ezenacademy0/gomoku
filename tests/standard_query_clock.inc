// Diagnostic hook ONLY. Insert after completedDepth is updated in a temporary
// source copy and use one thread. Neither this code nor the test input is
// part of the engine patch. No backup choice or override is made here.
if (mainThread && sd.rootDepth == 12) {
    const char *encoded = std::getenv("STANDARD_QUERY_TEST");
    if (!encoded) std::abort();
    char *end = nullptr;
    long at = std::strtol(encoded, &end, 10);
    if (!end || end == encoded || *end || at < 0 || at >= 225) std::abort();
    Pos candidate(int(at % 15), int(at / 15)), witness = Pos::NONE;
    auto &b = *th.board;
    if (b.size() != 15 || !b.isEmpty(candidate)) std::abort();
    auto key = b.zobristKey();
    auto n = th.numNodes.load(std::memory_order_relaxed);
    auto pv = th.rootMoves.front().pv;
    auto side = b.sideToMove();
    auto ply = b.ply();
    auto &clock = ctx.timectl;
    Time budget = std::min<Time>(200, std::min(clock.maximum(), clock.optimum()) / 12);
    Time start = clock.elapsed();
    Time cap = std::min<Time>(clock.maximum() - 4, start + budget);
    int bound = cap < start + 3 || budget < 5 ? 0 :
        StandardProof::prove_after(th, candidate, witness, cap);
    Time elapsed = clock.elapsed();
    bool intime = bound > 0 && elapsed < cap && !th.engine.isTerminating();
    if (key != b.zobristKey() || n != th.numNodes.load(std::memory_order_relaxed)
        || pv != th.rootMoves.front().pv || side != b.sideToMove() || ply != b.ply()
        || !b.isEmpty(candidate) || (!bound && witness != Pos::NONE)) std::abort();
    if (bound && (bound < 0 || (bound & 1) || bound > th.options().maxDepth ||
                  !b.isInBoard(witness) || !b.isEmpty(witness) || candidate == witness))
        std::abort();
    MESSAGEL("Query sample | Budget " << budget << " | Start " << start << " | Cap " << cap
             << " | End " << elapsed << " | Bound " << bound << " | Accepted " << int(intime)
             << " | Reply " << (bound ? witness.x() : -1) << "," << (bound ? witness.y() : -1));
    break;
}
