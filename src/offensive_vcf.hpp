// Positive root proofs only. No witness in the allotted time means UNKNOWN.
// Not valid for Renju, Caro, or for an opponent who gets an opening decision.
#pragma once
#include "forced_reply.hpp"

namespace gomoku { namespace forced_reply {
// a and d are the board's bitsets in the current attacker's POV. Recheck the
// first stone's legality and the *whole* returned witness on the original root.
inline Move own_attack(const Board& b,int c,const Bits& a,const Bits& d,Probe p,Cert* proof=nullptr){
    const Move unknown{-1,-1};
    if((c!=1&&c!=2)||b.n!=15||(b.rule!=Rule::Standard&&b.rule!=Rule::Freestyle)||
       Time::now()>=p.stop)return unknown;
    bool exact=b.rule==Rule::Standard;
    Bits now=wins(a,d,exact);
    if(now.any()){
        for(int k=0;k<300;++k)if(now[k]){
            Move m{k%20,k/20};
            if(b.legal(m,c)&&b.wins(m,c)&&Time::now()<p.stop){
                if(proof)*proof=Cert{};
                return m;
            }
        }return unknown;
    }
    Cert witness;
    if(!p.bounded(a,d,witness,exact)||Time::now()>=p.stop)return unknown;
    int k=witness.attack[0];
    if(k<0||k>=300||!geometry().valid[k])return unknown;
    Move m{k%20,k/20};
    // replay explicitly rules out a winning defender reply after EVERY attack.
    if(!b.legal(m,c)||!p.replay(a,d,witness,exact)||Time::now()>=p.stop)return unknown;
    if(proof)*proof=witness;
    return m;
}
} } // namespace gomoku::forced_reply
