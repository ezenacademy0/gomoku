// Standard Caro: exact five, invalid only when both ends are opponent stones.
// A cap can parry without occupying the completion square. Other rules must not use this.
#pragma once
#include "gomoku.hpp"
#include <algorithm>
namespace gomoku { namespace caro {
// Preconditions: currently playing Caro; threats is the complete set of legal
// opposing immediate winning squares; caller has already returned any own win.
// Select ONE genuinely winning five (across one of the supplied gaps). To
// extinguish it in a single non-winning turn you must occupy the gap or cap
// one of this five's two ends. No other stone can change that segment. Test
// that necessary superset (<=3 moves) against *every* original winning gap;
// a defender's stone cannot create a new opposing five in Caro.
inline std::vector<Move> parries(Board& b,int c,const std::vector<Move>& threats){
    std::vector<Move> candidates,safe;
    if(b.rule!=Rule::Caro||(c!=1&&c!=2)||threats.empty())return safe;
    const Move gap=threats.front();const int opp=3-c;
    for(Move dir:{Move{1,0},Move{0,1},Move{1,1},Move{1,-1}}){
        int low=-1,high=1;
        while(b.at(gap.x+low*dir.x,gap.y+low*dir.y)==opp)--low;
        while(b.at(gap.x+high*dir.x,gap.y+high*dir.y)==opp)++high;
        if(high-low-1!=5)continue;
        Move L{gap.x+low*dir.x,gap.y+low*dir.y},R{gap.x+high*dir.x,gap.y+high*dir.y};
        if(b.at(L.x,L.y)==c && b.at(R.x,R.y)==c)continue;
        candidates={gap,L,R};break;
    }
    for(Move m:candidates){
        if(!b.legal(m,c))continue;
        b.set(m,c);
        bool clears=std::none_of(threats.begin(),threats.end(),[&](Move t){return b.wins(t,opp);});
        b.set(m,0);
        if(clears)safe.push_back(m);
    }return safe;
}
} } // namespace gomoku::caro
