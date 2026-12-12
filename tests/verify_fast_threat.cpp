// SPDX-License-Identifier: GPL-3.0-or-later
// Replay every defense and both exact completions on a plain 15x15 board.
// Only the solver call (and separate low-level differential) uses the patch.
#include "fastthreat.h"
#include <array>
#include <chrono>
#include <random>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

namespace F = Search::AB::FastThreat;
namespace {
using Grid = std::array<uint8_t, 225>;
constexpr int Us = 1, Them = 2;
constexpr int dx[] = {1, 0, 1, 1}, dy[] = {0, 1, -1, 1};
unsigned long long replayed = 0, geometry = 0, negatives = 0;
void require(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}
int at(int x, int y) { return x < 0 || y < 0 || x >= 15 || y >= 15 ? -1 : x + 15 * y; }
void play(Grid &g, int p, int c) {
    require(p >= 0 && p < 225 && !g[p], "illegal witness");
    g[p] = uint8_t(c);
}
bool winning(const Grid &g, int p, int c, bool exact) {
    for (int axis = 0; axis < 4; ++axis) {
        int n = 1;
        for (int sign : {-1, 1}) {
            for (int i = sign; ; i += sign) {
                int q = at(p % 15 + dx[axis] * i, p / 15 + dy[axis] * i);
                if (q < 0 || g[q] != c) break;
                ++n;
            }
        }
        if (n == 5 || (!exact && n > 5)) return true;
    }
    return false;
}
bool danger(const Grid &g, int c, bool exact) {
    for (int i = 0; i < 225; ++i)
        if (!g[i] && winning(g, i, c, exact)) return true;
    return false;
}
void live(const Grid &g, bool exact) {
    for (int p = 0; p < 225; ++p)
        if (g[p]) require(!winning(g, p, g[p], exact), "prior terminal");
    require(!danger(g, Us, exact) && !danger(g, Them, exact), "hidden immediate");
}

void replay(Grid g, const F::Certificate &strategy, const F::Result &r, bool exact) {
    require(!r.stopped && r.move >= 0 && r.move < 225, "published interrupted result");
    live(g, exact);
    play(g, r.move, Us);
    live(g, exact);
    int first = 0, worst = 0;
    for (int d = 0; d < 225; ++d) {
        if (g[d]) continue;
        ++first;
        ++replayed;
        Grid next = g;
        play(next, d, Them);
        const auto &line = strategy.routes[d];
        play(next, line.attack, Us);
        require(!winning(next, line.attack, Us, exact), "unexpected terminal attack");
        require(!danger(next, Them, exact), "failed to stop a first check");
        if (line.block >= 0) {
            require(line.fork >= 0 && line.block < 225 && !next[line.block] &&
                    winning(next, line.block, Us, exact), "non-compulsory block");
            // If the defender plays elsewhere it cannot win immediately,
            // and the indicated legal square still completes a winning line.
            play(next, line.block, Them);
            play(next, line.fork, Us);
            require(!danger(next, Them, exact), "unanswered checking block");
            worst = 7;
        } else {
            require(line.block == -1 && line.fork == -1, "invalid direct fork");
            worst = std::max(worst, 5);
        }
        require(line.end1 != line.end2, "duplicate endpoint");
        for (int q : {line.end1, line.end2})
            require(q >= 0 && q < 225 && !next[q] && winning(next, q, Us, exact),
                    "missing exact completion");
    }
    require(r.defenses == first && r.bound == worst, "missing defense or wrong bound");
}

template<bool Exact>
void lowLevel() {
    F::Position<Exact> p;
    const int center = at(7, 7);
    for (int axis = 0; axis < 4; ++axis) {
        int step = dx[axis] + dy[axis] * 15;
        Grid g {};
        for (int state = 0; state < 59049; ++state) {
            int n = state;
            for (int i = -5; i <= 5; ++i) if (i) { g[center + i * step] = n % 3; n /= 3; }
            for (int c : {Us, Them}) {
                g[center] = c;
                require(p.load(g), "bad differential geometry");
                bool terminal = winning(g, center, c, Exact);
                require(p.terminal(F::pad(center), c) == terminal, "terminal mismatch");
                ++geometry;
                if (terminal) continue;
                int count = 0;
                std::array<bool, 225> candidates {};
                for (int i = -4; i <= 4; ++i) {
                    int q = center + i * step;
                    if (g[q]) continue;
                    g[q] = c;
                    int lo = 0, hi = 0;
                    while (g[center + (lo - 1) * step] == c) --lo;
                    while (g[center + (hi + 1) * step] == c) ++hi;
                    g[q] = 0;
                    bool yes = (Exact ? hi - lo == 4 : hi - lo >= 4) && lo <= i && i <= hi;
                    if (yes) { candidates[q] = true; ++count; }
                }
                auto raw = p.after(F::pad(center), c);
                require(bool(raw.a) == (count > 0) && bool(raw.b) == (count > 1), "fork count");
                if (raw.a) require(candidates.at(F::flat(raw.a)), "wrong first completion");
                if (raw.b) require(raw.b != raw.a && candidates.at(F::flat(raw.b)), "second gap");
            }
        }
    }
    F::Roots roots {};
    roots.fill(true);
    for (int c : {Us, Them}) for (int axis = 0; axis < 4; ++axis)
        for (int gap = 1; gap <= 4; ++gap) {
            Grid g {};
            int step = dx[axis] + dy[axis] * 15;
            for (int k = 0; k < 6; ++k) if (k != gap) g[center + (k-gap)*step] = c;
            require(winning(g, center, c, Exact) == !Exact, "six is rule dependent");
            if (!Exact) {
                require(!F::solve<Exact>(g, roots, [] { return false; }).bound, "hidden overline");
                ++negatives;
            }
            g[center] = c;
            require(p.load(g) && p.terminal(F::pad(center), c) == !Exact, "terminal overline");
        }
    // Two disjoint open threes. Any quiet root can neutralize at most one;
    // the other creates two immediate wins on the defender's first move.
    for (int shift = 0; shift < 6; ++shift) {
        Grid g {};
        for (int y : {2, 12})
            for (int x = 2 + shift; x <= 4 + shift; ++x) g[at(x,y)] = Them;
        for (int x : {1,3,7,10}) g[at(x,7)] = Us;
        live(g, Exact);
        auto r = F::solve<Exact>(g, roots, [] { return false; });
        require(!r.bound && !r.stopped && r.candidates > 0, "unavoidable counter-fork");
        ++negatives;
    }
}

template<bool Exact>
void solve(const Grid &g, int id, int target, bool restricted, int expected) {
    F::Roots mask {};
    if (restricted) mask.at(target) = true;
    else mask.fill(true);
    F::Certificate witness;
    auto stop = [] { return false; };
    const auto r = F::solve<Exact>(g, mask, stop, &witness);
    if (expected) require(r.move == target && r.bound == expected, "entry signature changed");
    if (r.bound) {
        require(mask.at(r.move), "illegal root");
        replay(g, witness, r, Exact);
        auto clipped = F::solve<Exact>(g, mask, stop, nullptr, r.probes - 1);
        require(!clipped.bound && clipped.stopped && clipped.move < 0, "partial proof escaped");
    } else require(r.move < 0, "move without proof");
    const auto expired = F::solve<Exact>(g, mask, [] { return true; });
    require(expired.stopped && !expired.bound && expired.move < 0, "expired proof");
    std::cout << "{\"id\":" << id << ",\"rule\":" << int(Exact) << ",\"mode\":\""
              << (expected ? "entry" : restricted ? "target" : "any") << "\",\"move\":" << r.move
              << ",\"bound\":" << r.bound << ",\"defenses\":" << r.defenses
              << ",\"probes\":" << r.probes << ",\"candidates\":" << r.candidates
              << ",\"stopped\":" << int(r.stopped) << "}\n";
}
// Synthetic workload only. Draw real alternating moves but exclude any move
// forming an uncontested four or five; this intentionally stresses the search
// past its immediate-win guard. No engine evaluation is used in construction.
Grid ordinaryBoard(int n, std::mt19937 &rng) {
    Grid g {};
    for (int step = 0; step < n; ++step) {
        int first = rng() % 225;
        int c = (step % 2 == n % 2) ? Us : Them;
        bool found = false;
        for (int i = 0; i < 225; ++i) {
            int p = (first + i) % 225;
            if (g[p]) continue;
            g[p] = c;
            bool reject = false;
            for (int axis = 0; axis < 4; ++axis) for (int begin = -4; begin <= 0; ++begin) {
                int own = 0, enemy = 0;
                for (int k = begin; k < begin + 5; ++k) {
                    int q = at(p % 15 + dx[axis] * k, p / 15 + dy[axis] * k);
                    if (q < 0) { ++enemy; break; }
                    own += g[q] == c;
                    enemy += g[q] && g[q] != c;
                }
                if (own >= 4 && !enemy) reject = true;
            }
            if (!reject) { found = true; break; }
            g[p] = 0;
        }
        require(found, "ordinary board exhausted");
    }
    live(g, false);
    return g;
}

template<bool Exact>
void workload(const Grid &g, int n, int id) {
    F::Roots allowed {};
    allowed.fill(true);
    auto stop = [] { return false; };
    const auto begin = std::chrono::steady_clock::now();
    auto r = F::solve<Exact>(g, allowed, stop);
    const auto end = std::chrono::steady_clock::now();
    auto ns = std::chrono::duration_cast<std::chrono::nanoseconds>(end - begin).count();
    if (r.bound) {
        F::Certificate witness;
        auto recorded = F::solve<Exact>(g, allowed, stop, &witness);
        require(r.move == recorded.move && r.bound == recorded.bound && r.probes == recorded.probes,
                "instrumentation changed result");
        replay(g, witness, recorded, Exact);
    }
    std::cout << "{\"id\":" << id << ",\"stones\":" << n << ",\"rule\":" << int(Exact)
              << ",\"probes\":" << r.probes << ",\"candidates\":" << r.candidates
              << ",\"bound\":" << r.bound << ",\"stopped\":" << int(r.stopped)
              << ",\"ns\":" << ns << "}\n";
}
}  // namespace

int main(int argc, char **argv) {
    if (argc == 2 && std::string(argv[1]) == "--ordinary") {
        std::mt19937 rng(0xE2A39014u);
        for (int n : {16, 25, 42, 61, 86, 115})
            for (int k = 0; k < 64; ++k) {
                Grid g = ordinaryBoard(n, rng);
                if (k % 2) { workload<true>(g,n,k); workload<false>(g,n,k); }
                else { workload<false>(g,n,k); workload<true>(g,n,k); }
            }
        std::cerr << "ordinary=384 dual-rule evaluations=768 defenses replayed=" << replayed << '\n';
        return 0;
    }
    bool claims = argc == 2 && std::string(argv[1]) == "--claims";
    if (!claims) { lowLevel<true>(); lowLevel<false>(); }
    int count = 0;
    for (std::string line; std::getline(std::cin, line); ) {
        std::istringstream in(line);
        int id, rule, target, n;
        require(bool(in >> id >> rule >> target >> n) && (rule == 0 || rule == 1)
                && target >= 0 && target < 225 && n >= 0 && n <= 225, "input format");
        Grid g {};
        for (int i = 0; i < n; ++i) {
            int p;
            require(bool(in >> p), "truncated history");
            int c = (i % 2 == n % 2) ? Us : Them;
            play(g, p, c);
            require(!winning(g, p, c, rule), "terminal history");
        }
        int bound = 0;
        if (claims) require(bool(in >> bound) && (bound == 5 || bound == 7), "missing bound");
        std::string extra;
        require(!(in >> extra), "trailing data");
        for (int restricted = claims; restricted <= 1; ++restricted) {
            if (rule) solve<true>(g, id, target, restricted, bound);
            else solve<false>(g, id, target, restricted, bound);
        }
        ++count;
    }
    require(count > 0, "empty input");
    std::cerr << "positions=" << count << " geometry=" << geometry << " negatives=" << negatives
              << " individual defenses replayed=" << replayed << '\n';
}
