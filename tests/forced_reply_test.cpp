#include "../src/forced_reply.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <iostream>
#include <stdexcept>
using namespace gomoku;
using namespace gomoku::forced_reply;
namespace {
void expect(bool b,const char* s){if(!b)throw std::runtime_error(s);}
Move trans(Move m,int r){if(r&1)m.x=14-m.x;if(r&2)std::swap(m.x,m.y);if(r&4)m.y=14-m.y;return m;}
bool same(Move a,Move b){return a.x==b.x&&a.y==b.y;}
const std::vector<Move> game1={{7,7},{7,5},{5,5},{6,6},{5,7},{6,8},{6,7},{4,7},{5,6},{5,8},{7,8},{8,9},{4,5},{3,4},{7,10},{7,9},{2,5},{3,5},{6,4},{7,3},{3,6},{5,4},{2,8},{2,6},{8,7},{9,7},{6,9},{5,10},{4,4},{10,6},{8,8},{9,5},{4,6},{3,7},{4,3},{4,2},{8,4},{10,5}}; // recorded moves before ply 39
const std::vector<Move> game2={{7,7},{7,6},{6,5},{6,8},{8,5},{8,8},{7,5},{5,5},{9,6},{10,7},{9,5},{10,5},{9,3},{9,4},{8,4},{6,6},{8,3},{8,6},{7,3}}; // recorded moves before ply 20
}
int main(){
    for(int fixture=0;fixture<2;++fixture){
        int c=fixture?2:1;
        const auto& hist=fixture?game2:game1;
        Move played=fixture?Move{5,6}:Move{8,5};
        for(int r=0;r<8;++r){
            Board b;int i=0;for(auto m:hist)b.set(trans(m,r),1+(i++%2));
            auto t=Time::now(); Probe p{t+std::chrono::milliseconds(120)};
            expect(p.poisoned(b,trans(played,r),c),"missing actual trap proof");
            if(r==0){auto dt=std::chrono::duration_cast<std::chrono::microseconds>(Time::now()-t).count();std::cout<<"game "<<fixture+1<<" proof_us="<<dt<<"\n";}
            if(r==0||r==3){
                const Move selected=choose_move(b,c,120);
                expect(b.legal(selected,c),"search returned illegal move");
                if(fixture==0){
                    // This position really has bounded escapes; validate the
                    // selected alternative in BOTH audited families.
                    expect(!same(selected,trans(played,r)),"selected known poisoned four");
                    Probe verify{Time::now()+std::chrono::milliseconds(300)};
                    std::vector<Cert> cache;
                    for(int d=1;d<=max_forcing_turns;++d)
                        expect(!verify.direct(b,selected,c,d,cache),"selected direct forced loss");
                    expect(!verify.poisoned(b,selected,c),"selected another nested forced loss");
                    expect(Time::now()<verify.stop,"could not verify chosen move before test deadline");
                } else if(r==0){
                    // All 206 legal moves lose in this position. Substituting a
                    // different losing point would not be a real tactical save.
                    // Prove this rather than excluding a move by its coordinate.
                    std::vector<Cert> known;int direct=0,bait=0;
                    for(int y=0;y<15;++y)for(int x=0;x<15;++x){
                        Move move{x,y};if(!b.legal(move,c))continue;
                        Probe verify{Time::now()+std::chrono::milliseconds(300)};
                        bool refuted=false;
                        for(int d=1;d<=max_forcing_turns&&!refuted;++d)refuted=verify.direct(b,move,c,d,known);
                        if(refuted){++direct;continue;}
                        expect(verify.poisoned(b,move,c),"found unclassified move in asserted lost position");
                        ++bait;
                    }
                    expect(direct==204 && bait==2,"loss exhaustion counts");
                }
                std::cout<<"game "<<fixture+1<<" transform="<<r<<" choice="<<selected.x<<","<<selected.y<<"\n";
            }
            // A nonforcing legal remote move on this position must NOT be tagged
            // as a poisoned four; avoiding the recorded proof does not prove a draw.
            expect(!p.poisoned(b,trans({0,0},r),c),"quiet control");
            expect(!Probe{Time::now()}.poisoned(b,trans(played,r),c),"expired proof");
            b.rule=Rule::Caro;expect(!p.poisoned(b,trans(played,r),c),"wrong rule");
        }
    }
    // A cached attack is never automatically trusted under a different
    // defending move. The second move occupies the only open-four builder.
    for(auto rule:{Rule::Freestyle,Rule::Standard})for(int r=0;r<8;++r){
        Board q(15,rule);
        for(int x:{5,6,8})q.set(trans({x,7},r),2);
        Probe probe{Time::now()+std::chrono::milliseconds(200)};
        std::vector<Cert> cache;
        expect(probe.direct(q,trans({0,0},r),1,2,cache),"simple adversarial fork");
        expect(!cache.empty(),"expected replayable witness");
        expect(!probe.direct(q,trans({7,7},r),1,7,cache),"stale certificate was reused");
        for(int x:{5,6,8})q.set(trans({x,4},r),1);
        expect(!probe.direct(q,trans({7,4},r),1,7,cache),"failed to reject counter-winning defender");
        q.rule=Rule::Caro;expect(!probe.direct(q,trans({0,0},r),1,7,cache),"Caro scope");
        q.rule=Rule::Renju;expect(!probe.direct(q,trans({0,0},r),1,7,cache),"Renju scope");
    }
    // Regression: a horizontal sixth stone suppresses that axis in exact
    // five, but must not veto an exact vertical five on the same move.
    for(int r=0;r<8;++r)for(int color:{1,2})for(int cross:{0,1}){
        Board q(15,Rule::Standard);Bits a;
        auto place=[&](Move p){p=trans(p,r);q.set(p,color);a.set(p.x+20*p.y);};
        for(int x:{2,3,4,6,7})place({x,7});
        if(cross)for(int y:{3,4,5,6})place({5,y});
        auto p=trans({5,7},r);int k=p.x+20*p.y;
        expect(wins(a,Bits{},true)[k]==bool(cross),"exact-five axial overline control");
        expect(wins(a,Bits{},true)[k]==q.wins(p,color),"D4 exact-five oracle");
        expect(wins(a,Bits{},false)[k],"freestyle axial overline control");
    }
    Board b;for(int x=4;x<=6;++x)b.set({x,7},1);b.set({3,7},2);
    expect(!Probe{Time::now()+std::chrono::seconds(1)}.poisoned(b,{7,7},1),"benign forced block");
    // Validate bitboard win masks against an independent straight-line referee
    // on arbitrary boards including edges, gaps, and simultaneous winning points.
    unsigned state=91;
    for(int z=0;z<24;++z){Board p;Bits black,white;
        for(int y=0;y<15;++y)for(int x=0;x<15;++x){
            state=1664525*state+1013904223;int v=(state>>24)%6;
            if(v==1||v==2){p.set({x,y},v);(v==1?black:white).set(x+20*y);}
        }
        for(auto rule:{Rule::Freestyle,Rule::Standard})for(int c:{1,2}){p.rule=rule;bool exact=rule==Rule::Standard;auto w=c==1?wins(black,white,exact):wins(white,black,exact);
            for(int y=0;y<15;++y)for(int x=0;x<15;++x)
                expect(w[x+20*y]==p.wins({x,y},c),"bitboard win mask mismatch");}
    }
    std::cout<<"passed: 16 rotated loss certificates + controls + 21600 win-mask comparisons\n";
}
