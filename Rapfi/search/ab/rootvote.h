/*
 * Gomoku/Rapfi derivative, 2026-12-12. See AUTHORS and Copying.txt.
 * SPDX-License-Identifier: GPL-3.0-or-later
 */
#pragma once

#include "../../core/pos.h"
#include "../../core/types.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <vector>

namespace Search::AB {

struct RootBallot
{
    Pos   move;
    Value score;
    int   depth;
};

// Workers have joined. Preserve a shortest positive mate, prefer a scored
// alternative over a losing line, and delay mate when every line loses.
// In particular the last worker reporting a negative mate cannot overwrite
// a non-losing PV merely because it completed last in the iteration order.
inline size_t chooseRootBallot(const std::vector<RootBallot> &ballots)
{
    size_t best = 0;
    int    bestClass = -1;
    int    minimum   = VALUE_INFINITE;
    auto classify = [](const RootBallot &b) {
        if (b.depth <= 0 || int(b.move) <= 0 || int(b.move) >= FULL_BOARD_CELL_COUNT
            || b.score < -VALUE_MATE || b.score > VALUE_MATE)
            return -1;  // includes VALUE_NONE, VALUE_BLOCKED and infinite bounds
        if (b.score >= VALUE_MATE_IN_MAX_PLY)
            return 2;
        return b.score <= VALUE_MATED_IN_MAX_PLY ? 0 : 1;
    };

    for (size_t i = 0; i < ballots.size(); ++i) {
        const auto &b = ballots[i];
        const int   kind = classify(b);
        if (kind < 0)
            continue;
        if (kind == 1 && b.score < minimum)
            minimum = b.score;
        if (kind > bestClass || (kind == bestClass && b.score > ballots[best].score)) {
            best = i;
            bestClass = kind;
        }
    }

    // If no worker finished a scored iteration, preserve the main fallback.
    if (bestClass != 1)
        return best;

    // The baseline's +15 weighting is kept, but neither a missing score nor
    // a mate sentinel should set the floor of the ordinary evaluation range.
    std::array<int64_t, FULL_BOARD_CELL_COUNT> votes {};
    for (const auto &b : ballots)
        if (classify(b) == 1)
            votes[b.move] += int64_t(int(b.score) - minimum + 15) * b.depth;

    // Only compare complete totals, then depth and score. Preserve input
    // order (main thread first) on exact ties.
    int64_t highest = -1;
    for (size_t i = 0; i < ballots.size(); ++i) {
        const auto &b = ballots[i];
        if (classify(b) != 1)
            continue;
        const auto w = votes[b.move];
        const auto &prior = ballots[best];
        if (w > highest
            || (w == highest && (b.depth > prior.depth
                                 || (b.depth == prior.depth && b.score > prior.score)))) {
            best = i;
            highest = w;
        }
    }
    return best;
}

}  // namespace Search::AB
