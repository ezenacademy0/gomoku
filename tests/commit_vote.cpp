// SPDX-License-Identifier: GPL-3.0-or-later
// Compile with -std=gnu++17 -I<patched-checkout>/Rapfi.
#include "search/ab/rootcommit.h"
#include <cassert>
#include <cstdio>
using namespace Search;
using namespace Search::AB;

int main() {
    Pos a(2,3), b(9,8), c(1,12);
    RootCommit s;
    assert(!s.ballot(0).depth && !s.unfinished());
    RootMove ra(a), rb(b);
    ra.value=Value(118);
    rb.value=Value(104);
    ra.selDepth=24;
    ra.pv.push_back(c);
    s.begin(11);
    assert(s.unfinished()==11 && !s.ballot(11).depth);
    s.finish(11,ra);
    assert(!s.unfinished() && !s.ballot(12).depth);
    assert(s.ballot(11).score==Value(118) && s.ballot(11).move==a);
    s.begin(13);
    ra.value=VALUE_NONE;
    ra.pv.resize(1);
    ra.numNodes=2026;
    rb.value=mate_in(9);
    // Move b is the live front, but a was the completed front at depth 11.
    RootMoves current={rb,ra};
    assert(!s.install(current,10));
    assert(current.front().pv.front()==b);
    assert(s.install(current,11));
    assert(current[0].pv==std::vector<Pos>({a,c}));
    assert(current[0].numNodes==2026 && current[0].selDepth==24);
    assert(current[0].value==Value(118) && current[1].pv[0]==b);
    RootMoves missing={rb};
    assert(!s.install(missing,11) && missing[0].value==rb.value);
    s.clear();
    assert(!s.ballot(11).depth && !s.unfinished());
    for (Value bad : {VALUE_NONE,VALUE_BLOCKED,VALUE_INFINITE,Value(-VALUE_INFINITE)}) {
        ra.value=bad;
        s.finish(14,ra);
        assert(!s.ballot(14).depth);
    }
    ra.value=mated_in(8);
    s.finish(17,ra);
    assert(s.ballot(17).score==mated_in(8));
    s.finish(0,rb);
    assert(!s.ballot(17).depth);
    for (Pos invalid : {Pos::NONE,Pos::PASS}) {
        RootMove t(invalid);t.value=VALUE_ZERO;
        s.finish(18,t);
        assert(!s.ballot(18).depth);
    }
    RootMove noP(c);
    noP.value=VALUE_ZERO;
    noP.pv.clear();
    s.finish(19,noP);
    assert(!s.ballot(19).depth);
    std::puts("completed-root copy, depth coupling, reorder, invalidity and reset: OK");
}
