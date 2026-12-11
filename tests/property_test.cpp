// Independent exhaustive five-window adjudicator for ordinary end-of-line rules.
// Test black and white on many legal-prefix-independent local configurations.
#include "gomoku.hpp"
#include <array>
#include <cstdlib>
#include <iostream>
#include <random>
using namespace gomoku;

bool window_decision(Board b, Move last, int side) {
    b.set(last,side);
    const int other=3-side;
    const std::array<Move,4> directions={Move{0,1}, Move{1,0}, Move{1,1}, Move{1,-1}};
    for (auto dir:directions) {
        for (int offset=0;offset<=4;offset++) {
            const int x=last.x-offset*dir.x, y=last.y-offset*dir.y;
            bool five=true;
            for (int i=0;i<5;i++) {
                if (b.at(x+i*dir.x,y+i*dir.y)!=side) {five=false;break;}
            }
            if (!five) continue;
            if (b.rule==Rule::Freestyle) return true;
            int left=b.at(x-dir.x,y-dir.y),right=b.at(x+5*dir.x,y+5*dir.y);
            if(left==side||right==side) continue;
            if(b.rule==Rule::Caro && left==other && right==other) continue;
            return true;
        }
    }
    return false;
}
int main() {
    std::mt19937 rng(0x474f4d55);
    int cases=0;
    for(Rule r:{Rule::Freestyle,Rule::Standard,Rule::Caro}) {
        for(int k=0;k<5000;k++){
            Board b(15,r);
            for(int&v:b.cells) v=static_cast<int>(rng()%3);
            Move m{int(rng()%15),int(rng()%15)};b.set(m,0);
            for(int color:{1,2}){
                if(b.wins(m,color)!=window_decision(b,m,color)){
                    std::cerr<<"window mismatch "<<k<<" "<<m.x<<","<<m.y<<"\n";
                    return EXIT_FAILURE;
                }
                cases++;
            }
        }
    }
    std::cout<<cases<<" independent window checks passed\n";
}
