// Reuse only the published Classic actor's geometry, board, fifth equivalence,
// static ranking / W6 evaluator and canonical triplets, not its phase logic.
#include "classic_core.hpp"
constexpr int Y_LIMIT=12, POOL=16, JOB_LIMIT=650000;
using Row=array<int,3>;using Rows=vector<Row>;
struct Job{
 Clock::time_point stop;int work=0,leaves=0;
 Engine engine(const Seq& h){Engine e{stop,0,0,{}};for(size_t i=0;i<h.size();i++)e.s.put(h[i],1+i%2);return e;}
 void finish(const Engine&e){work+=e.evals;leaves+=e.leaves;require(work<=JOB_LIMIT,"job work cap");require(Clock::now()<stop,"job time cap");}
 Rows fifth(const Seq& h,int needcount){ // all blank points ranked, deepen first max(16,N) distinct classes
  auto e=engine(h);Rows out;set<array<int,5>> seen;
  for(auto q:e.rank(1)){e.s.put(q.p,1);if(seen.insert(shape(e.s.seq)).second){auto w=e.sixth();out.push_back({q.p,w.p,w.v});}
   e.s.pop();if(int(out.size())==max(POOL,needcount))break;}
  finish(e);sort(out.begin(),out.end(),[](Row a,Row b){return a[2]!=b[2]?a[2]>b[2]:a[0]<b[0];});return out;
 }
 Rows fourth(const Seq& h,int lo,int upper){
  auto e=engine(h);auto ws=e.rank(2);finish(e);Rows out;
  for(int i=0;i<W4;i++){Seq s=h;s.push_back(ws[i].p);auto rs=fifth(s,upper);
   for(int n=lo;n<=upper&&n<=int(rs.size());++n)out.push_back({ws[i].p,n,rs[n-1][2]});}
  return out;
 }
 static Row choose4(const Rows& r,bool secondSwap){
  require(!r.empty(),"no feasible declaration");
  auto criterion=[&](Row q){return array<int,3>{secondSwap?abs(q[2]):q[2],q[0],q[1]};};
  return *min_element(r.begin(),r.end(),[&](Row a,Row b){return criterion(a)<criterion(b);});
 }
 static bool less_bal(Row a,Row b){return array<int,3>{abs(a[2]),a[0],a[1]}<array<int,3>{abs(b[2]),b[0],b[1]};}
 string encode(const Seq& action,const Rows& evidence){
  require(Clock::now()<stop,"job time cap");ostringstream o;o<<"{\"action\":[";
  for(size_t i=0;i<action.size();i++){o<<(i?",":"")<<action[i];}o<<"],\"rows\":[";
  for(size_t i=0;i<evidence.size();i++){auto t=evidence[i];o<<(i?",":"")<<"["<<t[0]<<","<<t[1]<<","<<t[2]<<"]";}
  o<<"],\"evals\":"<<work<<",\"leaves\":"<<leaves<<"}";return o.str();
 }
 string act(string rule,string phase,string owner,string actor,const Seq&h,int n,const Seq&options){
  bool soo=rule=="soosyrv8";require(soo||rule=="yamaguchi","invalid variant");
  require(owner=="A"||owner=="B","invalid owner");bool black=actor==owner;
  if(phase!="choose")require(options.empty(),"unexpected offers");
  auto e=engine(h);
  if(!h.empty()){require(h[0]==112,"center");if(h.size()>1)require(max(abs(h[1]%N-7),abs(h[1]/N-7))==1,"second ring");if(h.size()>2)require(max(abs(h[2]%N-7),abs(h[2]/N-7))<=2,"third ring");}
  if(phase=="triplet"){
   require(h.empty()&&actor=="A"&&owner=="A"&&n==0,"invalid triplet phase");Rows all;
   for(const auto& seq:triplets()){
    int code=seq[1]*NN+seq[2];auto options4=fourth(seq,1,soo?8:Y_LIMIT);
    if(soo){auto t=choose4(options4,true);all.push_back({code,0,abs(t[2])});}
    else for(int m=1;m<=Y_LIMIT;++m){Rows scope;for(auto t:options4)if(t[1]==m)scope.push_back(t);require(!scope.empty(),"unplayable proposed N");all.push_back({code,m,choose4(scope,false)[2]});}
   }
   Row winner=*min_element(all.begin(),all.end(),less_bal);
   Seq a{112,winner[0]/NN,winner[0]%NN};if(!soo)a.push_back(winner[1]);return encode(a,all);
  }
  if(phase=="swap3"||phase=="place4"){
   require(h.size()==3,"three stones required");
   require((soo&&n==0)||(!soo&&n>=1&&n<=221),"invalid count state");
   if(phase=="swap3")require(actor=="B"&&owner=="A","wrong swap3 actor");else require(!black,"not White for W4");
   Rows r=fourth(h,soo?1:n,soo?8:n);auto t=choose4(r,soo);
   if(phase=="swap3"){int vb=soo?abs(t[2]):t[2];return encode({int(vb>0)},r);}
   Seq a{t[0]};if(soo)a.push_back(t[1]);return encode(a,r);
  }
  require(n>0&&n<=(soo?8:221)&&h.size()==4,"missing/faulty count or four stones");
  if(phase=="swap4"||phase=="propose"){
   require(black,"only current black may act");require(phase!="swap4"||soo,"Yamaguchi has no second swap");
   Rows rs=fifth(h,n);require(int(rs.size())>=n,"not enough inequivalent legal fifths");
   if(phase=="swap4")return encode({int(rs[n-1][2]<0)},rs); // current BLACK may take WHITE
   Seq a;for(int i=0;i<n;i++)a.push_back(rs[i][0]);return encode(a,rs);
  }
  require(phase=="choose"&&!black&&int(options.size())==n,"invalid select stage");Rows r;set<array<int,5>> seen;
  for(int q:options){e.s.put(q,1);require(seen.insert(shape(e.s.seq)).second,"equivalent offer");auto w=e.sixth();r.push_back({q,w.p,w.v});e.s.pop();}
  finish(e);sort(r.begin(),r.end(),[](Row a,Row b){return a[2]!=b[2]?a[2]<b[2]:a[0]<b[0];});return encode({r[0][0],r[0][1]},r);
 }
};
int main(int argc,char**argv){
 if(argc!=2||(string(argv[1])!="A"&&string(argv[1])!="B"))return 2;
 string ln;while(getline(cin,ln)){
  if(ln=="END")return 0;
  try{Job j{Clock::now()+chrono::milliseconds(450)};istringstream in(ln);string rule,phase,owner,extra;int m,n,k,p;
   require(bool(in>>rule>>phase>>owner>>n>>m)&&m>=0&&m<=4,"bad history");Seq h,opts;
   for(int i=0;i<m;i++){require(bool(in>>p)&&valid(p),"invalid stone");h.push_back(p);}
   require(bool(in>>k)&&k>=0&&k<=221,"bad offer count");for(int i=0;i<k;i++){require(bool(in>>p)&&valid(p),"invalid fifth");opts.push_back(p);}
   require(!(in>>extra),"trailing tokens");cout<<j.act(rule,phase,owner,argv[1],h,n,opts)<<endl;
  }catch(const exception&x){cout<<"{\"error\":\""<<x.what()<<"\"}"<<endl;}
 }
 return 0;
}
