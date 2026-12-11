#include "src/search.cpp"
#include <iostream>
#include <iomanip>
#include <random>
#include <numeric>
#include <set>
int main(int argc,char**argv){
 int n,x,y,j=0;std::mt19937 rng(87531);int checks=0;double cpu=0;
 while(std::cin>>n){gomoku::Board b(15,gomoku::Rule::Freestyle);std::vector<int> h;
  for(int t=0;t<n;t++){std::cin>>x>>y;if(!b.legal({x,y},1+t%2)||b.wins({x,y},1+t%2))return 2;b.set({x,y},1+t%2);h.push_back(15*y+x);}
  int c=n%2+1;gomoku::Search s(b,1000000);s.human_history=&h;auto pool=s.generate(c);
  std::sort(pool.begin(),pool.end(),gomoku::Search::better);for(auto&a:pool)if(a.win||a.block)return 3;
  if(argc>1){
   for(int i=0;i<225;i++){if(b.cells[i]){std::cout<<"nan ";continue;}gomoku::Threat t[2];s.threats(i,t[0],t[1]);
    std::cout<<std::setprecision(17)<<gomoku::human::score(s,i,c,h,t[c-1].score,t[2-c].score)<<' ';}std::cout<<'\n';continue;
  }
  for(int rep=0;rep<12;rep++){
   std::vector<int>mark(pool.size());for(auto& k:mark)k=rep?int(rng()%4):1;
   std::vector<gomoku::Candidate> core(pool.begin(),pool.begin()+std::min<size_t>(24,pool.size()));auto old=core;std::set<int> approved,remain,after;
   for(int i=0;i<int(pool.size());i++)if(mark[i]==1)approved.insert(s.idx(pool[i].m));
   std::vector<int> protect;
   for(int i=0;i<int(old.size());i++){remain.insert(s.idx(old[i].m));if(i<4||old[i].own>=100000||old[i].opp>=100000)protect.push_back(s.idx(old[i].m));}
   s.human_extra=0;s.human_promoted=0;s.extras.fill(-1);
   auto t=std::chrono::steady_clock::now();s.human_mix(c,pool,mark,core);cpu+=std::chrono::duration<double,std::micro>(std::chrono::steady_clock::now()-t).count();++checks;
   for(auto&a:core){int k=s.idx(a.m);if(!after.insert(k).second||(!remain.count(k)&&!approved.count(k)))return 4;}
   if(s.human_extra>2||s.human_promoted>3||!std::includes(after.begin(),after.end(),remain.begin(),remain.end())||core.size()-old.size()!=size_t(s.human_extra))return 5;
   if(!approved.empty())for(int i=0;i<int(protect.size());i++)if(s.idx(core[i].m)!=protect[i])return 6;
  }j++;
 }
 if(argc==1)std::cout<<checks<<" membership checks; mean "<<cpu/std::max(1,checks)<<" us incl varying certification masks; boards "<<j<<"\n";
}
