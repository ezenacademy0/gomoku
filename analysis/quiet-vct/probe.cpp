#include "quiet_vct.hpp"
#include <iostream>
using namespace gomoku;
int main(){
    int ms,c,x,y,n;
    while(std::cin>>ms>>c>>x>>y>>n){
        Board b(15,Rule::Standard);
        for(int i=0;i<n;++i){int z,u,v;std::cin>>z>>u>>v;b.set({u,v},z);}
        quiet_vct::Cover result;
        const auto t=forced_reply::Time::now();
        bool proved=quiet_vct::after(b,{x,y},c,t+std::chrono::milliseconds(ms),result);
        const auto us=std::chrono::duration_cast<std::chrono::microseconds>(forced_reply::Time::now()-t).count();
        std::cout<<proved<<' '<<us<<' '<<result.setup<<' '<<result.branches.size()<<'\n';
        for(const auto& row:result.branches){
            std::cout<<row.first;
            for(int m:row.second.attack){if(m<0)break;std::cout<<' '<<m;}
            std::cout<<'\n';
        }
    }
}
