// SPDX-License-Identifier: GPL-3.0-or-later
// Literal, engine-independent minimax. All legal moves, no forcing shortcut.
#pragma once

#include <algorithm>
#include <array>
#include <cstdint>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace LiteralTail {
using Grid = std::array<uint8_t,225>;
inline void require(bool condition) {
    if (!condition) throw std::runtime_error("tail mismatch or malformed fixture");
}

struct Reference {
    Grid g;
    bool exact;
    std::vector<int> holes;
    std::unordered_map<std::string, int> memo;
    uint64_t replies = 0;

    Reference(const Grid &b, bool e) : g(b), exact(e) {
        for (int p = 0; p < 225; ++p) if (!g[p]) holes.push_back(p);
    }

    bool winning(int p) const {
        const int x = p%15, y = p/15;
        if (!g[p]) return false;
        for (const auto &step : std::array<std::array<int,2>,4>{{{0,1},{1,0},{-1,1},{1,1}}}) {
            int n = 1;
            for (int s : {-1,1}) {
                int i=x, j=y;
                for (;;) {
                    i += step[0]*s;
                    j += step[1]*s;
                    if (i<0 || i>=15 || j<0 || j>=15 || g[i+15*j]!=g[p]) break;
                    ++n;
                }
            }
            if (n==5 || (!exact && n>5)) return true;
        }
        return false;
    }
    bool terminal() const {
        for (int i=0; i<225; ++i) if (winning(i)) return true;
        return false;
    }
    int move(int p, int color) {
        require(g[p]==0);
        g[p] = uint8_t(color);
        ++replies;
        int v = 99;
        if (!winning(p)) {
            v = -search(3-color);
            v += v>0 ? -1 : v<0 ? 1 : 0;
        }
        g[p] = 0;
        return v;
    }
    int search(int color) {
        std::string key;
        key.reserve(holes.size());
        for (int p : holes) key += char(g[p]);  // Every variable cell, all others fixed.
        auto hit = memo.find(key);
        if (hit!=memo.end()) return hit->second;
        int best = -200;
        for (int p : holes) if (!g[p]) best = std::max(best,move(p,color));
        return memo[key] = best == -200 ? 0 : best;
    }
};

inline int distance(int score) {
    return score>0 ? 100-score : score<0 ? -100-score : 0;
}
} // namespace LiteralTail
