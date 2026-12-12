// SPDX-License-Identifier: GPL-3.0-or-later
// Deterministic tests of the native controller. No engine and no game.
#include "search/swap2reply.h"

#include <array>
#include <iostream>
#include <stdexcept>

using namespace Search::Swap2Reply;

void require(bool ok, const char *why)
{
    if (!ok)
        throw std::runtime_error(why);
}

Window make(int d, int a, int b, int c, int e)
{
    Window w {};
    for (int value : {a, b, c, e})
        append(w, {d++ - 3, value, Pos(3, 1), Pos(12, 10)});
    return w;
}

int main()
{
    auto stable = make(9, 4, 3, 2, 1);
    require(complete(stable, 9), "complete forecasts");
    require(!choose(stable, 3).swap && !choose(stable, 3).probe.depth, "stable White");
    auto dark = make(9, -9, -8, -7, -5);
    require(choose(dark, 3).swap && !choose(dark, 3).probe.depth, "stable Black");

    auto lost = make(9, -20, -11, -5, 1);
    require(choose(lost, 5).swap, "three-vote Black with better floor");
    require(!choose(make(9, -20, -11, -5, 45), 5).swap, "do not ignore a large reversal");
    auto won = make(9, 15, 25, 4, -2);
    require(!choose(won, 5).swap, "a single defensible White commitment");
    won[0].white = Pos(1, 3);
    require(choose(won, 5).swap, "a reflected move is not the same move");

    auto hard = make(9, -24, 18, -30, 22);
    auto plan = choose(hard, 3);
    require(!plan.swap && plan.directFloor == -22 && plan.probe.depth == 7,
            "strict floor and closest pair");
    require(preferPair(plan, make(7, 1, -3, 2, -1), 9), "balanced pair beats both floors");
    require(!preferPair(plan, make(7, 1, -3, 2, -22), 9), "tie keeps direct choice");
    require(!preferPair(plan, make(7, 80, -3, 2, -1), 9), "opponent can take either side");
    require(!preferPair(plan, make(6, 1, -3, 2, -1), 9), "unequal nominal horizon");
    require(!choose(hard, 5).probe.depth, "no re-offer at stone five");
    require(!choose(make(6, -24, 18, -30, 22), 3).probe.depth, "no shallow probe");

    auto tie = make(9, -6, 6, -7, 20);
    tie[0].white = Pos(1, 3);
    tie[1].black = Pos(10, 12);
    require(choose(tie, 3).probe.black == Pos(10, 12), "newest ordered pair on tie");
    for (auto &s : tie)
        s.black = Pos::NONE;
    require(!choose(tie, 3).probe.depth, "missing PV reply");
    tie[2].black = tie[2].white;
    require(!choose(tie, 3).probe.depth, "pair cannot repeat a stone");

    auto gap = hard;
    gap[1].depth = 8;
    require(!complete(gap, 9), "skip depth");
    gap = hard;
    gap[1].score = VALUE_NONE;
    require(!complete(gap, 9), "sentinel");
    gap[1].score = VALUE_MATE_IN_MAX_PLY;
    require(!complete(gap, 9), "tactical mate");
    gap = hard;
    gap[1].white = Pos::PASS;
    require(!complete(gap, 9), "no pass");
    require(!complete(Window {}, 0), "zero complete depths");
    std::cout << "Swap2 reply synthetic decision checks passed.\n";
}
