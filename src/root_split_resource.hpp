// Linux CPU budget: intersect caller, observed affinity and visible ancestor
// CPU bandwidth limits. A hidden cgroup hierarchy is reported as unknown.
#pragma once
#include <algorithm>
#include <climits>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#ifdef __linux__
#include <sched.h>
#endif
namespace gomoku::root_split {
struct Resources {int affinity,quota,team;}; // quota: -1 unknown, 0 unlimited
inline int quota_threads(long long quota,long long period){
    if(quota<0 && period>0)return 0;
    if(quota<=0||period<=0)return -1;
    return static_cast<int>(std::min<long long>(INT_MAX,std::max<long long>(1,quota/period)));
}
inline int limit(int request,int affinity,int quota){
    return std::max(1,std::min({request,std::max(1,affinity),quota>0?quota:INT_MAX,16}));
}
inline int visible_quota(){
#ifdef __linux__
    namespace fs=std::filesystem;
    std::ifstream groups("/proc/self/cgroup");std::string line,v2,v1;
    while(std::getline(groups,line)){
        auto a=line.find(':'),b=line.find(':',a+1);if(a==line.npos||b==line.npos)continue;
        auto subs=","+line.substr(a+1,b-a-1)+",",rel=line.substr(b+1);
        if(subs==",,")v2=rel;
        if(subs.find(",cpu,")!=subs.npos)v1=rel;
    }
    std::ifstream mounts("/proc/self/mountinfo");int result=-1;
    while(std::getline(mounts,line)){
        auto sep=line.find(" - ");if(sep==line.npos)continue;
        std::istringstream left(line.substr(0,sep)),right(line.substr(sep+3));
        std::string id,parent,dev,root,mount,fsys,source,options;
        if(!(left>>id>>parent>>dev>>root>>mount)||!(right>>fsys>>source>>options))continue;
        bool two=fsys=="cgroup2";bool one=fsys=="cgroup"&&(","+options+",").find(",cpu,")!=std::string::npos;
        if(!two&&!one)continue;
        const fs::path mp(mount),grp(two?v2:v1);
        if(grp.empty()||!grp.is_absolute())continue;
        fs::path rel=grp.lexically_relative(fs::path(root));
        if(rel.empty() || *rel.begin()=="..")rel=grp.relative_path(); // namespace-rooted view
        for(fs::path dir=(mp/rel).lexically_normal();;dir=dir.parent_path()){
            int val=-1;
            if(two){
                std::ifstream f(dir/"cpu.max");std::string q;long long per=0;
                if(f>>q>>per){if(q=="max"&&per>0)val=0;else{std::istringstream is(q);long long n;if(is>>n)val=quota_threads(n,per);}}
            }else{
                std::ifstream q(dir/"cpu.cfs_quota_us"),p(dir/"cpu.cfs_period_us");long long n,per;
                if(q>>n && p>>per)val=quota_threads(n,per);
            }
            if(val>0)result=result>0?std::min(result,val):val;
            else if(val==0&&result<0)result=0;
            if(dir==mp||dir==dir.root_path()||dir.parent_path()==dir)break;
        }
    }
    return result;
#else
    return -1;
#endif
}
inline Resources resources(int request){
    int n=1; // non-Linux builds conservatively stay sequential
#ifdef __linux__
    cpu_set_t set;CPU_ZERO(&set);if(sched_getaffinity(0,sizeof(set),&set)==0)n=CPU_COUNT(&set);
#endif
    int q=visible_quota();return {std::max(1,n),q,limit(request,n,q)};
}
}
