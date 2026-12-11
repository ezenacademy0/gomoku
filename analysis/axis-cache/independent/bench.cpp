#include "search.cpp"
#include <ctime>
#include <iostream>
#include <stdexcept>
#include <sys/resource.h>
using namespace gomoku;
using U=std::uint64_t;
static U ns(clockid_t typ){timespec t{};clock_gettime(typ,&t);return t.tv_sec*1000000000ull+t.tv_nsec;}
static void check(bool ok){if(!ok)throw std::runtime_error("invariant violation");}
static U mix(U a,U b){return (a^b)*1099511628211ull;}
static U verify(Search&s){
 const Move dd[4]={{1,0},{0,1},{1,1},{1,-1}};U h=1469598103934665603ull;
 for(int i=0;i<225;++i){
  Threat actual[2];s.threats(i,actual[0],actual[1]);
  for(int side:{1,2}){
   int ct[6]{},score=0;
   for(Move d:dd){
    int ternary=0;for(int k=4;k>=-4;--k)if(k){
     int c=s.b.at(i%15+k*d.x,i/15+k*d.y);
     ternary=ternary*3+(c==0?0:c==side?1:2);}
    auto p=table()[ternary];score+=p.score;++ct[p.rank];
   }
   score+=ct[3]>=2?570000:ct[3]&&ct[2]?155000:ct[2]>=2?76000:0;
   check(score==actual[side-1].score && bool(ct[5])==actual[side-1].five);
   h=mix(h,score);h=mix(h,ct[5]!=0);
  }
 }
 return h;
}
struct Result{int d,s,x,y;U nodes;};
static Result eval(const Board &b,int c){
 Search search(b,60000);RootProbe out;Move m=search.run(c,false,0,4,&out);
 return {out.depth,out.score,m.x,m.y,out.nodes};
}
int main(int argc,char**argv){
 if(argc!=2)return 1;bool test=std::string(argv[1])=="verify";
 int r,k,n;while(std::cin>>r>>k>>n){
  Board b(15,Rule(r));std::vector<Move> seq;
  for(int j=0;j<n;++j){Move m;std::cin>>m.x>>m.y;check(b.legal(m,1+j%2)&&!b.wins(m,1+j%2));seq.push_back(m);b.set(m,1+j%2);}
  int c=1+n%2;
  if(test){
   Board blank(15,Rule(r));Search s(blank,60000);U h=verify(s),before=h;
   for(int j=0;j<n;++j){s.put(seq[j],1+j%2);h=mix(h,verify(s));}
   for(int side:{1,2}){
    for(int i=0;i<225;++i){Move m{i%15,i/15};h=mix(h,s.b.wins(m,side));h=mix(h,s.b.legal(m,side));}
    auto all=s.generate(side);for(auto z:all)for(int a:{z.m.x,z.m.y,z.own,z.opp,z.order,int(z.win),int(z.block)})h=mix(h,a);
   }
   for(int j=n-1;j>=0;--j){s.pop(seq[j],1+j%2);h=mix(h,verify(s));}
   check(!s.stones&&s.hash==0&&verify(s)==before&&s.b.cells==blank.cells);
   std::cout<<r<<" "<<k<<" "<<h<<"\n";continue;
  }
  const Result warm=eval(b,c);check(b.legal({warm.x,warm.y},c));
  auto t=ns(CLOCK_THREAD_CPUTIME_ID),w=ns(CLOCK_MONOTONIC);
  for(int j=0;j<16;++j){const Result p=eval(b,c);check(warm.d==p.d&&warm.s==p.s&&warm.x==p.x&&warm.y==p.y&&warm.nodes==p.nodes);}
  auto elapsed=ns(CLOCK_THREAD_CPUTIME_ID)-t;auto wall=ns(CLOCK_MONOTONIC)-w;
  rusage uu{};getrusage(RUSAGE_SELF,&uu);
  std::cout<<r<<" "<<k<<" "<<elapsed<<" "<<wall<<" "<<warm.d<<" "<<warm.s<<" "<<warm.x<<" "<<warm.y<<" "<<warm.nodes<<" "<<uu.ru_maxrss<<std::endl;
 }
}
