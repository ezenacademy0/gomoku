// SPDX-License-Identifier: GPL-3.0-or-later
#include "../Rapfi/search/ab/rootvote.h"
#include <algorithm>
#include <cassert>
#include <iostream>

using namespace Search::AB;

int main()
{
    const Pos a(2,3), b(4,5), c(7,7), d(8,8);
    auto choose = [](std::initializer_list<RootBallot> entries) {
        return chooseRootBallot(std::vector<RootBallot>(entries));
    };
    const RootBallot normal {a, Value(25), 11}, loss {b, mated_in(8), 16};
    assert(choose({normal, loss}) == 0);  // original code replaces the normal line
    assert(choose({loss, normal}) == 1);
    assert(choose({loss, {c, mated_in(10), 10}}) == 1);
    assert(choose({normal, {b, mate_in(3), 5}, {c, mate_in(7), 15}}) == 1);
    assert(choose({{a, VALUE_NONE, 10}, {b, VALUE_BLOCKED, 13}, normal}) == 2);
    assert(choose({normal, {b, mate_in(3), 0}}) == 0);
    assert(choose({{a, VALUE_NONE, 0}, {b, VALUE_NONE, 0}}) == 0);
    assert(choose({{a, Value(5), 12}, {b, Value(12), 12}, {a, Value(5), 14}}) == 2);
    assert(choose({{a, Value(10), 12}, {b, Value(10), 12}}) == 0);
    assert(choose({{a, Value(10), 12}, {b, Value(10), 12}, {c, mated_in(5), 99}}) == 0);
    assert(choose({{a, Value(10), 12}, {b, Value(11), 12}, {c, VALUE_NONE, 50}}) == 1);
    // Any ordering of the four reports must pick the shortest winning mate.
    const std::vector<RootBallot> values {normal, loss, {c, mate_in(7), 10}, {d, mate_in(5), 10}};
    std::vector<int> order {0, 1, 2, 3};
    int n = 0;
    do {
        std::vector<RootBallot> votes;
        for (auto i : order) votes.push_back(values[i]);
        assert(votes[chooseRootBallot(votes)].move == d);
        ++n;
    } while (std::next_permutation(order.begin(), order.end()));
    std::cout << "root ballot regression cases and " << n << " mate permutations passed\n";
}
