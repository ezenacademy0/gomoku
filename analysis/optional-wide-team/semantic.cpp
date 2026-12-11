#include "search.cpp"
#include <dlfcn.h>
#include <filesystem>
#include <iostream>
#include <stdexcept>
#include <unistd.h>
#include <ctime>
using namespace gomoku;
int (*created)();int (*failed)();void(*allow)(int);
void chk(bool v){if(!v)throw std::runtime_error("semantic invariant");}
int live(){int n=0;for(auto& e:std::filesystem::directory_iterator("/proc/self/task")){(void)e;++n;}return n;}
int exact(int color,Board& b,int d,int team,RootProbe& p){
 auto before=b.cells;Search s(b,10000,false);int t=created();p.move=s.run(color,false,team,d,&p);
 chk(b.cells==before&&b.legal(p.move,color));
 for(int i=0;i<10 && live()!=1;++i)usleep(1000);
 chk(live()==1&&p.team==team&&p.depth==std::abs(d));return created()-t;
}
bool moves(Move a,Move b){return a.x==b.x&&a.y==b.y;}
int main(){
 created=reinterpret_cast<int(*)()>(dlsym(RTLD_DEFAULT,"creates"));failed=reinterpret_cast<int(*)()>(dlsym(RTLD_DEFAULT,"failures"));allow=reinterpret_cast<void(*)(int)>(dlsym(RTLD_DEFAULT,"allow"));chk(created&&failed&&allow);
 int ties=0,comparisons=0;std::clock_t t=clock();
 for(auto seq:std::vector<std::vector<Move>>{{{7,7},{9,7},{6,9},{8,5},{5,8},{10,5}},{{7,7},{7,8}}}){
    Board b(15,Rule::Standard);int c=1;for(auto m:seq){chk(b.legal(m,c)&&!b.wins(m,c));b.set(m,c);c=3-c;}
    for(int d:{2,3}){
        RootProbe full,scout;exact(c,b,d,1,full);exact(c,b,-d,1,scout);
        chk(full.score==scout.score&&moves(full.move,scout.move)&&full.ordered_scores.size()==scout.ordered_scores.size());
        int t=0;for(auto s:full.ordered_scores)t+=s==full.score;ties+=t>1;
        for(int team:{4,6,9}){
            RootProbe x,y;int c1=exact(c,b,d,team,x),c2=exact(c,b,-d,team,y);
            chk(c1==(team-1)*d&&c2==(team-1)*d);
            chk(x.ordered_scores==full.ordered_scores&&x.nodes==full.nodes&&x.score==full.score&&moves(x.move,full.move));
            chk(y.ordered_scores==scout.ordered_scores&&y.nodes==scout.nodes&&y.score==scout.score&&moves(y.move,scout.move));
            ++comparisons;
        }
    }
 }
 Board b(15,Rule::Standard);b.set({7,7},1);b.set({7,8},2);
 RootProbe a,z;exact(1,b,-3,1,a);allow(1);int start=failed();int cc=exact(1,b,-3,9,z);
 chk(cc==1&&failed()>start && z.score==a.score && moves(a.move,z.move) && z.ordered_scores==a.ordered_scores);
 std::cout<<"logical_team_cases="<<comparisons<<" maps=full+scout ties="<<ties<<" successful_thread_starts="<<created()<<" injected_creation_failures="<<failed()<<" post_tasks="<<live()<<" search_test_cpu_ms="<<1000.0*(clock()-t)/CLOCKS_PER_SEC<<" (NOT scaling)\n";
}
