// SPDX-License-Identifier: GPL-3.0-or-later
// Compare the finite solver to an independent, literal minimax.
#include "../Rapfi/search/ab/tailoracle.h"
#include "tail_reference.h"
#include <iostream>

namespace {
using namespace LiteralTail;
using Search::AB::Tail::Solver;
bool never() { return false; }

Grid stripe() {
    Grid g {};
    for (int p=0;p<225;++p) g[p] = (p%15 + 2*(p/15))%4 < 2 ? 1 : 2;
    return g;
}
uint32_t seed = 0x83032d1u;
uint32_t sample() {
    seed ^= seed<<13;
    seed ^= seed>>17;
    seed ^= seed<<5;
    return seed;
}
int any(const Grid &g, int c) {
    for (;;) {
        int p = int(sample()%225);
        if (g[p]==c) return p;
    }
}
Grid fixture(int holes, int changes) {
    Grid b = stripe();
    for (int n=0;n<changes;++n) {
        int x=any(b,1), y=any(b,2);
        std::swap(b[x],b[y]);
        if (Reference(b,false).winning(x) || Reference(b,false).winning(y)) std::swap(b[x],b[y]);
    }
    for (int n=0;n<holes;++n) b[any(b,1+n%2)] = 0;
    return b;
}

int positions = 0, outcomes[3] {}, deep = 0, longWin = 0, longLoss = 0;
uint64_t replies = 0;
void compare(const Grid &g, bool exact) {
    Reference oracle(g,exact);
    require(!oracle.terminal());
    int side = oracle.holes.size()%2 ? 1 : 2;
    const int score = oracle.search(side);
    const int distance = score>0 ? 100-score : score<0 ? -100-score : 0;
    for (int run=0;run<2;++run) {
        auto pref=oracle.holes;
        if (run) {
            std::reverse(pref.begin(),pref.end());
            pref.insert(pref.end(),{-5,225,oracle.holes[0]});
        }
        auto sol = Solver().solve(g,exact,pref,never);
        require(sol.cell>=0 && sol.cell<225 && g[sol.cell]==0 && sol.distance==distance
                && oracle.move(sol.cell,side)==score && sol.visits>0);
    }
    ++positions;
    ++outcomes[distance>0 ? 0 : distance<0 ? 1 : 2];
    deep += distance>1 || distance < -2;
    longWin += distance>1;
    longLoss += distance < -2;
    replies += oracle.replies;
}
} // namespace

int main() {
    auto edge = stripe();
    for (int p = 0;p<6;++p) edge[p]=1;
    edge[1]=0;
    edge[8]=edge[12]=2;
    // Filling B1 makes a six, not a five, and no other line wins.
    compare(edge,true);
    compare(edge,false);
    require(Solver().solve(edge,true,{},never).distance==0);
    require(Solver().solve(edge,false,{},never).distance==1);

    // Exercise early terminal, unsupported size, malformed color, parity, and cancellation.
    auto invalid=edge;
    invalid[1]=1;
    invalid[17]=0;
    require(Reference(invalid,false).terminal() && !Reference(invalid,true).terminal());
    auto overline=Solver().solve(invalid,true,{},never);
    require(overline.cell==17 && overline.distance==0);
    require(Solver().solve(invalid,false,{},never).cell==-1);
    invalid[17]=3;
    require(Solver().solve(invalid,true,{},never).cell==-1);
    invalid=edge;
    invalid[0]=2;
    require(Solver().solve(invalid,true,{},never).cell==-1);
    require(Solver().solve(stripe(),true,{},never).cell==-1);
    require(Solver().solve(fixture(15,10),true,{},never).cell==-1);
    auto tail=fixture(14,12);
    for (int limit : {1,3,9,16,17}) {
        int calls=0;
        auto stop=[&]() { return ++calls>=limit; };
        auto s=Solver().solve(tail,true,{},stop);
        require(s.cell==-1 && s.distance==Search::AB::Tail::Unknown);
    }
    auto full=Solver().solve(tail,true,{},never);
    require(full.cell>=0 && !tail[full.cell]);

    bool interrupted = false;
    for (int i=0;i<64 && !interrupted;++i) {
        const auto b=fixture(14,6+i);
        const auto solved=Solver().solve(b,true,{},never);
        if (solved.visits<256) continue;
        int scans=0;
        auto abortAtNode256=[&]() { return ++scans>=19; };
        const auto cut=Solver().solve(b,true,{},abortAtNode256);
        require(scans==19 && cut.cell==-1 && cut.distance==Search::AB::Tail::Unknown);
        interrupted = true;
    }
    require(interrupted);

    for (int n=1;n<=9;++n)
        for (int j=0;j<20;++j) {
            const Grid b=fixture(n,8+2*j);
            compare(b,true);
            compare(b,false);
        }
    // A nonterminal full board with holes can favor obvious tactical cases.
    // Separately move stones *after* placing eight holes. Compare every board
    // in this deterministic stretch, not just positions producing deep mates.
    seed=0x83032d1u;
    for (int n=0;n<800;++n) {
        Grid b=fixture(8,10);
        for (int j=0;j<70;++j) {
            int x=any(b,1), y=any(b,2);
            std::swap(b[x],b[y]);
            if (Reference(b,false).winning(x) || Reference(b,false).winning(y))
                std::swap(b[x],b[y]);
        }
        compare(b,true);
        compare(b,false);
    }
    std::cout << "Exact checks: " << positions << " positions x two root orders, "
              << replies << " literal child checks; W/L/D " << outcomes[0]
              << '/' << outcomes[1] << '/' << outcomes[2]
              << ", nontrivial mates " << deep << ".\n";
    require(outcomes[0] && outcomes[1] && outcomes[2] && deep && longWin && longLoss);
}
