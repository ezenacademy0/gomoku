// Standalone source, no engine header, no search-pruning/irrelevant-cell assumptions.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <random>
#include <vector>
#include <cstdlib>
using B=std::array<int,225>;
constexpr int ds[][2]={{1,0},{0,1},{1,1},{1,-1}};
bool in(int x,int y){return x>=0&&x<15&&y>=0&&y<15;}
bool line(const B&g,int i,int c,bool exact){
 for(auto &d:ds){int n=1;for(int s:{-1,1}){int x=i%15+s*d[0],y=i/15+s*d[1];
  while(in(x,y)&&g[15*y+x]==c){++n;x+=s*d[0];y+=s*d[1];}}
  if(exact?n==5:n>=5)return true;}return false;
}
struct Game{
 B g;std::vector<int> e,pow;int n,mask;std::vector<int> wins[3];std::vector<int8_t> mem;
 Game(const B& b,const std::vector<int>& holes):g(b),e(holes),n(e.size()),mask((1<<n)-1){
  pow.push_back(1);for(int j=0;j<n;++j)pow.push_back(3*pow.back());
  mem.assign(pow.back(),-100);
  // For a single color its subset plus the fixed stones suffices to test a winning cell.
  // Empty cells occupied by the other color masked out separately in solve().
  for(int c:{1,2}){wins[c].resize(mask+1);auto t=g;for(int h=0;h<=mask;++h){
   for(int j=0;j<n;++j)t[e[j]]=h&(1<<j)?c:0;
   int m=mask^h;while(m){int j=__builtin_ctz(m);m&=m-1;
    if(line(t,e[j],c,true))wins[c][h]|=1<<j;}
  }}
 }
 int solve(int a,int b,int c,int ind,int nfree){
  auto &res=mem[ind];if(res!=-100)return res;
  if(!nfree)return res=0;
  int m=mask^(a|b);
  if(m&wins[c][c==1?a:b])return res=nfree+1;
  int best=-100;
  while(m){int j=__builtin_ctz(m),u=1<<j;m&=m-1;
   int v=-solve(c==1?a|u:a,c==2?b|u:b,3-c,ind+c*pow[j],nfree-1);best=std::max(best,v);}
  return res=best;
 }
 int root(int j,int c){
  if(wins[c][0]&(1<<j))return n+1;
  return -solve(c==1?(1<<j):0,c==2?(1<<j):0,3-c,c*pow[j],n-1);
 }
};
int main(){
 for(int n:{11,12,13,14}){int c=(n%2==1)?1:2;auto seed=381214090+n;std::mt19937_64 rng(seed);
  int attempts=0,solves=0;bool accepted=false;
  while(attempts<384&&solves<36){++attempts;B b;
   for(int i=0;i<225;++i)b[i]=1+(((i%15+2*(i/15))%4)<2);
   for(int k=0;k<760;++k){int i=rng()%225,j=rng()%225;if(b[i]==b[j])continue;
    std::swap(b[i],b[j]);if(line(b,i,b[i],false)||line(b,j,b[j],false))std::swap(b[i],b[j]);}
   std::vector<int> e;int nblack=(225-n+(c==2))/2;
   for(int s:{1,2}){std::vector<int> v;for(int i=0;i<225;++i)if(b[i]==s)v.push_back(i);
    int remove=int(v.size())-(s==1?nblack:225-n-nblack);
    for(int k=0;k<remove;++k){int h=rng()%v.size();e.push_back(v[h]);v[h]=v.back();v.pop_back();}
   }
   std::sort(e.begin(),e.end());for(int i:e)b[i]=0;bool quiet=true;
   for(int i:e)if(line(b,i,1,true)||line(b,i,2,true))quiet=false;
   if(!quiet)continue;++solves;Game g(b,e);std::vector<int> ss;
   bool seen[3]={},longdec=false;for(int j=0;j<n;++j){
    int v=g.root(j,c);ss.push_back(v);seen[(v>0)-(v<0)+1]=true;
    if(v!=0&&n+2-std::abs(v)>=11)longdec=true;}
   if(int(seen[0])+seen[1]+seen[2]<2||(!longdec&&n>=13))continue;
   std::cout<<"H "<<n<<" "<<seed<<" "<<attempts<<" "<<solves<<" "<<c<<"\n";
   for(int i:b)std::cout<<".BW"[i];std::cout<<"\n";
   for(int v:ss)std::cout<<v<<" ";std::cout<<"\n";accepted=true;break;
  }
  if(!accepted)std::cout<<"M "<<n<<" "<<seed<<" "<<attempts<<" "<<solves<<"\n";std::cout<<std::flush;
 }
}
