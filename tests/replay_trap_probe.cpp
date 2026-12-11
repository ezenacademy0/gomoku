#include "../src/forced_reply.hpp"
#include <cstdlib>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace gomoku;using namespace gomoku::forced_reply;
Move tf(Move m,int r){if(r&1)m.x=14-m.x;if(r&2)std::swap(m.x,m.y);if(r&4)m.y=14-m.y;return m;}
int main(int argc,char**){bool choose=argc>1;int id,n,x,y,c;
  while(std::cin>>id>>n>>x>>y>>c){std::vector<Move> history(n);for(auto& m:history)std::cin>>m.x>>m.y;
    int cert=0,direct=0,chosenproof=-1,chosenpoison=-1;std::string status;int f=-1,g=-1;int oq=0,ow=0,maxus=0;Move selected{-1,-1};
    for(int r=0;r<8;++r){
      Board b(15,Rule::Standard);int i=0;for(auto v:history)b.set(tf(v,r),1+i++%2);
      Move m=tf({x,y},r);auto before=Time::now();bool res=Probe{before+std::chrono::milliseconds(120)}.poisoned(b,m,c);
      int us=std::chrono::duration_cast<std::chrono::microseconds>(Time::now()-before).count();maxus=std::max(maxus,us);
      cert+=res;
      std::vector<Cert> cache;Probe directp{Time::now()+std::chrono::milliseconds(120)};
      bool direct_loss=false;
      for(int depth=1;depth<=7&&!direct_loss;++depth)direct_loss=directp.direct(b,m,c,depth,cache);
      direct+=direct_loss;
      if(!r){Board tmp=b;tmp.set(m,c);
        for(int yy=0;yy<15;++yy)for(int xx=0;xx<15;++xx){Move v{xx,yy};if(tmp.wins(v,c)){++oq;f=xx;g=yy;}ow+=tmp.wins(v,3-c);}
        if(choose){
            selected=choose_move(b,c,120);std::vector<Cert> wc;
            Probe independent{Time::now()+std::chrono::milliseconds(300)};
            chosenproof=0;for(int depth=1;depth<=7;++depth)if(independent.direct(b,selected,c,depth,wc)){chosenproof=1;break;}
            chosenpoison=independent.poisoned(b,selected,c);
            if(!b.legal(selected,c))throw std::runtime_error("illegal candidate choice");
        }
        status=res?"certified":"unknown";
      }
    }
    std::cout<<id<<" ply="<<n+1<<" actual="<<x<<","<<y<<" threatened_fives="<<oq<<" counterwin="<<ow<<" block="<<f<<","<<g<<" proof="<<cert<<"/8 direct="<<direct<<"/8 max_us="<<maxus<<" choice="<<selected.x<<","<<selected.y<<" choice_direct="<<chosenproof<<" choice_poison="<<chosenpoison<<" status="<<status<<"\n";
  }}
