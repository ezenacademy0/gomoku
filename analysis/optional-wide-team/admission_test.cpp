#include "wide_team.hpp"
#include <iostream>
#include <stdexcept>
using namespace gomoku::root_split;using namespace wide;
int main(int argc,char** argv){
 if(argc!=2)return 2;
 int n=0;auto check=[&](bool a){++n;if(!a)throw std::runtime_error("admission case "+std::to_string(n));};
 Memory ample{1024*MiB,1024*MiB,8*MiB};Bounds fair{9,1024*MiB};
 for(int ask:{4,6,9})check(admit(ask,1000,9,fair,ample,3)==ask);
 check(admit(9,1000,5,fair,ample,3)==5);check(admit(9,1000,9,{5,1024*MiB},ample,3)==5);
 check(admit(9,1000,9,{-1,1024*MiB},ample,3)==3);
 check(admit(9,1000,9,{0,-1},ample,3)==3);check(admit(9,1000,9,{0,1024*MiB},ample,3)==9);
 check(admit(9,1000,9,fair,{1024*MiB,256*MiB,8*MiB},3)==4);
 check(admit(9,1000,9,{9,52*MiB},ample,3)==3);
 check(admit(9,1000,9,{9,32*MiB},ample,3)==1);
 check(admit(9,1000,9,fair,{-1,1024*MiB,8*MiB},3)==3);
 check(admit(9,1000,9,fair,{1024*MiB,-1,8*MiB},3)==3);
 check(admit(9,1000,9,fair,{1024*MiB,1024*MiB,-1},3)==3);
 for(int t:{0,175,999})check(admit(9,t,9,fair,ample,3)==3);
 for(int q:{0,1,2,3,10,999})check(admit(q,1000,9,fair,ample,std::min(q,3))==std::max(1,std::min(q,3)));
 check(fanout(9,24,500)==9&&fanout(9,19,500)==9&&fanout(9,18,500)==8);
 check(fanout(9,13,500)==6&&fanout(9,9,500)==4&&fanout(9,8,500)==3);
 check(fanout(9,24,499)==3&&fanout(3,24,1)==3&&fanout(9,2,2000)==2);
 namespace fs=std::filesystem;auto root=fs::absolute(argv[1]);fs::create_directories(root/"container/sub");
 auto write=[](const fs::path& d,const char* n,const char* txt){std::ofstream f(d/n);f<<txt;};
 auto lim=[&](const fs::path& d,const char* c,const char* m,const char* t){write(d,"cpu.max",c);write(d,"memory.max",m);write(d,"memory.current",t);};
 write(root,"cgroup.controllers","cpu memory io");lim(root/"container","650000 100000","10000","4000");lim(root/"container/sub","max 100000","8000","1000");
 auto q=hierarchy(root,"/container/sub");check(q.cpu==6&&q.cgmem==6000);check(hierarchy(root,"/").cpu<0);
 lim(root/"container/sub","475000 100000","8000","3000");q=hierarchy(root,"/container/sub");check(q.cpu==4&&q.cgmem==5000);
 write(root/"container","cpu.max","maxx 100000");check(hierarchy(root,"/container/sub").cpu<0);
 lim(root/"container","650000 100000","10000","4000");write(root/"container/sub","memory.current","999999");check(hierarchy(root,"/container/sub").cgmem==0);
 write(root/"container/sub","memory.current","max");check(hierarchy(root,"/container/sub").cgmem<0);
 write(root/"container/sub","memory.current","150");lim(root,"300000 100000","max","8000");q=hierarchy(root,"/container/sub");check(q.cpu==3&&q.cgmem==6000);
 check(hierarchy(root,"/../outside").cpu<0);LL u=0;check(!token("18446744073709551616",u)&&!token("-7",u)&&!token("7kb",u));
 std::cout<<"admission_cases="<<n<<" synthetic root hierarchy and work/memory limits OK\n";
}
