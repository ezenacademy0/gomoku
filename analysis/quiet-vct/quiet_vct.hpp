// Prototype: Standard 15 ONLY. A quiet attacker setup leaves the responder
// without an immediate five, and itself makes no four. Every actual responder
// move must then admit a positive forcing-four certificate. No unknown is a loss.
#pragma once
#include "forced_reply.hpp"
#include <algorithm>
#include <utility>
namespace gomoku { namespace quiet_vct {
using namespace forced_reply;
struct Cover { int setup=-1; std::vector<std::pair<int, Cert>> branches; };
struct Candidate {int score,k;};
inline std::vector<Candidate> proposals(Bits a,Bits d){
    std::array<std::array<int,4>,300> axes{};
    for(const auto& w:geometry().lines){
        int n=0; bool blocked=false;
        for(int k:w){n+=a[k];if(d[k]){blocked=true;break;}}
        if(blocked||n<2)continue;
        int step=w[1]-w[0], axis=step==1?0:step==20?1:step==21?2:3;
        for(int k:w)if(!a[k])++axes[k][axis];
    }
    std::vector<Candidate> out;
    for(int k=0;k<300;++k){
        int score=0,dirs=0;
        for(int v:axes[k])if(v>0){score+=std::min(5,v);++dirs;}
        // Only attacker proposals are restricted. No legal reply is omitted.
        if(dirs>=2)out.push_back({64*dirs+score,k});
    }
    std::sort(out.begin(),out.end(),[](Candidate l,Candidate r){
        return l.score!=r.score?l.score>r.score:l.k<r.k;
    });return out;
}
inline bool sweep(const Probe& p,Bits a,const Bits& d,int q,Cover& out){
    if(Time::now()>=p.stop||q<0||q>=300||!geometry().valid[q]||a[q]||d[q])return false;
    if(wins(a,d,true)[q])return false; // Not a quiet setup.
    a.set(q);
    if(wins(d,a,true).any()||wins(a,d,true).any())return false;
    Cover trial;trial.setup=q;std::vector<Cert> known;
    for(int k=0;k<300;++k){
        if(!geometry().valid[k]||d[k]||a[k])continue;
        if(Time::now()>=p.stop)return false;
        Bits defender=d;defender.set(k);Cert cert;bool ok=false;
        for(const auto& other:known)if(p.replay(a,defender,other,true)){cert=other;ok=true;break;}
        if(!ok){
            // At most six setup attacks + the final exact five.
            if(!p.bounded(a,defender,cert,true,6)||!p.replay(a,defender,cert,true))return false;
            known.push_back(cert);
        }
        trial.branches.push_back({k,cert});
    }
    if(trial.branches.empty()||Time::now()>=p.stop)return false;
    out=std::move(trial);return true;
}
// Call only for a legal nonwinning root move by the defender; no immediate
// opposing win or mandatory block should be sent through this quiet probe.
inline bool after(const Board& b,Move m,int c,Time::time_point stop,Cover& out){
    if(c<1||c>2||b.n!=15||b.rule!=Rule::Standard||Time::now()>=stop||!b.legal(m,c)||b.wins(m,c))return false;
    Bits a,d;
    for(int j=0;j<225;++j){int k=j%15+20*(j/15);if(b.cells[j]==c)d.set(k);else if(b.cells[j])a.set(k);}
    d.set(m.x+20*m.y);
    if(wins(a,d,true).any()||wins(d,a,true).any())return false;
    Probe probe{stop};int tried=0;
    for(const Candidate q:proposals(a,d)){
        if(Time::now()>=stop||tried++>=12)break;
        if(sweep(probe,a,d,q.k,out))return true;
    }
    return false;
}
} }
