// Test harness only. Insert after a complete root iteration, single thread.
// This code is never linked in the production engine or its shipped patch.
if (mainThread && sd.rootDepth == startDepth) {
    Board &board = *th.board;
    auto state = [&]() {
        std::vector<uint64_t> a;
        auto add = [&](auto x) { a.push_back(uint64_t(x)); };
        add(board.zobristKey());
        add(board.ply());
        add(board.sideToMove());
        add(board.passMoveCount());
        add(board.stateInfo().valueBlack);
        add(th.numNodes.load(std::memory_order_relaxed));
        add(th.selDepth);
        add(th.rootMoves.size());
        for (auto &rm : th.rootMoves) {
            add(rm.value); add(rm.previousValue); add(rm.selDepth); add(rm.numNodes);
            add(rm.pv.size()); for (Pos p : rm.pv) add(p);
            add(rm.previousPv.size()); for (Pos p : rm.previousPv) add(p);
        }
        for (int i = 0; i < board.ply(); ++i) add(board.getHistoryMove(i));
        for (Color c : {BLACK, WHITE}) {
            add(board.stateInfo().lastFlex4AttackMove[c]);
            for (int k = 0; k < PATTERN4_NB; ++k) add(board.p4Count(c, Pattern4(k)));
            for (int k = C_BLOCK4_FLEX3; k <= A_FIVE; ++k)
                add(board.stateInfo().lastPattern4(c, Pattern4(k)));
        }
        auto candidates = board.candidateIterSet();
        FOR_EVERY_POSITION(&board, p) {
            add(board.get(p)); add(board.isEmpty(p));
            add(board.isCandidate(p)); add(candidates.test(p));
            for (Color c : {BLACK, WHITE}) {
                add(board.pattern4(p, c));
                for (int i = 0; i < 4; ++i) add(board.pattern(p, c, i));
            }
        }
        return a;
    };
    auto initial = state();
    Time limit = std::min<Time>(14000, ctx.timectl.maximum() / 2);
    int queries = 0, proofs = 0;
    FOR_EVERY_EMPTY_POS(&board, p) {
        if (ctx.timectl.elapsed() >= limit) break;
        Pos witness = Pos::PASS;
        int timed = StandardProof::prove_after(th, p, witness, 0);
        if (timed || witness != Pos::PASS || initial != state()) std::abort();
        int d = StandardProof::prove_after(th, p, witness, limit);
        if (initial != state() || (!d && witness != Pos::PASS)) std::abort();
        ++queries;
        if (!d) continue;
        if ((d & 1) || d > options.maxDepth || d > options.maxMoves - board.nonPassMoveCount()
            || !board.isInBoard(witness) || !board.isEmpty(witness) || witness == p)
            std::abort();
        ++proofs;
        MESSAGEL("Query audit | Reject " << p.x() << "," << p.y() << " | Reply "
                 << witness.x() << "," << witness.y() << " | Within " << d << " plies");
    }
    MESSAGEL("Query audit | Restored " << queries << " | Proved " << proofs
             << " | Time " << ctx.timectl.elapsed() << "ms");
    break;
}
