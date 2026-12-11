#include "search.cpp" // project-owned classical candidate ordering and Freestyle ray patterns
#include <algorithm>
#include <array>
#include <cmath>
#include <iostream>
#include <vector>
namespace {
constexpr int K=49;
struct F{float mask,old,recent;std::array<float,K> f;};static_assert(sizeof(F)==4*(3+K));
int cd(int a,int b){return std::max(std::abs(a%15-b%15),std::abs(a/15-b/15));}
bool ray(int a,int b){int dx=std::abs(a%15-b%15),dy=std::abs(a/15-b/15);return !dx||!dy||dx==dy;}
}
int main(){
 int n;while(std::cin>>n){if(n<8||n>24)return 2;
  gomoku::Board b(15,gomoku::Rule::Freestyle);std::vector<int> history;
  for(int j=0;j<n;j++){int p;std::cin>>p;if(p<0||p>=225||!b.legal({p%15,p/15},1+j%2)||b.wins({p%15,p/15},1+j%2))return 3;b.set({p%15,p/15},1+j%2);history.push_back(p);}
  int c=1+n%2;gomoku::Search s(b,100,false);auto generated=s.generate(c);
  std::array<F,225> out{};for(auto&q:out)q.old=-10000000;
  for(auto&a:generated){if(a.win||a.block)return 4;out[15*a.m.y+a.m.x].old=a.order;}
  for(int i=0;i<225;i++){if(b.cells[i])continue;auto&r=out[i];r.mask=1;int x=i%15,y=i/15;auto&a=r.f;int k=0;
   const int center=std::abs(x-7)+std::abs(y-7),dd=cd(i,112),edge=std::min({x,y,14-x,14-y});
   int dlast=cd(i,history.back());r.recent=-dlast*32-center;
   gomoku::Threat t[2];s.threats(i,t[0],t[1]);int v1=t[c-1].score,v2=t[2-c].score;
   a[k++]=std::log1p(v1/100.);a[k++]=std::log1p(v2/100.);a[k++]=std::log1p(std::max(v1,v2)/100.);
   a[k++]=v1>=100000;a[k++]=v2>=100000;a[k++]=v1>=76000;a[k++]=v2>=76000;
   a[k++]=dd;a[k++]=center;a[k++]=edge==0;a[k++]=edge<=2;
   for(int j=1;j<=3;j++){int q=history[n-j],d=cd(i,q);a[k++]=std::min(d,6);a[k++]=d==1;a[k++]=d==2;a[k++]=ray(i,q)&&d<=4;}
   int num[3][4]{};double meanD[3]{};
   for(int p:history){int d=cd(i,p);int side=b.cells[p];if(d<=3)++num[side][d];meanD[side]+=d;}
   for(int side:{c,3-c}){for(int d=1;d<=3;d++)a[k++]=num[side][d];a[k++]=meanD[side]/(side==1?(n+1)/2:n/2);}
   for(int side:{c,3-c}){int ranks[6]{};for(int d=0;d<4;d++){const auto&p=s.patterns[side==1?s.rays.black(i,d):s.rays.white(i,d)];ranks[p.rank]++;}
    a[k++]=ranks[1];a[k++]=ranks[2];a[k++]=ranks[3]+ranks[4];a[k++]=ranks[1]+ranks[2]+ranks[3]+ranks[4]>=2;}
   bool late=n>=16;for(bool cond:{late,c==2}){for(int index:{0,1,7,11,15})a[k++]=cond?a[index]:0;}
   if(k!=K)return 5;
  }
  std::cout.write(reinterpret_cast<char*>(out.data()),sizeof(out));
 }
}
