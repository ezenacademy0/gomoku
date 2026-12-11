#pragma once
#include "gomoku.hpp"
#include <chrono>
#include <optional>
namespace gomoku {
// Expiration is UNKNOWN, never evidence that a stone is illegal.
std::optional<bool> legal_before(const Board&, Move, int color,
                                std::chrono::steady_clock::time_point stop);
}
