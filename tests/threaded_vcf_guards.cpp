// Synthetic positions, specified independently of historical game scores.
// Ray-based adjudication enumerates every possible defense to a claimed four.
#include "../src/offensive_vcf.hpp"
#include "../src/root_split_probe.hpp"
#include <algorithm>
#include <iostream>
#include <stdexcept>
using namespace gomoku; using namespace gomoku::forced_reply;
namespace {
void check(bool v,const char* msg){if(!v)throw std::runtime_error(msg);}
bool eq(Move m,Move n){return m.x==n.x&&m.y==n.y;}
Move tf(Move p,int t){if(t&1)p.x=14-p.x;if(t&2)std::swap(p.x,p.y);if(t&4)p.y=14-p.y;return p;}
bool raywin(const Board& b,Move m,int s){
    if(b.at(m.x,m.y)!=0)return false;
    for(auto v:{Move{1,0},Move{0,1},Move{1,1},Move{1,-1}}){
        int count=1;
        for(int d:{-1,1})for(int j=1;b.at(m.x+d*j*v.x,m.y+d*j*v.y)==s;++j)++count;
        if(b.rule==Rule::Standard?count==5:count>=5)return true;
    }return false;
}
std::vector<Move> raywins(const Board& b,int c){
    std::vector<Move> out;for(int y=0;y<15;++y)for(int x=0;x<15;++x)
       if(raywin(b,{x,y},c))out.push_back({x,y});
    return out;
}
// If the defender deviates, a remaining independently adjudicated mate-in-one
// must immediately win. If there is just one way to block, play it and continue.
bool verified(Board b,int c,Move first,const Cert& cert,int& turns){
    turns=0;
    if(raywin(b,first,c)){++turns;return true;}
    if(cert.attack[0]!=first.x+20*first.y)return false;
    for(int k:cert.attack){
        if(k<0)return false;
        Move m{k%20,k/20};if(b.at(m.x,m.y)!=0)return false;
        ++turns;
        if(raywin(b,m,c))return true;
        b.set(m,c);
        const auto targets=raywins(b,c);
        if(targets.empty())return false;
        std::vector<Move> blocks;
        for(int y=0;y<15;++y)for(int x=0;x<15;++x){Move reply{x,y};
            if(b.at(x,y)!=0)continue;
            if(raywin(b,reply,3-c))return false;
            b.set(reply,3-c);
            if(std::none_of(targets.begin(),targets.end(),[&](Move z){return raywin(b,z,c);}))blocks.push_back(reply);
            b.set(reply,0);
        }
        if(blocks.empty())return true;
        if(blocks.size()!=1)return false;
        b.set(blocks[0],3-c);
    }return false;
}
struct Position {std::vector<Move> a,d;};
// Both fixtures start with a lateral four whose forced reply is elsewhere than
// the second attack. Fixture 2 blocks the original vertical winning end;
// attacker must pivot a second time. Extra defender stones are legal distractions.
const Position pivot{{{4,7},{5,7},{8,7},{6,4},{6,5}},
                     {{3,7},{11,4},{11,5},{11,6},{0,1}}};
const Position double_pivot{{{4,7},{5,7},{8,7},{6,4},{6,5},{4,8}},
                            {{3,7},{6,3},{11,4},{11,5},{11,6},{0,1}}};
Board make(const Position& p,Rule r,int c,int t){
    Board b(15,r);for(auto m:p.a)b.set(tf(m,t),c);for(auto m:p.d)b.set(tf(m,t),3-c);
    if(c==2)b.set(tf({14,0},t),1); // legal white-to-play parity
    return b;
}
Move query(const Board& b,int c,Time::time_point stop,Cert* proof=nullptr){
    Bits a,d;for(int y=0;y<15;++y)for(int x=0;x<15;++x){int s=b.at(x,y);if(s)(s==c?a:d).set(x+20*y);}
    return own_attack(b,c,a,d,Probe{stop},proof);
}
}
int main(){
    int verified_count=0,selection=0;
    for(int f:{0,1})for(auto rule:{Rule::Standard,Rule::Freestyle})for(int c:{1,2})for(int t=0;t<8;++t){
        Board b=make(f?double_pivot:pivot,rule,c,t);Cert line;
        auto own=query(b,c,Time::now()+std::chrono::milliseconds(150),&line);
        int turns;check(own.x>=0 && verified(b,c,own,line,turns),"failed independent ray replay");
        check(turns>=(f?3:2),"fixture does not require intended number of turns");
        ++verified_count;
        if(t==0 || t==3){auto actual=choose_standard_threaded_move(b,c,150,3);
            check(eq(actual,own),"engine root did not pick certified own-turn move");
            ++selection;}
        if(t==0&&c==1&&rule==Rule::Standard){std::cout<<"fixture "<<f+1<<" attack:";
            for(int k:line.attack)if(k>=0)std::cout<<" "<<k%20<<","<<k/20;
            std::cout<<" attacked-turns="<<turns<<"\n";}
    }
    Board b(15,Rule::Standard);
    // Fill the sixth point inside XX.XXX: freestyle wins, Standard must not.
    for(int x:{2,3,5,6,7})b.set({x,7},1);
    for(int x:{0,1,8,9})b.set({x,7},2);
    auto deadline=[](){return Time::now()+std::chrono::milliseconds(100);};
    check(query(b,1,deadline()).x<0,"exact overline certified");
    b.rule=Rule::Freestyle;check(eq(query(b,1,deadline()),{4,7}),"freestyle immediate overline missed");
    b.rule=Rule::Standard;for(int y:{3,4,5,6})b.set({4,y},1);
    b.set({4,2},2);check(eq(query(b,1,deadline()),{4,7}),"axial overline suppressed cross win");
    b=make(pivot,Rule::Standard,1,0);
    b.set({11,7},2);check(query(b,1,deadline()).x<0,"ignored defender double immediate win");
    // A one-ended four must be blocked; a remote flashy attack cannot claim a proof.
    b.set({11,3},1);check(query(b,1,deadline()).x<0,"ignored defender single immediate win");
    b=make(pivot,Rule::Standard,1,0);
    for(auto m:{Move{2,11},Move{3,10},Move{4,9},Move{5,8}})b.set(m,2);
    for(auto m:{Move{1,12},Move{14,14},Move{14,3},Move{13,10}})b.set(m,1);
    check(raywins(b,2).size()==1 && raywin(b,{6,7},2),"mandatory blocking point fixture");
    Cert both;auto counterattack=query(b,1,deadline(),&both);int steps;
    check(eq(counterattack,{6,7})&&verified(b,1,counterattack,both,steps),"mandatory block that initiates own continuous four");
    check(query(b,1,Time::now()).x<0,"accepted expired deadline");
    check(query(b,3,deadline()).x<0,"accepted invalid color");
    for(auto r:{Rule::Caro,Rule::Renju}){b.rule=r;check(query(b,1,deadline()).x<0,"unsupported rule");}
    std::cout<<"passed "<<verified_count<<" independently replayed D4/color/rule proofs, "
             <<selection<<" engine choices, and overline, immediate-defender and expiry controls\n";
}
