// SPDX-License-Identifier: GPL-3.0-or-later
// Independent checks for the pressure superset. No Rapfi runtime or opening data.
// Build: c++ -O2 -std=c++17 -IRapfi/search/ab tests/verify_standard_pressure.cpp -o pressure
#include "standardpressure.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <random>
#include <stdexcept>
#include <vector>

using namespace Search::AB::StandardProof;

namespace {
constexpr int Us = Geometry::Us, Them = Geometry::Them, Wall = Geometry::Wall;
constexpr int Axes[] = {1, 32, 31, 33};
constexpr int at(int x, int y) { return (x + 8) + 32 * (y + 8); }
std::vector<int> cells;
uint64_t windows = 0, snapshots = 0, checks = 0, hits = 0, stale = 0;
uint64_t adjacent = 0, newlyChecking = 0;

void require(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}

void clear(Geometry &g) {
    g.cell.fill(Wall);
    for (int p : cells) g.cell[p] = 0;
}

std::vector<int> vacancies(const Geometry &g) {
    std::vector<int> empty;
    for (int p : cells)
        if (!g.cell[p]) empty.push_back(p);
    return empty;
}

// Deliberately do NOT use threats(), changed(), or fixed five-cell windows.
// Place two actual stones, scan the complete resulting run, and insist the
// exact five contains both of them (and the marked center when requested).
bool run(const Geometry &g, int p, int c, int d, int i, int j) {
    int lo = 0, hi = 0;
    while (g.cell[p + (lo - 1) * d] == c) --lo;
    while (g.cell[p + (hi + 1) * d] == c) ++hi;
    return hi - lo == 4 && lo <= i && i <= hi && lo <= j && j <= hi;
}

bool makesFour(Geometry &g, int p, int c) {
    uint8_t old = g.cell[p];
    require(!old || old == c, "bad reference input");
    g.cell[p] = uint8_t(c);
    for (int d : Axes) {
        for (int j = -4; j <= 4; ++j) {
            int q = p + j * d;
            if (g.cell[q]) continue;
            g.cell[q] = uint8_t(c);
            bool yes = run(g, p, c, d, 0, j);
            g.cell[q] = 0;
            if (yes) {
                g.cell[p] = old;
                return true;
            }
        }
    }
    g.cell[p] = old;
    return false;
}

void exhaustiveLines() {
    Geometry g;
    // The two outside cells decide overlines. Marking the central stone
    // lets us isolate exactly the windows touched by one incremental update.
    for (int d : Axes) {
        clear(g);
        int p = at(7, 7);
        for (int code = 0; code < 59049; ++code) {
            int n = code;
            for (int i = -5; i <= 5; ++i) if (i) {
                g.cell[p + i * d] = uint8_t(n % 3);
                n /= 3;
            }
            for (int c : {Us, Them}) {
                g.cell[p] = uint8_t(c);
                MayFour changed;
                changed.changed(g, p, c);
                for (int i = -4; i <= 4; ++i) {
                    int a = p + i * d;
                    if (g.cell[a]) continue;
                    g.cell[a] = uint8_t(c);
                    bool yes = false;
                    for (int j = -4; j <= 4; ++j) {
                        int b = p + j * d;
                        if (g.cell[b]) continue;
                        g.cell[b] = uint8_t(c);
                        yes |= run(g, p, c, d, i, j);
                        g.cell[b] = 0;
                    }
                    g.cell[a] = 0;
                    require(changed.has(a) == yes, "incremental five-window mismatch");
                    ++windows;
                }
            }
        }
    }
}

void verify(Geometry &g, const FourPressure &pressure, bool exact = false) {
    for (int p : cells) {
        if (g.cell[p]) continue;
        for (int c : {Us, Them}) {
            bool expected = makesFour(g, p, c);
            bool observed = (c == Us ? pressure.us : pressure.them).has(p);
            require(observed || !expected, "missing potential four");
            require(!exact || observed == expected, "initial geometry mismatch");
            ++checks;
            hits += expected;
            stale += !expected && observed;
        }
    }
    ++snapshots;
}

// Replay the subtle mandatory-block case. We are already on the board
// *after* the attack. With no prior counter-four, any earlier placement
// that now makes this block a counter-four must be in changed(block).
void checkCountercheck(Geometry &g, int block, int c) {
    if (g.cell[block] || makesFour(g, block, c)) return;
    g.cell[block] = uint8_t(c);
    MayFour affected;
    affected.changed(g, block, c);
    for (int p : cells) {
        if (g.cell[p]) continue;
        g.cell[p] = uint8_t(c);
        bool actual = makesFour(g, block, c);
        g.cell[p] = 0;
        ++adjacent;
        newlyChecking += actual;
        require(affected.has(p) == actual, "missed new countercheck");
    }
    g.cell[block] = 0;
}

int put(Geometry &g, std::mt19937 &rng, int c) {
    unsigned first = rng() % cells.size();
    for (unsigned i = 0; i < cells.size(); ++i) {
        int p = cells[(first + i) % cells.size()];
        if (g.cell[p]) continue;
        g.cell[p] = uint8_t(c);
        bool terminal = false;
        for (int d : Axes) terminal |= run(g, p, c, d, 0, 0);
        if (!terminal) return p;
        g.cell[p] = 0;
    }
    return 0;
}

void histories() {
    std::mt19937 rng(0x8917a29u);
    for (int game = 0; game < 192; ++game) {
        Geometry g;
        clear(g);
        int start = 30 + 2 * (game % 76);
        for (int n = 0; n < start; ++n)
            require(put(g, rng, (n & 1) ? Them : Us) != 0, "cannot construct history");
        FourPressure initial;
        initial.initialize(g, vacancies(g));
        verify(g, initial, true);
        for (int c : {Us, Them}) {
            auto available = vacancies(g);
            for (int k = 0; k < 8; ++k)
                checkCountercheck(g, available[rng() % available.size()], c);
        }
        auto trunk = g.cell;
        for (int branch = 0; branch < 3; ++branch) {
            FourPressure press = initial;
            int root = put(g, rng, Us);
            if (!root) break;
            press.descend(g, root, 0);
            verify(g, press);
            for (int n = 0; n < 10; ++n) {
                int defense = put(g, rng, Them);
                if (!defense) break;
                // The previous attacker mask remains conservative immediately
                // after an enemy move, before updating both color masks.
                for (int p : cells)
                    if (!g.cell[p] && makesFour(g, p, Us))
                        require(press.us.has(p), "opponent created a missing attack");
                int attack = put(g, rng, Us);
                if (!attack) break;
                press.descend(g, attack, defense);
                if ((n + 1) % 2 == 0) verify(g, press);
            }
            g.cell = trunk;
            verify(g, initial, true);
        }
    }
}
} // namespace

int main() {
    for (int y = 0; y < 15; ++y)
        for (int x = 0; x < 15; ++x) cells.push_back(at(x, y));
    exhaustiveLines();
    histories();
    require(windows && snapshots && checks && hits && stale && adjacent && newlyChecking,
            "degenerate coverage");
    std::cout << "line candidates=" << windows << " snapshots=" << snapshots
              << " empty/color checks=" << checks << " real=" << hits
              << " harmless stale=" << stale << " block placements=" << adjacent
              << " new checks=" << newlyChecking << '\n';
}
