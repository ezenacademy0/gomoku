// Two-seat opening policy only, not an ordinary-placement or tournament engine.
// Input on one line: stage blackOwner n chronological-positions m B5-offers.
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdlib>
#include <iostream>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
using Clock=chrono::steady_clock;
constexpr int N=15, NN=225, W4=6, B5=8, MAX_EVAL=340000;
using Seq=vector<int>;
void require(bool ok,const char* m){if(!ok)throw runtime_error(m);}
bool valid(int p){return p>=0&&p<NN;}
struct Geo{
 array<vector<int>,NN> lines;
 int n=0;int delta[3][6][6]{};
 static int value(int b,int w){static const int val[]{0,1,8,42,240,4000,4000};return b&&w?0:val[b]-val[w];}
 Geo(){
  for(int y=0;y<N;y++)for(int x=0;x<N;x++)for(auto [dx,dy]:{pair<int,int>{1,0},{0,1},{1,1},{1,-1}}){
   int u=x+4*dx,v=y+4*dy;if(u<0||u>=N||v<0||v>=N)continue;
   for(int i=0;i<5;++i)lines[(y+i*dy)*N+x+i*dx].push_back(n);
   n++;
  }
  require(n==572,"geometry");for(int b=0;b<=5;b++)for(int w=0;w<=5;w++){
   delta[1][b][w]=value(b+1,w)-value(b,w);delta[2][b][w]=value(b,w+1)-value(b,w);
  }
 }
};
static const Geo G;
struct State{
 array<int,NN> used{};array<int,572>b{},w{};int value=0;Seq seq;
 int next(int p,int c)const{int a=value;for(int l:G.lines[p])a+=G.delta[c][b[l]][w[l]];return a;}
 void put(int p,int c){require(valid(p)&&!used[p]&&c==1+int(seq.size()%2),"bad history");value=next(p,c);for(int l:G.lines[p])++(c==1?b:w)[l];used[p]=c;seq.push_back(p);}
 void pop(){int p=seq.back(),c=used[p];for(int l:G.lines[p])--(c==1?b:w)[l];used[p]=0;seq.pop_back();for(int l:G.lines[p])value-=G.delta[c][b[l]][w[l]];}
};
pair<int,int> transform(int x,int y,int sym){if(sym>=4)x=-x;for(int i=0;i<sym%4;++i){int t=x;x=-y;y=t;}return {x,y};}
array<int,5> shape(const Seq& seq){
 require(seq.size()==5,"expected 5");array<int,5> best;best.fill(10000);
 for(int sym=0;sym<8;sym++){array<pair<int,int>,5> v;int loX=100,loY=100;
  for(int i=0;i<5;i++){v[i]=transform(seq[i]%N,seq[i]/N,sym);loX=min(loX,v[i].first);loY=min(loY,v[i].second);}
  array<int,5>key;for(int i=0;i<5;i++)key[i]=2*((v[i].second-loY)*N+v[i].first-loX)+i%2;
  sort(key.begin(),key.end());best=min(key,best);
 }return best;
}
vector<Seq> triplets(){
 set<pair<int,int>>seen;vector<Seq>ret;
 for(int y=6;y<=8;y++)for(int x=6;x<=8;x++){int w=y*N+x;if(w==112)continue;
  for(int v=5;v<=9;v++)for(int u=5;u<=9;u++){int b=v*N+u;if(b==112||b==w)continue;pair<int,int> key{NN,NN};
   for(int s=0;s<8;s++){auto [xw,yw]=transform(x-7,y-7,s);auto [xb,yb]=transform(u-7,v-7,s);key=min(key,make_pair((yw+7)*N+xw+7,(yb+7)*N+xb+7));}
   if(seen.insert(key).second)ret.push_back({112,key.first,key.second});
  }
 }
 require(ret.size()==26,"opening class count");sort(ret.begin(),ret.end());return ret;
}
struct Opt{int p,v,next=-1;};
bool hi(Opt a,Opt b){return a.v!=b.v?a.v>b.v:a.p<b.p;}
bool lo(Opt a,Opt b){return a.v!=b.v?a.v<b.v:a.p<b.p;}
struct Engine{
 Clock::time_point stop;int evals=0,leaves=0;State s;
 void tick(){require(++evals<=MAX_EVAL,"work limit");if(evals%128==0)require(Clock::now()<stop,"deadline");}
 int score(int p,int c){tick();return s.next(p,c);}
 vector<Opt> rank(int c){
  vector<Opt> r;for(int p=0;p<NN;p++)if(!s.used[p])r.push_back({p,score(p,c)});
  sort(r.begin(),r.end(),c==1?hi:lo);return r;
 }
 Opt sixth(){
  require(s.seq.size()==5,"sixth phase");Opt best{-1,1000000};
  for(int p=0;p<NN;p++)if(!s.used[p]){Opt x{p,score(p,2)};leaves++;if(lo(x,best))best=x;}
  return best;
 }
 vector<Opt> offers(){
  require(s.seq.size()==4,"fourth required");vector<Opt> kept;set<array<int,5>>classes;
  for(auto item:rank(1)){
   s.put(item.p,1);
   if(classes.insert(shape(s.seq)).second){auto w=sixth();kept.push_back({item.p,w.v,w.p});}
   s.pop();if(int(kept.size())==B5)break;
  }
  require(kept.size()>=2,"not enough different classes");sort(kept.begin(),kept.end(),hi);return kept;
 }
 vector<Opt> fourth(){
  require(s.seq.size()==3,"triplet required");auto vr=rank(2);vr.resize(W4);
  for(auto& v:vr){s.put(v.p,2);auto pair=offers();v.v=pair[1].v;s.pop();}
  sort(vr.begin(),vr.end(),lo);return vr;
 }
 string out(const vector<int>&act,const vector<Opt>&candidates){
  require(Clock::now()<stop,"deadline");ostringstream o;o<<"{\"action\":[";
  for(size_t i=0;i<act.size();i++)o<<(i?",":"")<<act[i];
  o<<"],\"branches\":[";for(size_t i=0;i<candidates.size();i++){auto v=candidates[i];o<<(i?",":"")<<"["<<v.p<<","<<v.v<<","<<v.next<<"]";}
  o<<"],\"static_evals\":"<<evals<<",\"sixth_leaves\":"<<leaves<<"}";return o.str();
 }
 string act(const string&stage,string owner,string actor,const Seq& hist,const Seq& pair){
  for(size_t i=0;i<hist.size();i++)s.put(hist[i],1+i%2);
  const bool black=owner==actor;
  require(owner=="A"||owner=="B","bad owner");require(stage=="choose"||pair.empty(),"unexpected offers");
  if(!hist.empty()){require(hist[0]==112,"center");if(hist.size()>1)require(max(abs(hist[1]%N-7),abs(hist[1]/N-7))==1,"second ring");if(hist.size()>2)require(max(abs(hist[2]%N-7),abs(hist[2]/N-7))<=2,"third ring");}
  if(stage=="triplet"){
   require(actor=="A"&&owner=="A"&&hist.empty(),"wrong proposer");vector<Opt> all;auto cls=triplets();int bal=-1,idx=-1;
   for(size_t i=0;i<cls.size();i++){for(int j=0;j<3;j++)s.put(cls[i][j],1+j%2);int v=fourth().front().v;for(int j=0;j<3;j++)s.pop();
    all.push_back({cls[i][1]*NN+cls[i][2],v});if(idx<0||abs(v)<bal){idx=i;bal=abs(v);}
   }auto choice=cls[idx];return out(choice,all);
  }
  if(stage=="swap3"||stage=="place4"){
   require(hist.size()==3,"bad stage history");
   if(stage=="swap3")require(actor=="B"&&owner=="A","wrong swap actor");else require(!black,"wrong fourth actor");
   auto vr=fourth();return out({stage=="swap3"?int(vr[0].v>0):vr[0].p},vr);
  }
  if(stage=="propose"){
   require(black&&hist.size()==4,"wrong offer actor");auto vr=offers();return out({vr[0].p,vr[1].p},vr);
  }
  if(stage=="choose"){
   require(!black&&hist.size()==4&&pair.size()==2,"wrong choose actor");vector<Opt> vr;set<array<int,5>> classes;
   for(int p:pair){s.put(p,1);require(classes.insert(shape(s.seq)).second,"equivalent fifth");auto w=sixth();vr.push_back({p,w.v,w.p});s.pop();}
   sort(vr.begin(),vr.end(),lo);return out({vr[0].p,vr[0].next},vr);
  }
  throw runtime_error("unknown stage");
 }
};
int main(int argc,char**argv){
 if(argc!=2||(string(argv[1])!="A"&&string(argv[1])!="B"))return 2;
 string ln;while(getline(cin,ln)){
  if(ln=="END")return 0;
  try{Engine e{Clock::now()+chrono::milliseconds(450),0,0,{}};istringstream in(ln);string stage,owner,extra;int n,m,p;
   require(bool(in>>stage>>owner>>n)&&n>=0&&n<=4,"bad history length");Seq h,pair;
   for(int i=0;i<n;i++){require(bool(in>>p)&&valid(p),"bad input cell");h.push_back(p);}
   require(bool(in>>m)&&m>=0&&m<=2,"bad offer length");for(int i=0;i<m;i++){require(bool(in>>p)&&valid(p),"bad input offer");pair.push_back(p);}
   require(!(in>>extra),"trailing data");cout<<e.act(stage,owner,argv[1],h,pair)<<endl;
  }catch(const exception& x){cout<<"{\"error\":\""<<x.what()<<"\"}"<<endl;}
 }
}
