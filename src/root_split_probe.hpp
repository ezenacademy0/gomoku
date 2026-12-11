#pragma once
#include "gomoku.hpp"
#include <cstdint>
#include <vector>
namespace gomoku {
struct RootProbe {
    Move move;int depth=0,score=0,team=1;std::uint64_t nodes=0;
    std::vector<int> ordered_scores; // full exact vector only for exact-probe mode
    bool returned_by_guard=false;
};
RootProbe root_split_probe(const Board&,int side,int budget_ms,int threads,int fixed_depth,bool stock=false);
inline constexpr int standard_iteration_ceiling(bool enabled,int budget_ms) {
    return enabled && budget_ms>=2000 ? 16 : 10;
}
// Ordinary Standard only. The opt-in raises an iteration ceiling, never a deadline
// or fixed-depth target, when at least 2s remains after the protocol guard.
Move choose_standard_threaded_move(const Board&,int side,int budget_ms,int request,bool deep_search=false);
}
