// Standalone Standard exact-five continuous-four oracle and deterministic constructive
// fixture factory. No engine headers, evaluators, bitboards, or engine subprocesses.
#include <algorithm>
#include <array>
#include <chrono>
#include <iostream>
#include <random>
#include <set>
#include <string>
#include <vector>
using A=std::array<int,225>; using C=std::chrono::steady_clock;
using V=std::vector<int>; struct W {std::array<int,5>s;int lo,hi;};
const int dx[]={1,0,1,1},dy[]={0,1,1,-1};
int loc(int x,int y){return x>=0&&y>=0&&x<15&&y<15?x+15*y:-1;}
std::vector<W> windows;
void init(){for(int k=0;k<4;++k)for(int i=0;i<225;++i){W w;int x=i%15,y=i/15;
    if(loc(x+4*dx[k],y+4*dy[k])<0)continue;
    for(int j=0;j<5;++j){w.s[j]=loc(x+j*dx[k],y+j*dy[k]);}
    w.lo=loc(x-dx[k],y-dy[k]);w.hi=loc(x+5*dx[k],y+5*dy[k]);windows.push_back(w);}}
V points(const A& a,int s,int n){std::array<bool,225> mark{};V out;
    for(auto& w:windows){if((w.lo>=0&&a[w.lo]==s)||(w.hi>=0&&a[w.hi]==s))continue;
        int own=0;bool bad=false;for(int p:w.s){own+=(a[p]==s);if(a[p]==3-s){bad=true;break;}}
        if(bad||own!=n)continue;
        for(int p:w.s)if(!a[p]&&!mark[p]){out.push_back(p);mark[p]=true;}
    }return out;}
long long nodes=0, cap=30000;bool cutoff=false;
bool dfs(A&,int,V&);
bool first(A& a,int q,int left,V& seq){
    if(left<=0||a[q])return false;
    a[q]=1;
    V d=points(a,2,4),win=points(a,1,4);
    bool res=false;
    if(d.empty()){
        if(win.size()>=2){seq={q};res=true;}
        else if(win.size()==1&&left>1){a[win[0]]=2;res=dfs(a,left-1,seq);a[win[0]]=0;if(res)seq.insert(seq.begin(),q);}
    }
    a[q]=0;return res;}
bool dfs(A& a,int left,V& seq){
    if(++nodes>cap){cutoff=true;return false;}
    V enemy=points(a,2,4);if(enemy.size()>1)return false;
    V candidates=points(a,1,3);for(int q:candidates){
        if(!enemy.empty()&&enemy.front()!=q)continue;
        if(first(a,q,left,seq))return true;
        if(cutoff)return false;
    }return false;}
std::mt19937 rng(154887);int rnd(int n){return int(rng()%n);}
bool construct(A& a,int fam,int len){
    a.fill(0);std::array<bool,225> res{};int prev=loc(4+rnd(7),4+rnd(7)),lastAxis=-1;
    for(int step=0;step<len;++step){bool ok=false;
        for(int attempt=0;attempt<50&&!ok;++attempt){
            int axis;
            if(fam==0)axis=step%2; // successive perpendicular horizontal/vertical turns
            else if(fam==1)axis=(step%2)?rnd(2):3; // every other line is an anti-diagonal
            else{axis=(step==0?2:rnd(4));if(axis==lastAxis)continue;} // mixed directions
            int n=(step==len-1?4:5);
            int ip=rnd(n),x=prev%15-ip*dx[axis],y=prev/15-ip*dy[axis];
            V line;bool bad=false;
            for(int j=0;j<n;++j){int v=loc(x+j*dx[axis],y+j*dy[axis]);if(v<0||(v!=prev&&res[v])){bad=true;break;}line.push_back(v);}
            if(bad)continue;
            int q=step?rnd(n):ip;if(step&&q==ip)continue;
            int w=-1; // forced defender stone in the same window for non-final stages
            if(n==5){w=1+rnd(3);if(w==q||w==ip)continue;}
            else{
                int l=loc(x-dx[axis],y-dy[axis]),h=loc(x+4*dx[axis],y+4*dy[axis]);
                if(l<0||h<0||res[l]||res[h])continue;
                res[l]=res[h]=true;
            }
            for(int j=0;j<n;++j){int v=line[j];res[v]=true;if(j!=q&&j!=ip&&j!=w)a[v]=1;}
            prev=line[q];lastAxis=axis;ok=true;
        }if(!ok)return false;
    }
    if(fam==2){ // unrelated defender straight three to penalize loss of initiative
        bool ok=false;for(int tryi=0;tryi<60&&!ok;++tryi){int x=1+rnd(10),y=rnd(15);V line;
            for(int i=-1;i<=3;++i)line.push_back(loc(x+i,y));
            if(std::any_of(line.begin(),line.end(),[&](int p){return p<0||res[p];}))continue;
            for(int i=1;i<=3;++i)a[line[i]]=2;
            ok=true;
        }if(!ok)return false;
    }
    int n=std::count(a.begin(),a.end(),1);for(int k=std::count(a.begin(),a.end(),2);k<n;){
        int v=rnd(225);if(res[v]||a[v])continue;a[v]=2;++k;
    }
    for(auto w:windows)for(int c:{1,2})if(std::all_of(w.s.begin(),w.s.end(),[&](int p){return a[p]==c;}))return false;
    return points(a,1,4).empty()&&points(a,2,4).empty();
}
int main(int argc,char** argv){init();
 if(argc>1&&std::string(argv[1])=="classify"){std::string board;int q,depth;while(std::cin>>board>>q>>depth){
    A a;for(int i=0;i<225;++i)a[i]=board[i]-'0';V cert;nodes=0;cutoff=false;cap=100000;
    V instant=points(a,1,4);if(std::find(instant.begin(),instant.end(),q)!=instant.end()){std::cout<<"immediate\n";continue;}
    bool win=first(a,q,depth,cert);
    std::cout<<(win?"proven":cutoff?"unknown":"no-VCF-within-bound");
    for(int p:cert){ std::cout<<" "<<p; } std::cout<<"\n";
 }return 0;}
 for(int f=0;f<3;++f){bool found=false;auto end=C::now()+std::chrono::seconds(4);
    for(int attempt=1;attempt<=1500&&!found&&C::now()<end;++attempt){A a;if(!construct(a,f,4+f))continue;
        V cert;nodes=0;cutoff=false;cap=4000;
        if(dfs(a,3+f,cert)||cutoff)continue;
        long long no_shorter_nodes=nodes;nodes=0;
        if(!dfs(a,4+f,cert)||cutoff)continue;
        std::cout<<"F"<<f+1<<" "<<attempt<<" "<<4+f<<" "<<no_shorter_nodes<<" ";
        for(auto s:a){ std::cout<<s; } for(int p:cert){ std::cout<<" "<<p; } std::cout<<"\n";found=true;
    }
    if(!found)std::cerr<<"unfound family "<<f+1<<" within cap\n";
 }
}
