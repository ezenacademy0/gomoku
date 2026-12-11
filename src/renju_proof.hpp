#pragma once
#include "renju_budget.hpp"
#include <algorithm>
#include <array>
#include <cstdlib>

namespace gomoku { namespace renju_proof {
using Clock=std::chrono::steady_clock;
using Stop=Clock::time_point;
enum State { Unknown, IllegalAttack, Counterwin, NoFour, MustBlock, WonNow, TwoEnds, IllegalBlock };
inline bool terminal(State s){return s==WonNow||s==TwoEnds||s==IllegalBlock;}
struct Step { State state=Unknown; Move block{},counter{}; };
struct Cert { std::vector<Move> attacks; };
inline bool before(Stop s){return Clock::now()<s;}
// Constant-time-per-axis rule of win: white >=5 or black exact 5, ahead of foul.
inline bool ongoing(const Board& b,int side,bool ordinary,Stop s){
 if(!ordinary||b.n!=15||b.rule!=Rule::Renju||b.cells.size()!=225||b.at(7,7)!=1||
    (side!=1&&side!=2)||!before(s))return false;
 int count[3]={};
 for(int y=0;y<15;y++){if(!before(s))return false;for(int x=0;x<15;x++){
   int c=b.at(x,y);if(c<0||c>2)return false;if(!c)continue;count[c]++;
   // No five or overline may already be on a valid ongoing Renju board.
   for(auto d: {Move{1,0},Move{0,1},Move{1,1},Move{1,-1}}){
    if(b.at(x-d.x,y-d.y)==c)continue;
    int n=1;while(b.at(x+n*d.x,y+n*d.y)==c)++n;if(n>=5)return false;
   }
 }}
 return count[1]-count[2]==side-1&&before(s);
}
// Precondition: ordinary nonterminal board, including for internal continuations.
inline Step inspect(const Board& b,Move m,int a,Stop s){
 Step r;auto legal=legal_before(b,m,a,s);if(!legal)return r;
 if(!*legal){r.state=IllegalAttack;return r;}
 if(b.wins(m,a)){r.state=WonNow;return r;}
 auto after=b;after.set(m,a);
 int ends=0;
 for(int y=0;y<15;y++){if(!before(s))return {};for(int x=0;x<15;x++){
  Move q{x,y};if(after.at(x,y)!=0)continue;
  // Scan all 225 points: an immediate counterwin beats ANY four, even if on its only end.
  if(after.wins(q,3-a)){
   auto l=legal_before(after,q,3-a,s);if(!l)return {};
   if(*l){r.state=Counterwin;r.counter=q;return r;}
  }
  if(after.wins(q,a)){
   auto l=legal_before(after,q,a,s);if(!l)return {};
   if(*l){++ends;r.block=q;}
  }
 }}
 if(!before(s))return {};
 if(ends>=2){r.state=TwoEnds;return r;}
 if(ends==0){r.state=NoFour;return r;}
 auto canblock=legal_before(after,r.block,3-a,s);if(!canblock)return {};
 r.state=*canblock?MustBlock:IllegalBlock;return r;
}
inline bool replay(const Board& root,int a,const Cert& p,Stop s,bool ordinary){
 if(p.attacks.empty()||p.attacks.size()>8||!ongoing(root,a,ordinary,s))return false;
 auto b=root;
 for(size_t i=0;i<p.attacks.size();++i){
  auto m=p.attacks[i];auto r=inspect(b,m,a,s);
  if(terminal(r.state))return i+1==p.attacks.size()&&before(s);
  if(r.state!=MustBlock||i+1==p.attacks.size())return false;
  b.set(m,a);b.set(r.block,3-a);
 }
 return false;
}
// Incomplete speed filter: only direct wins and stones that create a four through
// themselves are proposed. Missing a quiet strategic or distant move is UNKNOWN.
inline int rank(const Board& b,Move m,int a){
 if(b.at(m.x,m.y)!=0)return 0;
 int value=0;
 for(auto d:{Move{1,0},Move{0,1},Move{1,1},Move{1,-1}}){
  for(int j=-4;j<=0;j++){
   int count=1,empty=0;
   for(int i=j;i<j+5;i++){if(!i)continue;int v=b.at(m.x+i*d.x,m.y+i*d.y);
    if(v==a)count++;else if(v==0)empty++;else break;}
   if(count==5)return 1024;
   if(count==4&&empty==1)value++;
  }
 }
 return value;
}
inline bool find_rec(const Board& b,int a,int left,Stop s,Cert& path){
 if(!before(s)||left<=0)return false;
 std::vector<std::pair<int,Move>> ls;
 for(int y=0;y<15;y++){if(!before(s))return false;for(int x=0;x<15;x++){
  int v=rank(b,{x,y},a);if(v)ls.push_back({v,{x,y}});
 }}
 std::stable_sort(ls.begin(),ls.end(),[](auto u,auto v){return u.first>v.first;});
 for(auto t:ls){
  if(!before(s))return false;
  auto m=t.second;auto r=inspect(b,m,a,s);
  if(terminal(r.state)){path.attacks.push_back(m);return true;}
  if(r.state!=MustBlock||left==1)continue;
  auto next=b;next.set(m,a);next.set(r.block,3-a);
  path.attacks.push_back(m);if(find_rec(next,a,left-1,s,path))return true;
  path.attacks.pop_back();
 }
 return false;
}
// Callers pass an ordinary-placement flag explicitly and supply deadline; no root
// engine integration. Always replay the certificate on the ORIGINAL position.
inline Cert find(const Board& b,int a,int steps,Stop s,bool ordinary){
 Cert out; s=std::min(s,Clock::now()+std::chrono::milliseconds(5));
 if(steps<1||steps>6||!ongoing(b,a,ordinary,s))return {};
 if(find_rec(b,a,steps,s,out)&&replay(b,a,out,s,ordinary)&&before(s))return out;
 return {};
}
} }
