// Post-hoc independent checker. No Rapfi includes, pattern tables, pressure maps,
// or clock assumptions. Inputs are the recorded alternate attack and board.
// Enumerate ALL defenses; replay a winning line explicitly after each placement.
#include <algorithm>
#include <array>
#include <iostream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
using namespace std;
namespace {
constexpr int U=1,T=2,W=3;
array<unsigned char, 17*17> b;
vector<int> points, setups;
unordered_map<string,int> cache;
unsigned long long replies, roots;
int square(int p) { if(p<0||p>=225) throw runtime_error("range"); return (1+p/15)*17+1+p%15; }
struct Stone {
    int p;
    Stone(int pos,int c):p(pos) {if(b.at(p)) throw runtime_error("occupied"); b[p]=c;}
    ~Stone(){b[p]=0;}
};
bool five(int p,int c) {
    for(int d:{1,17,16,18}) {
        int n=1;
        for(int q=p+d;b[q]==c;q+=d)++n;
        for(int q=p-d;b[q]==c;q-=d)++n;
        if(n==5)return true;
    }
    return false;
}
int wins(int c) {
    int w=0;
    for(int p:points) if(!b[p]&&five(p,c)) {
        if(w)return -1;
        w=p;
    }
    return w;
}
struct Plan { int attack=0, block=0, fork=0; };
int forkMove() {
    for(int p:points) if(!b[p]) {
        Stone s(p,U);
        if(wins(U)<0)return p;
    }
    return 0;
}
Plan findPlan() {
    int f=forkMove();
    if(f)return {0,0,f};
    for(int a:points) if(!b[a]) {
        Stone s(a,U);
        int x=wins(U);
        if(x<=0)continue;
        Stone t(x,T);
        if(wins(T))continue;
        int q=forkMove();
        if(q)return {a,x,q};
    }
    return {};
}
bool forkOK(int f) {
    if(!f||b[f])return false;
    Stone s(f,U);
    return wins(U)<0;
}
int replay(Plan plan) {
    if(!plan.attack)return forkOK(plan.fork)?3:0;
    if(b[plan.attack]||b[plan.block])return 0;
    Stone a(plan.attack,U);
    if(!five(plan.block,U))return 0;
    Stone x(plan.block,T);
    return !wins(T)&&forkOK(plan.fork)?5:0;
}
int defend(int left,bool root=false);
int reply(int left,Plan hint) {
    ++replies;
    if(left<1)return 0;
    if(wins(U))return 1;
    if(left<3)return 0;
    int counter=wins(T);
    if(counter<0)return 0;
    if(counter) {
        Stone s(counter,U);
        int d=defend(left-1);
        return d?1+d:0;
    }
    int d=replay(hint);
    if(d&&d<=left)return d;
    d=replay(findPlan());
    if(d&&d<=left)return d;
    for(int p:setups) if(!b[p]) {
        Stone s(p,U);
        int v=defend(left-1);
        if(v)return 1+v;
    }
    return 0;
}
int defend(int left,bool root) {
    if(left<2)return 0;
    string key(reinterpret_cast<const char*>(b.data()),b.size());
    if(auto i=cache.find(key);i!=cache.end()&&i->second<=left)return i->second;
    if(wins(T))return 0;
    int incoming=wins(U);
    if(incoming<0)return 2;
    if(incoming) {
        Stone s(incoming,T);
        int d=reply(left-1,{});
        return d?cache[key]=1+d:0;
    }
    Plan hint=findPlan();
    if(!hint.fork)return 0;
    int worst=0;
    for(int p:points) if(!b[p]) {
        if(root)++roots;
        Stone s(p,T);
        int d=reply(left-1,hint);
        if(!d)return 0;
        worst=max(worst,1+d);
    }
    return cache[key]=worst;
}
}
int main(){
    int id,n,bound,root,count;
    for(int i=0;i<225;++i)points.push_back(square(i));
    while(cin>>id>>n>>bound>>root>>count) {
        b.fill(W); for(int p:points)b[p]=0;
        replies=roots=0; cache.clear(); setups.clear();
        for(int i=0;i<count;++i){int p;cin>>p;setups.push_back(square(p));}
        for(int i=0;i<n;++i){
            int p;cin>>p;p=square(p); int c=(i%2==n%2)?U:T;
            if(b[p]||five(p,c))throw runtime_error("history");
            b[p]=c;
        }
        if(!cin||wins(U)||wins(T))throw runtime_error("bad initial position");
        Stone s(square(root),U);
        int d=defend(bound-1,true);
        cout<<id<<' '<<bound<<' '<<(d?1+d:0)<<' '<<roots<<' '<<replies<<' '<<cache.size()<<endl;
    }
}
