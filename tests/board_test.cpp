#include "gomoku.hpp"
#include <cstdlib>
#include <iostream>
#include <initializer_list>
#include <vector>
using namespace gomoku;

namespace {
int checks=0;
void check(bool cond,const char* name) {
    ++checks; if (!cond) { std::cerr<<"FAILED: "<<name<<'\n'; std::exit(1); }
}
Board made(Rule r, std::initializer_list<Move> black,
           std::initializer_list<Move> white={}) {
    Board b(15,r);
    for (auto m:black) b.set(m,1);
    for (auto m:white) b.set(m,2);
    return b;
}
Move rotate(Move p,int mode) {
    if (mode&4) p.x=14-p.x;
    for (int i=0;i<(mode&3);++i) p={14-p.y,p.x};
    return p;
}
void all_symmetries(const Board& original,Move m,bool legal,bool win,const char* msg) {
    for(int s=0;s<8;++s) {
        Board b(15,original.rule);
        for (int y=0;y<15;++y) for (int x=0;x<15;++x)
            b.set(rotate({x,y},s),original.at(x,y));
        const auto before=b.cells;
        Move p=rotate(m,s);
        check(b.legal(p,1)==legal,msg); check(b.wins(p,1)==win,msg);
        check(b.cells==before,"queries must not mutate");
    }
}
}

int main() {
    Move m{7,7};
    auto four=made(Rule::Freestyle,{{3,7},{4,7},{5,7},{6,7}});
    check(four.legal(m,1) && four.wins(m,1),"five wins");
    for(auto r:{Rule::Freestyle,Rule::Standard,Rule::Renju,Rule::Caro}) {
        auto b=four; b.rule=r; b.set({8,7},1);
        check(b.wins(m,1)==(r==Rule::Freestyle),"overline is variant-dependent");
        check(b.legal(m,1)==(r!=Rule::Renju),"overline illegality only for renju black");
        for(auto& c:b.cells) if(c==1) c=2;
        check(b.legal(m,2),"white overline is legal");
        check(b.wins(m,2)==(r==Rule::Renju || r==Rule::Freestyle),"white overline outcome");
    }
    auto b=four; b.rule=Rule::Caro; b.set({2,7},2); b.set({8,7},2);
    all_symmetries(b,m,true,false,"completely blocked caro five");
    b.set({8,7},0);
    all_symmetries(b,m,true,true,"one blocked end caro five");
    auto edge=made(Rule::Caro,{{0,4},{1,4},{2,4},{3,4}},{{5,4}});
    all_symmetries(edge,{4,4},true,true,"edge is not a blocking opponent");
    auto invalid=made(Rule::Renju,{{7,7}});
    for (Move bad:std::vector<Move>{{-1,0},{15,2},{9,15},m}) {
        check(!invalid.legal(bad,1) && !invalid.wins(bad,2),"off board or occupied");
    }
    check(!invalid.legal({2,2},0) && !invalid.wins({2,2},3),"invalid colors");
    auto three=made(Rule::Renju,{{6,7},{8,7},{7,6},{7,8}});
    all_symmetries(three,m,false,false,"real double three");
    three.set({5,7},2);
    all_symmetries(three,m,true,false,"blocked triple is a pseudo-three");
    auto d4=made(Rule::Renju,{{5,7},{6,7},{8,7},{7,5},{7,6},{7,8}});
    all_symmetries(d4,m,false,false,"double four");
    auto same=made(Rule::Renju,{{4,7},{6,7},{8,7},{10,7}});
    all_symmetries(same,m,false,false,"two distinct fours on one axis");
    auto single=made(Rule::Renju,{{5,7},{6,7},{8,7}});
    all_symmetries(single,m,true,false,"both ends of same four count once");
    auto cross=made(Rule::Renju,{{3,7},{4,7},{5,7},{6,7},{7,4},{7,5},{7,6},{7,8},{7,9}});
    all_symmetries(cross,m,true,true,"exact-five trumps crossing overline");
    // Only rightward extension of horizontal triple yields a straight four.
    // That extension is itself a vertical overline; the original move is legal.
    auto fake=made(Rule::Renju,{{6,7},{8,7},{7,6},{7,8},
                                  {9,4},{9,5},{9,6},{9,8},{9,9}},{{4,7}});
    all_symmetries(fake,m,true,false,"pseudo-three: extension hits overline");
    auto rec=made(Rule::Renju,{{6,7},{8,7},{7,6},{7,8},
                                 {9,6},{9,8},{8,6},{10,8}},{{4,7}});
    all_symmetries(rec,m,true,false,"pseudo-three: extension hits forbidden double-three");
    rec.set(m,1);
    all_symmetries(rec,{9,7},false,false,"actual double-three at recursive extension");
    auto diag=made(Rule::Standard,{{0,4},{1,3},{2,2},{3,1}});
    check(diag.wins({4,0},1),"boundary anti-diagonal");
    std::cout<<"board tests: "<<checks<<" checks passed\n";
}
