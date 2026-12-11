// Narrow sound trap recognizer for 15x15 Freestyle or Standard exact-five. Other rules must not reuse
// the single-square blocking assumption (notably, blocked ends matter in Caro).
#pragma once
#include "gomoku.hpp"
#include <array>
#include <bitset>
#include <chrono>
#include <vector>

namespace gomoku { namespace forced_reply {
using Bits=std::bitset<300>; // 15 rows with five boundary padding bits per row
using Time=std::chrono::steady_clock;
struct Geometry {
    Bits valid;
    std::vector<std::array<int,5>> lines;
    Geometry() {
        for(int y=0;y<15;++y)for(int x=0;x<15;++x){
            valid.set(y*20+x);
            for(Move d : {Move{1,0},Move{0,1},Move{1,1},Move{-1,1}}){
                int X=x+4*d.x,Y=y+4*d.y;if(X<0||Y<0||X>=15||Y>=15)continue;
                std::array<int,5> w{};for(int i=0;i<5;++i)w[i]=(y+i*d.y)*20+x+i*d.x;lines.push_back(w);
            }
        }
    }
};
inline const Geometry& geometry(){static const Geometry g;return g;}
inline Bits wins(const Bits& a,const Bits& d,bool exact=false) {
    Bits r;
    for(int k:{1,20,21,19}){
        Bits l=a<<k,ll=l<<k,lll=ll<<k,llll=lll<<k,h=a>>k,hh=h>>k,hhh=hh>>k,hhhh=hhh>>k;
        if(!exact)r|=(l&ll&lll&llll)|(h&hh&hhh&hhhh)|(l&h&hh&hhh)|(l&ll&h&hh)|(l&ll&lll&h);
        else {
            // For each window around the vacancy, both external endpoints
            // must be free of attacker stones (edges/defenders are allowed).
            r|=(l&ll&lll&llll&~((llll<<k)|h)) | (h&hh&hhh&hhhh&~(l|(hhhh>>k))) |
               (l&h&hh&hhh&~(ll|hhhh)) | (l&ll&h&hh&~(lll|hhh)) |
               (l&ll&lll&h&~(llll|hh));
        }
    }
    return r&geometry().valid&~(a|d);
}
constexpr int max_forcing_turns=7;
struct Cert {
    std::array<int,max_forcing_turns> attack;
    Cert(){attack.fill(-1);}
};
struct Probe {
    Time::time_point stop;
    // Check an actual sequence, not a score. Each attack must win now, make
    // two winning points, or force a unique block and continue. Check every
    // defender counter-win; forcing moves do not take priority over wins.
    bool replay(Bits a,Bits d,const Cert& line,bool exact)const{
        for(int move:line.attack){
            if(wins(a,d,exact).any())return true;
            if(move<0||a[move]||d[move])return false;
            a.set(move);
            if(wins(d,a,exact).any())return false;
            Bits w=wins(a,d,exact);auto count=w.count();
            if(count>=2)return true;
            if(!count)return false;
            d|=w;
        }
        return false;
    }
    bool solve(Bits a,Bits d,int j,int maxj,Cert& line,bool exact)const {
        if(Time::now()>=stop)return false;
        const auto aw=wins(a,d,exact);if(aw.any())return true;
        if(j>=maxj)return false;
        auto dw=wins(d,a,exact);if(dw.count()>=2)return false;
        Bits tried;
        for(const auto& w:geometry().lines){
            int n=0;for(int k:w){if(d[k]){n=0;break;}n+=a[k];}
            if(n<3)continue;
            for(int k:w){
                if(a[k]||d[k]||tried[k]||(dw.any()&&!dw[k]))continue;
                tried.set(k); a.set(k);Bits next=wins(a,d,exact);
                bool ok=next.count()>=2;
                if(!ok&&next.count()==1&&j+1<maxj)ok=solve(a,d|next,j+1,maxj,line,exact);
                a.reset(k);if(ok){line.attack[j]=k;return true;}
            }
        }
        return false;
    }
    // Try short witnesses first. A long DFS in arbitrary order could spend
    // the entire wall budget pursuing an irrelevant attack. We only reject
    // a move after finding concrete, replayable proofs; truncation is unknown.
    bool bounded(const Bits& a,const Bits& d,Cert& line,bool exact,int maxj=max_forcing_turns)const {
        for(int limit=1;limit<=maxj;++limit){
            if(Time::now()>=stop)return false;
            Cert candidate;
            if(solve(a,d,0,limit,candidate,exact)){line=candidate;return true;}
        }return false;
    }
    // Test a directly refutable root move in the same positive-proof family.
    // Witnesses from other candidates are only hints: replay must succeed
    // against this exact new defending stone, including fresh counter-wins.
    bool direct(const Board& b,Move m,int c,int limit,std::vector<Cert>& known)const {
        if(limit<1||limit>max_forcing_turns||Time::now()>=stop||b.n!=15||
           (b.rule!=Rule::Freestyle&&b.rule!=Rule::Standard)||!b.legal(m,c)||b.wins(m,c))return false;
        const bool exact=b.rule==Rule::Standard;
        Bits mover,op;
        for(int j=0;j<225;++j){int k=j%15+(j/15)*20;if(b.cells[j]==c)mover.set(k);else if(b.cells[j])op.set(k);}
        mover.set(m.x+20*m.y);
        for(const auto& seq:known)if(replay(op,mover,seq,exact))return true;
        Cert seq;
        if(!solve(op,mover,0,limit,seq,exact))return false;
        known.push_back(seq);return true;
    }
    // Original mover chooses m, which looks forcing: exactly one five threat.
    // After the obligatory block the original mover has a quiet defensive turn.
    // Reject m only if EVERY legal reply at that turn permits a short opponent
    // continuous-four proof. Cutoff or inconclusive evidence means keep m.
    bool poisoned(const Board& b,Move m,int c)const {
        if(Time::now()>=stop||b.n!=15||(b.rule!=Rule::Freestyle&&b.rule!=Rule::Standard)||!b.legal(m,c)||b.wins(m,c))return false;
        const bool exact=b.rule==Rule::Standard;
        Bits mover,op;for(int j=0;j<225;++j){int z=b.cells[j],k=j%15+(j/15)*20;if(z==c)mover.set(k);else if(z)op.set(k);}
        mover.set(m.x+20*m.y);
        return bait_bits(mover,op,exact,1);
    }
    bool bait_bits(Bits mover,Bits op,bool exact,int extra)const {
        if(Time::now()>=stop)return false;
        if(wins(op,mover,exact).any())return true; // an immediate loss, not a forced sequence
        Bits forced=wins(mover,op,exact);if(forced.count()!=1)return false;
        op|=forced;if(wins(mover,op,exact).any())return false;
        std::vector<Cert> known;int tested=0;
        for(int k=0;k<300;++k){
            if(!geometry().valid[k]||mover[k]||op[k])continue;
            if(Time::now()>=stop)return false;
            ++tested;mover.set(k);
            bool refuted=false;
            for(const Cert& seq:known)if(replay(op,mover,seq,exact)){refuted=true;break;}
            if(!refuted){
                Cert seq;
                if(bounded(op,mover,seq,exact))known.push_back(seq);
                // A quiet-turn reply may itself be a second poisoned four.
                // Do not mistake failure of direct VCF for a genuine escape.
                else if(extra==0 || !bait_bits(mover,op,exact,extra-1))return false;
            }
            mover.reset(k);
        }
        return tested>0; // full board without a true win is a draw
    }
};
} } // namespace gomoku::forced_reply
