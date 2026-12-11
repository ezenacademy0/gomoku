#include "renju_proof.hpp"
#include <cassert>
#include <iostream>
using namespace gomoku;using namespace renju_proof;
int main(){
 Board b(15,Rule::Renju);
 auto stop=Clock::now()+std::chrono::seconds(2);
 for(auto m:{Move{7,7},Move{8,7},Move{6,7},Move{9,5},Move{9,8}})b.set(m,1);
 for(auto m:{Move{8,8},Move{5,7},Move{1,1},Move{12,2},Move{1,12}})b.set(m,2);
 auto orig=b.cells;Cert p{{{9,7},{9,6}}};
 assert(replay(b,1,p,stop,true)&&b.cells==orig);
 auto r=inspect(b,p.attacks[0],1,stop);
 assert(r.state==MustBlock&&r.block.x==10&&r.block.y==7);
 for(int color:{0,2,3})assert(!replay(b,color,p,stop,true));
 for(auto rule:{Rule::Caro,Rule::Standard,Rule::Freestyle}){
  auto q=b;q.rule=rule;assert(!replay(q,1,p,stop,true));
 }
 auto bad=b;bad.set({7,7},0);bad.set({0,14},1);
 assert(!replay(bad,1,p,stop,true));
 bad=b;bad.set({12,2},3);assert(!replay(bad,1,p,stop,true));
 bad=b;bad.cells.resize(3);assert(!replay(bad,1,p,stop,true));
 Board not15(14,Rule::Renju);assert(!replay(not15,1,p,stop,true));
 assert(!replay(b,1,p,stop,false));
 assert(!replay(b,1,Cert{{{90,7}}},stop,true));
 assert(!replay(b,1,Cert{},stop,true));
 assert(find(b,1,0,stop,true).attacks.empty()&&find(b,1,7,stop,true).attacks.empty());
 auto expired=Clock::now()-std::chrono::milliseconds(1);
 assert(!legal_before(b,{9,7},1,expired).has_value());
 assert(!replay(b,1,p,expired,true)&&find(b,1,3,expired,true).attacks.empty());
 for(int c:{1,2})for(int y=0;y<15;y++)for(int x=0;x<15;x++){
    Move m{x,y};auto v=legal_before(b,m,c,stop);assert(v&&*v==b.legal(m,c));
 }
 assert(b.cells==orig);
 std::cout<<"entry guards and 450 timed/untimed legality comparisons passed\n";
}
