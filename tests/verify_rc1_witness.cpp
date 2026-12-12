// SPDX-License-Identifier: GPL-3.0-or-later
// RC1, standalone source-only adversarial checks. No game logs or engine binaries.
// c++ -std=c++17 -O2 -I Rapfi/search/ab tests/verify_rc1_witness.cpp -o check-rc1
#include "standardpressure.h"
#include "tailoracle.h"
#include <cstdint>
#include <iostream>
#include <stdexcept>

namespace {
using namespace Search::AB::StandardProof;

void require(bool ok, const char *why) {
    if (!ok) throw std::runtime_error(why);
}
constexpr int sq(int x, int y) { return 32 * (y + 8) + x + 8; }
Geometry empty() {
    Geometry g;
    g.cell.fill(Geometry::Wall);
    for (int y=0; y<15; ++y)
        for (int x=0; x<15; ++x) g.cell[sq(x,y)] = 0;
    return g;
}

// A defender point not flagged on the old board can become a counter-four
// when the forced block is included. One or both apparent ends can overline.
void delayed(int d, int side) {
    Geometry g=empty();
    const int b=sq(7,7), p=b+d; // mandatory block and earlier defensive move
    g.cell[b-2*d]=g.cell[b-d]=side;
    require(!g.threats(p,side).one,"not an initially quiet defender");
    g.cell[b]=side;
    MayFour fresh;
    fresh.changed(g,b,side);
    require(fresh.has(p),"missed countercheck at mandatory block");
    auto both=g.threats(p,side);
    const int a=b-3*d, z=b+2*d;
    require((both.one==a && both.two==z) || (both.one==z && both.two==a),
            "expected distinct replies");
    g.cell[b+3*d]=side;
    auto one=g.threats(p,side);
    require(one.one==a && !one.two,"six is not a second winning point");
    g.cell[b-4*d]=side;
    require(!g.threats(p,side).one,"both endpoints overline");
}

// Independent reference: actually fill two distinct vacancies and count the
// contiguous span through the changed stone. No use of geometry.threats() to
// decide whether a mask bit is required. All ten neighboring cells vary.
uint64_t states=0, pairs=0;
void exhaust(int b, int d, int side) {
    Geometry g=empty();
    int n=0, slots[10], count=1;
    for (int t=-5; t<=5; ++t)
        if (t && !g.cell[b+t*d]) { slots[n++]=t; count*=3; }
    g.cell[b]=side;
    for (int k=0; k<count; ++k) {
        int key=k;
        for (int i=0; i<n; ++i) {
            g.cell[b+slots[i]*d]=key%3;
            key/=3;
        }
        MayFour m;
        m.changed(g,b,side);
        ++states;
        for (int i=-4; i<4; ++i) {
            int p=b+i*d;
            if (g.cell[p]) continue;
            for (int j=i+1; j<=4; ++j) {
                int q=b+j*d;
                if (g.cell[q]) continue;
                g.cell[p]=g.cell[q]=side;
                int lo=0,hi=0;
                while (g.cell[b+(lo-1)*d]==side) --lo;
                while (g.cell[b+(hi+1)*d]==side) ++hi;
                g.cell[p]=g.cell[q]=0;
                if (hi-lo!=4 || i<lo || j>hi) continue;
                ++pairs;
                require(m.has(p) && m.has(q),"new exact-five pair missing from pressure");
            }
        }
    }
}

void alternateDraw() {
    using namespace Search::AB::Tail;
    Grid g {};
    // Every five-window starts with at least two stones of each colour.
    // Removing opposite corners never touches a window twice.
    for (int i=0; i<225; ++i)
        g[i]=((i%15+2*(i/15))%4 < 2) ? 1 : 2;
    g[0]=g[224]=0;
    for (bool exact : {false,true}) {
        auto noStop=[] { return false; };
        auto hi=Solver().solve(g,exact,{224},noStop);
        auto lo=Solver().solve(g,exact,{0},noStop);
        require(hi.cell==224 && lo.cell==0 && !hi.distance && !lo.distance,
                "draw chose outside the preferred eligible root");
    }
}
} // namespace

int main() {
    for (int d : {1,32,31,33}) for (int side : {1,2}) {
        delayed(d,side);
        for (int b : {sq(7,7),sq(0,0),sq(14,0),sq(0,14),sq(14,14)})
            exhaust(b,d,side);
    }
    require(states>=8*59049 && pairs>0,"insufficient coverage");
    alternateDraw();
    std::cout << "RC1: " << states << " line states, " << pairs
              << " required pressure pairs; endpoint and alternate draw checks passed.\n";
}
