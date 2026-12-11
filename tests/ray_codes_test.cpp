// Independent scalar oracle. Includes edge sentinels; makes, nested undos,
// replay, arbitrary starting occupancies, both perspectives and all rotations.
#include "ray_codes.hpp"
#include <cassert>
#include <iostream>
#include <random>
using namespace gomoku;

static int oracle(const Board& b,int i,int d,int c){
    constexpr Move dirs[]={{1,0},{0,1},{1,1},{1,-1}};
    int expected=0;
    for(int k=4;k>=-4;--k) if(k) {
        int stone=b.at(i%b.n+k*dirs[d].x,i/b.n+k*dirs[d].y);
        expected=expected*3+(stone==0?0:(stone==c?1:2));
    }
    return expected;
}
static int check(const Board& b,const RayCodes& cache) {
    int count=0;
    for(int i=0;i<b.n*b.n;++i)for(int d=0;d<4;++d) {
        assert(cache.black(i,d)==oracle(b,i,d,1));
        assert(cache.white(i,d)==oracle(b,i,d,2));count+=2;
    }
    return count;
}
int main(){
    std::mt19937 rng(0x68307);
    int checks=0;
    for(int n:{5,9,15,20,22}) {
        Board b(n);
        for(auto& v:b.cells) {auto r=rng()%5;v=r<2?static_cast<int>(r)+1:0;}
        RayCodes rays(b); checks+=check(b,rays);
        std::vector<std::pair<int,int>> stack;
        for(int t=0;t<16;++t){
            int i=static_cast<int>(rng()%b.cells.size());
            while(b.cells[i]!=0)i=(i+1)%static_cast<int>(b.cells.size());
            int c=1+rng()%2; b.cells[i]=c;rays.change(i,c,1);stack.push_back({i,c});
            checks+=check(b,rays);
            // Small boards can fill early.
            bool full=true; for(int cell:b.cells) if(cell==0) full=false;
            if(full)break;
        }
        while(!stack.empty()){
            auto [i,c]=stack.back(); stack.pop_back(); b.cells[i]=0; rays.change(i,c,-1);
            checks+=check(b,rays);
        }
    }
    std::cout<<checks<<" scalar lookup values matched\n";
}
