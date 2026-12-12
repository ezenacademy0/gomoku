// Standalone differential test for StandardProof's exact-five and fork detector.
// Build: c++ -std=c++17 -O2 -IRapfi/search/ab verify_standard_geometry.cpp -o geometry
#include "standardgeometry.h"

#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <random>
#include <stdexcept>

using Search::AB::StandardProof::Geometry;

namespace {
constexpr int square(int x, int y) { return (x + 8) + 32 * (y + 8); }

void clear(Geometry &g) {
    g.cell.fill(Geometry::Wall);
    for (int y = 0; y < 15; ++y)
        for (int x = 0; x < 15; ++x)
            g.cell[square(x, y)] = 0;
}

// Reference deliberately enumerates the 20 five-cell windows containing p,
// rather than using the engine's runs-to-the-first-gap algorithm.
void compare(const Geometry &g, int p, int c) {
    bool five = false;
    std::array<int, 20> squares {};
    int count = 0;
    for (int d : {1, 32, 31, 33}) {
        for (int i = -4; i <= 0; ++i) {
            if (g.cell[p + (i - 1) * d] == c || g.cell[p + (i + 5) * d] == c)
                continue; // a longer contiguous string is not an exact five
            int missing = 0, gap = 0;
            for (int j = i; j < i + 5; ++j) {
                int q = p + j * d;
                if (q == p || g.cell[q] == c) continue;
                if (g.cell[q]) { missing = 9; break; }
                ++missing;
                gap = q;
            }
            if (!missing) five = true;
            if (missing == 1
                && std::find(squares.begin(), squares.begin() + count, gap) == squares.begin() + count)
                squares[count++] = gap;
        }
    }
    auto t = g.threats(p, c);
    auto contains = [&](int q) {
        return std::find(squares.begin(), squares.begin() + count, q) != squares.begin() + count;
    };
    if (g.exactFive(p, c) != five || bool(t.one) != (count >= 1) || bool(t.two) != (count >= 2)
        || (t.one && !contains(t.one)) || (t.two && (t.one == t.two || !contains(t.two))))
        throw std::runtime_error("exact-five differential mismatch");
}
} // namespace

int main() {
    Geometry g;
    unsigned checks = 0;
    // Ten cells around an empty center: every ternary state, direction, and side.
    for (int d : {1, 32, 31, 33}) {
        clear(g);
        int p = square(7, 7);
        for (int state = 0; state < 59049; ++state) {
            int v = state;
            for (int i = -5; i <= 5; ++i) if (i) {
                g.cell[p + i * d] = v % 3;
                v /= 3;
            }
            for (int c : {1, 2}) {
                compare(g, p, c);
                ++checks;
            }
        }
    }
    // Intersecting lines, board edges, overlines and corners. The center stone
    // may be hypothetical or just placed; both calls must give the same answer.
    std::mt19937 random(0x769cc13u);
    for (int k = 0; k < 20000; ++k) {
        clear(g);
        int p = square(random() % 15, random() % 15);
        for (int d : {1, 32, 31, 33})
            for (int i = -5; i <= 5; ++i) if (i && g.cell[p + i * d] != Geometry::Wall)
                g.cell[p + i * d] = random() % 3;
        for (int c : {1, 2}) {
            g.cell[p] = 0;
            compare(g, p, c);
            g.cell[p] = c;
            compare(g, p, c);
            checks += 2;
        }
    }
    std::cout << "Standard exact-five geometry: " << checks << " comparisons passed.\n";
}
