// Standalone diagnostic: compile independently once with each src include path.
#include "search.cpp"
#include <ctime>
#include <iostream>
#include <iomanip>
#include <random>
#include <numeric>
#include <stdexcept>
using namespace gomoku;
static long long ns(){timespec t{};clock_gettime(CLOCK_THREAD_CPUTIME_ID,&t);return 1000000000ll*t.tv_sec+t.tv_nsec;}
static long long wall(){return std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now().time_since_epoch()).count();}
using U=std::uint64_t;
static void must(bool ok){if(!ok)throw std::runtime_error("invariant failed");}
static U mix(U x,U v){return (x^v)*1099511628211ull;}
struct Fixture{Board b;std::vector<Move> seq;int c,r,j;};
static std::vector<Fixture> cases(){
    std::vector<Fixture> out;
    for(int r=0;r<4;++r)for(int j=0;j<3;++j){
        int moves[]={8,17,26};std::mt19937 rng(48000+100*r+j);
        for(int attempt=0;attempt<500;++attempt){
            Board b(15,Rule(r));std::vector<Move> seq;
            for(int i=0;i<moves[j];++i){
                Move m{3+int(rng()%9),3+int(rng()%9)};int c=1+i%2;
                if(!b.legal(m,c)||b.wins(m,c)){--i;continue;}
                b.set(m,c);seq.push_back(m);
            }
            bool ok=true;for(int p=0;p<225&&ok;++p){Move m{p%15,p/15};
                for(int c:{1,2})if(b.wins(m,c)&&b.legal(m,c))ok=false;}
            if(ok){out.push_back({b,seq,1+moves[j]%2,r,j});break;}
        }
    }must(out.size()==12);return out;
}
static void structural(){
    U sig=17,scan=0,fields=0,gen=0;
    for(int size:{5,9,15,19,32})for(int r=0;r<4;++r){
        Board b(size,Rule(r));Search s(b,60000);std::mt19937 g(9517+r*53+size);
        std::vector<std::pair<Move,int>> hist;
        auto check=[&](){
            const std::array<Move,4> dirs={Move{1,0},Move{0,1},Move{1,1},Move{1,-1}};
            for(int i=0;i<size*size;++i){
                Threat a,b;s.threats(i,a,b);
                for(int c:{1,2}){
                    int nb[6]{},score=0;
                    for(auto d:dirs){
                        std::array<int,9> line{};line[4]=1;
                        for(int k=-4;k<=4;++k)if(k){int z=s.b.at(i%size+k*d.x,i/size+k*d.y);line[k+4]=(z==0?0:(z==c?1:2));}
                        // Re-encode independently from the live board, not a cache.
                        int k=0;for(int n=8;n>=0;--n)if(n!=4)k=3*k+line[n];
                        const auto p=table()[k];++nb[p.rank];score+=p.score;
                    }
                    score+=nb[3]>=2?570000:nb[3]&&nb[2]?155000:nb[2]>=2?76000:0;
                    const auto t=(c==1)?a:b;must(t.score==score&&t.five==(nb[5]>0));++scan;
                }
            }
            for(int c:{1,2}){
                auto v=s.generate(c);++gen;
                for(auto& x:v){for(int f:{x.m.x,x.m.y,x.own,x.opp,x.order,int(x.win),int(x.block)})sig=mix(sig,U(std::int64_t(f)));
                    sig=mix(sig,s.b.legal(x.m,c));++fields;}
            }
        };
        check();
        for(int n=0;n<80;++n){
            if(!hist.empty()&&((g()%4==0)||hist.size()*2>=s.b.cells.size())){
                auto h=hist.back();hist.pop_back();s.pop(h.first,h.second);
            }else{
                Move m;int c=1+hist.size()%2;do {m={int(g()%size),int(g()%size)};}while(s.b.at(m.x,m.y)!=0);
                s.put(m,c);hist.push_back({m,c});
            }check();
        }
        while(!hist.empty()){auto h=hist.back();hist.pop_back();s.pop(h.first,h.second);}
        check();
    }
    // Curated mix for candidate-order/referee interactions on known shapes.
    for(int r=0;r<4;++r){Board b(15,Rule(r));for(int x:{2,3,4,6,7})b.set({x,4},1);
        for(int x:{4,5,6,8})b.set({x,9},2);
        b.set({3,9},1);b.set({9,9},1);for(auto m:{Move{9,11},Move{11,11},Move{10,10},Move{10,12}})b.set(m,1);
        Search s(b,1000);for(int c:{1,2})for(auto x:s.generate(c)){for(int f:{x.m.x,x.m.y,x.own,x.opp,x.order,int(x.win),int(x.block),int(b.legal(x.m,c))})sig=mix(sig,U(std::int64_t(f)));++fields;}
    }
    std::cout<<scan<<" "<<gen<<" "<<fields<<" "<<sig<<std::endl;
}
int main(int argc,char** argv){
    (void)table();
    auto bc=cases();std::string mode=argc>1?argv[1]:"fixed";
    if(mode=="layout"){
        for(auto& f:bc){std::cout<<f.r<<" "<<f.j<<" "<<f.c;for(auto m:f.seq)std::cout<<" "<<m.x<<","<<m.y;std::cout<<"\n";}return 0;}
    if(mode=="struct"){structural();return 0;}
    // Prime static tables and allocator; each measured search has fresh board, TT, caches.
    {Search s(bc.front().b,5);(void)s.generate(1);}
    for(auto& f:bc){
        U digest=3,totalnodes=0;int depth=0,score=0;Move m;auto t=ns(),w=wall();
        int loops=(mode=="wall"?1:5);
        for(int i=0;i<loops;++i){
            if(mode=="kernel"){Search s(f.b,60000);for(int j=0;j<1000;++j){
                auto v=s.generate(f.c);const auto& a=v[(j*107u+13u)%v.size()];
                s.put(a.m,f.c);auto v2=s.generate(3-f.c);
                const auto& y=v2[(j*79u+5u)%v2.size()];digest=mix(digest,y.order);s.pop(a.m,f.c);}
            }else{
                RootProbe p;Search s(f.b,mode=="wall"?175:60000);
                m=s.run(f.c,mode=="wall"&&f.b.rule==Rule::Renju,0,mode=="wall"?0:4,&p);
                depth=p.depth;score=p.score;totalnodes+=p.nodes;must(f.b.legal(m,f.c));
                for(U value:{U(m.x),U(m.y),U(depth),U(std::int64_t(score)),p.nodes})digest=mix(digest,value);
            }
        }
        std::cout<<f.r<<" "<<f.j<<" "<<ns()-t<<" "<<wall()-w<<" "<<totalnodes<<" "<<depth<<" "<<score<<" "<<m.x<<" "<<m.y<<" "<<digest<<std::endl;
    }
}
