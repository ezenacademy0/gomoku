// SPDX-License-Identifier: GPL-3.0-or-later
#include "../Rapfi/search/ab/standardbackup.h"
#include <cassert>
#include <iostream>

using namespace Search;
using namespace Search::AB::StandardProof;

int main()
{
    const Pos a(3, 5), b(9, 10), c(11, 11), reply(1, 3);
    Backups s;
    auto pv = [](Pos p, Value score) {
        RootMove m(p);
        m.value = score;
        return m;
    };
    auto first = pv(a, Value(8));
    s.remember(first, 7);
    s.remember(pv(Pos::PASS, Value(2)), 11);
    s.remember(pv(Pos::NONE, Value(2)), 11);
    s.remember(pv(Pos(15, 0), Value(2)), 11);
    s.remember(pv(c, VALUE_NONE), 11);
    s.remember(pv(c, VALUE_BLOCKED), 11);
    s.remember(pv(c, mate_in(4)), 11);
    s.remember(pv(c, mated_in(6)), 11);
    assert(s.choices.empty());
    s.remember(first, 8);
    first.value = Value(-5);
    s.remember(first, 9);
    assert(s.choices.size() == 1 && s.choices[0].depth == 9);
    assert(!s.alternative(a));
    s.verdict[a] = {12, reply};
    assert(!s.alternative(a));
    s.remember(pv(b, Value(9)), 14);
    s.remember(pv(c, Value(10)), 14);
    assert(s.alternative(a)->pv.pv.front() == c);
    s.remember(pv(b, Value(1)), 15);
    assert(s.alternative(a)->pv.pv.front() == b);
    s.remember(pv(b, mated_in(3)), 16);
    assert(s.alternative(a)->pv.pv.front() == c);
    assert(!s.alternative(c));
    s.verdict[c] = {20, reply};
    assert(!s.alternative(a));
    assert(!s.alternative(Pos::NONE));
    assert(!s.alternative(Pos::PASS));
    std::cout << "root shield backup invariants passed\n";
}
