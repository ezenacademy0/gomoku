// Build against baseline and patched search.cpp separately with -I<tree>/src.
// Fixed depth and deterministic synthetic boards; no timed matches or transcripts.
#include "search.cpp"
#include <cstdint>
#include <iostream>
using namespace gomoku;
static void add(std::uint64_t& h, int value) { h=(h^static_cast<unsigned>(value))*1099511628211ULL; }
static Board sample(Rule r,int n,int shift) {
    Board b(n,r); int o=n/2;
    const Move pts[]={{0,0},{1,0},{0,-1},{-1,1},{1,1},{2,-1},{-2,-1},{1,-2}};
    for(int i=0;i<8;++i) {
        int x=pts[i].x, y=pts[i].y;
        if(shift){const int tmp=x;x=y;y=-tmp;}
        b.set({x+o,y+o},1+i%2);
    }
    return b;
}
int main() {
    std::uint64_t eval=1,order=1;
    for(Rule r:{Rule::Freestyle,Rule::Standard,Rule::Renju,Rule::Caro})
        for (int shift=0;shift<2;++shift){
            Search s(sample(r,9,shift),60000);
            for(int c:{1,2}) {
                auto v=s.generate(c);
                for(auto m:v){add(order,m.m.x);add(order,m.m.y);add(order,m.own);add(order,m.opp);add(order,m.order);}
                for(int d:{0,1,2})add(eval,s.search(c,d,0,-INF,INF));
            }
        }
    // Light fixed-work microkernel includes both put/pop cache updates and
    // generating whole-board candidates. It isn't a complete-search speedup.
    Search p(sample(Rule::Standard,15,0),60000);
    auto v=p.generate(1); std::uint64_t moves=0;
    auto t=Clock::now();
    for(int i=0;i<384;++i) {
        Move m=v[i%v.size()].m;p.put(m,1+(i%2));auto u=p.generate(2-i%2);
        for(const auto& a:u) add(moves,a.order);
        p.pop(m,1+(i%2));
    }
    auto us=std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-t).count();
    std::cout<<"order="<<order<<" eval="<<eval<<" updates="<<moves<<" microseconds="<<us<<"\n";
}
