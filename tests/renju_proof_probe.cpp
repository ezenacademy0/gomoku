#include "renju_proof.hpp"
#include <iostream>
using namespace gomoku;using namespace renju_proof;
int main(){int side,ord,ms,nb,nw,nc,depth;while(std::cin>>side>>ord>>ms>>nb>>nw>>nc>>depth){
 Board b(15,Rule::Renju);for(int i=0;i<nb+nw;i++){Move m;std::cin>>m.x>>m.y;if(b.at(m.x,m.y)!=0)return 2;b.set(m,i<nb?1:2);}
 Cert p;for(int i=0;i<nc;i++){Move m;std::cin>>m.x>>m.y;p.attacks.push_back(m);}
 auto start=Clock::now();auto stop=start+std::chrono::milliseconds(ms);
 int valid=ongoing(b,side,ord,stop);auto st=valid&&!p.attacks.empty()?inspect(b,p.attacks[0],side,stop):Step{};
 int ok=replay(b,side,p,stop,ord);
 auto t=Clock::now();auto f=find(b,side,depth,t+std::chrono::milliseconds(ms),ord);
 auto us=std::chrono::duration_cast<std::chrono::microseconds>(Clock::now()-t).count();
 std::cout<<valid<<" "<<int(st.state)<<" "<<st.block.x<<" "<<st.block.y<<" "<<st.counter.x<<" "<<st.counter.y<<" "<<ok<<" "<<us<<" "<<f.attacks.size();
 for(auto m:f.attacks){std::cout<<" "<<m.x<<" "<<m.y;}
 std::cout<<"\n";
}}
