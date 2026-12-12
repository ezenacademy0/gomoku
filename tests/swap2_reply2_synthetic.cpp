// SPDX-License-Identifier: GPL-3.0-or-later
// No evaluator, no process and no game. Exercise the production policy directly.
#include "search/swap2reply.h"

#include <iostream>
#include <stdexcept>

using namespace Search::Swap2Reply;

void need(bool ok, const char *why)
{
    if (!ok)
        throw std::runtime_error(why);
}

Window window(int d, int a, int b, int c, int e)
{
    Window w {};
    for (int v : {a, b, c, e})
        append(w, {d++ - 3, v, Pos(3, 1), Pos(12, 8)});
    return w;
}

int main()
{
    auto v = window(10, 40, 45, 41, 25);
    need(!audit(v, 10), "stable commitment");
    v[0].move = Pos(1, 3);
    need(audit(v, 10), "a reflected best move is still a different commitment");
    need(!audit(v, 9), "missing depth");
    auto invalid = v;
    invalid[0].score = VALUE_MATE_IN_MAX_PLY;
    need(!audit(invalid, 10), "never trust tactical data");
    invalid = v;
    invalid[1].move = Pos::PASS;
    need(!audit(invalid, 10), "no pass");
    need(audit(window(10, -1, 3, 8, 7), 10), "unstable sign");
    need(!audit(window(5, -1, 3, 8, 7), 5), "not enough history to lock");

    auto safe = price(v, window(9, -42, -50, -30, -25));
    need(!safe.swap && safe.whiteFloor == 25 && safe.blackFloor == -50, "payoff conversion");
    need(!mayGenerate(safe, 3, 10), "never give away the choice for a safe direct floor");
    auto wrongWhite = price(v, window(9, 90, 70, 80, -25));
    need(wrongWhite.swap && wrongWhite.whiteFloor == -90 && wrongWhite.blackFloor == -45,
         "the selected W6 is not the entire original frontier");
    need(!mayGenerate(wrongWhite, 5, 10), "no re-offer at H5");
    need(!mayGenerate(wrongWhite, 3, 6), "too shallow for confirmation");
    need(mayGenerate(wrongWhite, 3, 10), "both observed floors at risk");
    need(generatorDepth(10) == 5 && generatorDepth(26) == 13, "bounded proposal");
    auto good = window(8, 7, -12, -11, 9);
    need(accept(wrongWhite, good, 3, 10), "strict improvement");
    need(!accept(wrongWhite, good, 5, 10), "final chooser at H5");
    need(!accept(wrongWhite, window(8, 1, -45, 4, 13), 3, 10), "tie declines");
    need(!accept(wrongWhite, window(8, 50, -2, 4, 13), 3, 10), "one outlier declines");
    need(!accept(wrongWhite, window(7, 1, -2, 4, 13), 3, 10), "partial confirmation");
    need(!accept(wrongWhite, window(8, 1, -2, 4, VALUE_NONE), 3, 10), "bad confirmation");
    auto nativeBlack = window(10, 50, 45, 40, -1);
    auto correction = price(nativeBlack, window(9, -50, -45, -40, 1));
    need(!correction.swap, "three votes and stronger floor for White");
    auto tied = price(nativeBlack, window(9, -50, -45, 60, 2));
    need(tied.swap, "two votes cannot overturn native");
    auto uneven = window(10, -5, -4, -3, -1);
    uneven[0].move = Pos(8, 12);
    auto locked = price(uneven, window(9, -50, 4, 3, 1));
    need(locked.whiteFloor == -4 && locked.blackFloor == -50 && locked.swap,
         "old different White is not a payoff of the committed move");

    need(residual(20000, 7250, 15, 20000) == 12735, "one turn");
    need(residual(20000, 7250, 15, 12735) == 12734, "strictly monotone at same millisecond");
    need(residual(20000, 19946, 15, 100) < 40, "stop before budget exhausted");
    need(residual(20000, 20001, 15, 100) < 0, "signed expiry");
    std::cout << "Swap2 reply v2 controller, legal phases, floors and clock passed.\n";
}
