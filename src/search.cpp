// Deterministic selective alpha-beta search. Pattern scores guide ordering, never
// substitute for the rule referee when declaring a win or playing a move.
#include "gomoku.hpp"
#include "caro_parry.hpp"
#include "offensive_vcf.hpp"
#include "renju_proof.hpp"
#if defined(GOMOKU_TRACE_RENJU_PROOF) || defined(GOMOKU_TRACE_DEPTH_PROFILE)
#include <cstdio>
#endif
#include "ray_codes.hpp"
#include "root_split_probe.hpp"
#include "root_split_resource.hpp"
#include <atomic>
#include <memory>
#include <thread>
#include <system_error>
#include <algorithm>
#include <array>
#include <chrono>
#include <cstdint>
#include <cstdlib>
#include <vector>

namespace gomoku {
namespace {
using Clock=std::chrono::steady_clock;
Clock::time_point budget_stop(Clock::time_point t,int ms){
    return t+std::chrono::milliseconds(std::max(0,ms-std::max(1,std::min(150,ms/20))));
}
constexpr int MATE=100000000, INF=MATE+100000;
struct Pattern {int rank, score;}; // rank 5 already five; 4 open four; 3 four; 2 open three
bool five(const std::array<int,9>& a) {
    for(int s=0;s<=4;++s){int i=s;while(i<s+5&&a[i]==1)++i;if(i==s+5)return true;}
    return false;
}
int finishes(std::array<int,9>& a) {
    int n=0;for(int i=0;i<9;++i)if(!a[i]){a[i]=1;n+=five(a);a[i]=0;}return n;
}
Pattern classify(std::array<int,9> a){
    if(five(a))return {5,4000000};
    const int w=finishes(a);
    if(w>=2)return {4,750000};
    if(w==1)return {3,100000};
    int straight3=0,closed3=0;for(int i=0;i<9;++i)if(!a[i]){
        a[i]=1;int n=finishes(a);a[i]=0;straight3+=(n>=2);closed3+=(n==1);
    }
    if(straight3)return {2,11000+straight3*450};
    if(closed3>=2)return {1,1300+closed3*65};
    int best=0,sum=0;
    for(int s=0;s<=4;++s){int count=0;bool blocked=false;for(int i=s;i<s+5;++i){blocked|=a[i]==2;count+=a[i]==1;}
        if(!blocked){best=std::max(best,count);sum+=count*count;}}
    return {0,best==0?0:best*best*10+sum};
}
const std::array<Pattern,6561>& table(){
    static const auto t=[](){std::array<Pattern,6561> out{};for(int i=0;i<6561;++i){
        int x=i;std::array<int,9>a{};a[4]=1;for(int j=0;j<9;++j)if(j!=4){a[j]=x%3;x/=3;}out[i]=classify(a);}return out;}();
    return t;
}
struct Threat {int score=0;bool five=false;};
struct Candidate {Move m; int own=0,opp=0,order=0; bool win=false,block=false;};
struct TT {std::uint64_t key=0;int depth=-1,score=0,flag=0,move=-1;};
std::uint64_t scramble(std::uint64_t z){
    z+=0x9e3779b97f4a7c15ULL;z=(z^(z>>30))*0xbf58476d1ce4e5b9ULL;
    z=(z^(z>>27))*0x94d049bb133111ebULL;return z^(z>>31);
}
struct Search {
    Board b; Clock::time_point until; bool expired=false;
    const std::array<Pattern,6561>& patterns;std::vector<TT> tt;
    std::vector<std::array<std::uint64_t,3>> keys; std::uint64_t hash=0;
    RayCodes rays;
    int iteration_ceiling=10;
    bool fixed_membership=false;
    bool count_nodes=false;std::uint64_t evaluated=0;
    std::vector<int> near; int stones=0;
    Search(const Board& original,int millis,bool stock_tt=true):b(original),
        until(budget_stop(Clock::now(),millis)),
        patterns(table()),tt(stock_tt?(1u<<16):0),keys(b.n*b.n),rays(b),near(b.n*b.n,0){
        for(int i=0;i<b.n*b.n;++i){int x=i%b.n,y=i/b.n;
            for(int c=1;c<=2;++c)keys[i][c]=scramble(i*2+c);
            if(b.cells[i]){hash^=keys[i][b.cells[i]];change_near({x,y},1);++stones;}
        }
    }
    bool time_up(){if(!expired&&Clock::now()>=until)expired=true; return expired;}
    int idx(Move m)const{return m.y*b.n+m.x;}
    void change_near(Move m,int delta){
        for(int y=std::max(0,m.y-2);y<=std::min(b.n-1,m.y+2);++y)
            for(int x=std::max(0,m.x-2);x<=std::min(b.n-1,m.x+2);++x)near[y*b.n+x]+=delta;
    }
    void put(Move m,int c){const int i=idx(m);b.set(m,c);rays.change(i,c,+1);hash^=keys[i][c];change_near(m,1);++stones;}
    void pop(Move m,int c){const int i=idx(m);b.set(m,0);rays.change(i,c,-1);hash^=keys[i][c];change_near(m,-1);--stones;}
    void threats(int i,Threat& bl,Threat& wh)const{
        int ct[2][6]{};
        int scores[2]{};
        for(int d=0;d<4;++d){
            const Pattern p[]={patterns[rays.black(i,d)],patterns[rays.white(i,d)]};
            for(int c=0;c<2;++c){scores[c]+=p[c].score;++ct[c][p[c].rank];}
        }
        for(int c=0;c<2;++c){
            if(ct[c][3]>=2)scores[c]+=570000;
            else if(ct[c][3]&&ct[c][2])scores[c]+=155000;
            else if(ct[c][2]>=2)scores[c]+=76000;
        }
        bl={scores[0],ct[0][5]!=0};wh={scores[1],ct[1][5]!=0};
    }
    std::vector<Candidate> generate(int color){
        std::vector<Candidate> v;v.reserve(b.cells.size()/2);
        for(int i=0;i<b.n*b.n;++i)if(b.cells[i]==0&&near[i]){
            Candidate a;a.m={i%b.n,i/b.n};Threat t[2];threats(i,t[0],t[1]);
            const auto& me=t[color-1];const auto& opp=t[2-color];a.own=me.score;a.opp=opp.score;
            if(me.five){a.win=b.wins(a.m,color)&&b.legal(a.m,color);if(!a.win)a.own=0;}
            if(opp.five){a.block=b.wins(a.m,3-color)&&b.legal(a.m,3-color);if(!a.block)a.opp=0;}
            // Slight tempo bias, then proximity to centre for equal patterns.
            a.order=std::max(a.own,a.opp*9/10)+std::min(a.own,a.opp)/4-
                (std::abs(2*a.m.x-(b.n-1))+std::abs(2*a.m.y-(b.n-1)))/2;
            v.push_back(a);
        }
        return v;
    }
    static bool better(const Candidate& a,const Candidate& b){
        if(a.win!=b.win)return a.win>b.win;
        if(a.block!=b.block)return a.block>b.block;
        if(a.order!=b.order)return a.order>b.order;
        return a.m.y==b.m.y?a.m.x<b.m.x:a.m.y<b.m.y;
    }
    Move fallback(int c){
        Move best{-1,-1};int dist=100000;
        for(int y=0;y<b.n;++y)for(int x=0;x<b.n;++x){
            int d=std::abs(2*x-(b.n-1))+std::abs(2*y-(b.n-1)); Move m{x,y};
            if(d<dist&&b.at(x,y)==0&&b.legal(m,c)){best=m;dist=d;}
        }return best;
    }
    int static_value(const std::vector<Candidate>& v,int c){
        // Only the strongest legal threat needs exact Renju validation. Limit the
        // score to well below a proven terminal result.
        int own=0,other=0;
        for(const auto& a:v){
            if(a.own>own&&(b.rule!=Rule::Renju||c!=1||b.legal(a.m,c)))own=a.own;
            if(a.opp>other&&(b.rule!=Rule::Renju||c!=2||b.legal(a.m,3-c)))other=a.opp;
        }
        return own-other*3/4;
    }
    // Only called when there is a verified Caro threat and no immediate own win.
    bool caro_blocks(std::vector<Candidate>& v,int c){
        std::vector<Move> threats;
        for(const auto& a:v)if(a.block)threats.push_back(a.m);
        auto safe=caro::parries(b,c,threats);
        if(safe.empty())return false;
        for(auto& a:v)a.block=false;
        for(Move m:safe){
            auto i=std::find_if(v.begin(),v.end(),[&](const Candidate& a){return a.m.x==m.x&&a.m.y==m.y;});
            if(i!=v.end())i->block=true;
            else { Candidate extra;extra.m=m;extra.block=true;v.push_back(extra); }
        }return true;
    }
    int search(int c,int depth,int ply,int alpha,int beta) {
        if(count_nodes)++evaluated;
        if(time_up())return 0;
        if(stones>=b.n*b.n)return 0;
        const std::uint64_t key=hash^(c==1?0x98706fd01d9ecc45ULL:0xa01957d3523c690dULL);
        const int aorig=alpha,borig=beta;
        const auto slot=key&(tt.size()-1);TT& e=tt[slot];int hint=-1;

        if(e.depth>=0&&e.key==key){hint=e.move;if(depth>=0&&e.depth>=depth){
            if(e.flag==0)return e.score;
            if(e.flag==1)alpha=std::max(alpha,e.score);else beta=std::min(beta,e.score);
            if(alpha>=beta)return e.score;}}
        auto v=generate(c);bool block=false;
        for(const auto& a:v){if(a.win)return MATE-ply;block|=a.block;}
        if(!block&&depth<=0)return static_value(v,c);
        if(block && b.rule==Rule::Caro){
            if(!caro_blocks(v,c))return -MATE+ply+1; // all legal single-turn parries excluded
        }else{
            int nblock=0;for(const auto& a:v)nblock+=a.block;
            if(nblock>=2)return -MATE+ply+1;
        }
        if(block&&depth<=-3)return static_value(v,c); // bound forced-block extensions
        const int limit=ply==1?15:(depth>=3?10:8);
        if(fixed_membership){
            // Standard legal empties only. Fix selectable membership before
            // timing-independent TT move ordering; a hint may never widen it.
            std::sort(v.begin(),v.end(),better);
            if(block){auto it=std::find_if(v.begin(),v.end(),[](auto& a){return !a.block;});v.erase(it,v.end());}
            if(v.size()>static_cast<size_t>(limit))v.resize(limit);
            auto it=std::find_if(v.begin(),v.end(),[&](auto& a){return idx(a.m)==hint;});
            if(it!=v.end())std::rotate(v.begin(),it,it+1);
        }else{
            if(hint>=0)for(auto& a:v)if(idx(a.m)==hint)a.order+=12000000;
            std::sort(v.begin(),v.end(),better);
        }
        int seen=0,best=-INF,bestmove=-1;
        for(auto& a:v){if(block&&!a.block)break;if(!b.legal(a.m,c))continue;
            put(a.m,c);int val=-search(3-c,depth-1,ply+1,-beta,-alpha);pop(a.m,c);
            if(expired)return 0;
            if(val>best){best=val;bestmove=idx(a.m);}
            alpha=std::max(alpha,val);if(alpha>=beta||++seen>=limit)break;
        }
        if(best==-INF)best=block?-MATE+ply+1:(fallback(c).x<0?0:static_value(v,c));
        if(depth>=0 && (!e.depth||e.key!=key||e.depth<=depth))
            e={key,depth,best,best<=aorig?2:best>=borig?1:0,bestmove};
        return best;
    }
    // All trials/epochs are owned by exactly one worker. A stable initial
    // bound avoids racy shared alpha, and is honest about fail-low bounds.
    Move split(int c,std::vector<Candidate> legal,Move best,int team,int fixed,RootProbe* log){
        team=std::min(team,static_cast<int>(legal.size()));
        // A fixed storage budget, independent of requested team size. A table
        // follows its root between depths, never two workers at the same time.
        std::vector<std::vector<TT>> per_root(b.cells.size());
        for(auto& m:legal)per_root[idx(m.m)].resize(4096);
        fixed_membership=true;std::vector<TT>().swap(tt);
        std::vector<std::unique_ptr<Search>> clones;
        for(int i=1;i<team && !time_up();++i)clones.push_back(std::make_unique<Search>(*this));
        std::vector<Search*> w{this};for(auto& s:clones)w.push_back(s.get());
        for(auto* s:w)s->count_nodes=log!=nullptr;
        if(log)log->team=static_cast<int>(w.size());
        const auto full=fixed>0;
        for(int d=1;d<=(fixed?std::abs(fixed):iteration_ceiling)&&!time_up();++d){
            auto pivot=std::find_if(legal.begin(),legal.end(),[&](auto x){return x.m.x==best.x&&x.m.y==best.y;});
            if(pivot!=legal.end())std::rotate(legal.begin(),pivot,pivot+1);
            std::vector<int> scores(legal.size(),-INF);std::atomic<std::size_t> next{1};std::atomic<bool> fault{false};
            auto evaluate=[&](Search& s,std::size_t k,int alpha){
                const auto m=legal[k].m;auto& slice=per_root[s.idx(m)];
                s.tt.swap(slice);s.put(m,c);
                // Integer zero-width scout. Only a proven strict improvement
                // is re-searched at the full upper end before selection.
                int val;
                if(alpha==-INF)val=-s.search(3-c,d-1,1,-INF,INF);
                else{
                    val=-s.search(3-c,d-1,1,-alpha-1,-alpha);
                    if(val>alpha && !s.expired)val=-s.search(3-c,d-1,1,-INF,-alpha);
                    else val=alpha; // upper bound; cannot displace the first PV
                }
                scores[k]=val;s.pop(m,c);s.tt.swap(slice);
            };
            // Youngest brother first. Only the first completed fixed root
            // score is shared; no thread writes another worker's board/TT.
            evaluate(*this,0,-INF);if(expired)break;
            const int a=full?-INF:scores[0];
            auto process=[&](Search* s){try{while(!fault.load(std::memory_order_relaxed)&&!s->time_up()){
                auto k=next.fetch_add(1,std::memory_order_relaxed);if(k>=legal.size())break;
                evaluate(*s,k,a);
            }}catch(...){fault.store(true,std::memory_order_relaxed);}};
            std::vector<std::thread> jobs;jobs.reserve(w.size()-1);
            try{for(size_t j=1;j<w.size();++j)jobs.emplace_back(process,w[j]);}
            catch(const std::system_error&){/* remaining workers/parent still drain the queue */}
            process(this);for(auto& job:jobs)job.join(); // no word of result until all joined
            if(fault.load()||Clock::now()>=until||std::any_of(w.begin(),w.end(),[](Search* s){return s->expired;}))break;
            auto it=std::max_element(scores.begin(),scores.end());int score=*it;best=legal[it-scores.begin()].m;
            if(log){log->depth=d;log->score=score;if(fixed)log->ordered_scores=scores;}
            if(score>=MATE-d-1&&!fixed)break;
        }
        if(log)for(auto s:w)log->nodes+=s->evaluated;
        return best;
    }
    Move run(int c,bool ordinary_renju=false,int team=0,int fixed=0,RootProbe* log=nullptr){
#ifdef GOMOKU_TRACE_DEPTH_PROFILE
        std::fprintf(stderr,"DEPTH_PROFILE ceiling=%d team=%d\n",iteration_ceiling,std::max(team,1));
#endif
        if(stones==0){Move m{b.n/2,b.n/2};return b.legal(m,c)?m:fallback(c);}
        auto v=generate(c);std::sort(v.begin(),v.end(),better);
        bool block=false;for(const auto& a:v){if(a.win)return a.m;block|=a.block;}
        if(block && b.rule==Rule::Caro){
            if(!caro_blocks(v,c))return v.front().m; // cannot stop immediate win; keep legal threat block
            std::sort(v.begin(),v.end(),better);
        }
        std::vector<Candidate> legal;
        for(auto a:v){if(block&&!a.block)break;if(b.legal(a.m,c))legal.push_back(a);if(legal.size()>=24)break;}
        if(legal.empty())return fallback(c);
        Move best=legal.front().m;
        if(legal.size()==1||time_up())return best;
        // Inspect refutations against the entire local frontier, not just
        // already high-ranked replies. A forced blocking point is a useful
        // alternative to try *before* making a seemingly forcing four.
        const auto left=std::chrono::duration_cast<std::chrono::milliseconds>(until-Clock::now()).count();
        if(ordinary_renju && b.rule==Rule::Renju && b.n==15 && stones>=6 && !block && left>=40){
            // Same absolute turn deadline as search. Never extend the turn on failure.
            const auto end=std::min(until,Clock::now()+std::chrono::milliseconds(
                std::min<long long>(5,left/20)));
            const auto cert=renju_proof::find(b,c,3,end,true);
#ifdef GOMOKU_TRACE_RENJU_PROOF
            std::fprintf(stderr,"RENJU_ORDINARY_PROOF %zu\n",cert.attacks.size());
#endif
            if(!cert.attacks.empty() && Clock::now()<end)return cert.attacks.front();
        }
        if(!fixed && (b.rule==Rule::Freestyle || b.rule==Rule::Standard) && b.n==15 && left>=40){
            using namespace forced_reply;
            const bool exact=b.rule==Rule::Standard;
            Bits ours,theirs;
            for(int y=0;y<15;++y)for(int x=0;x<15;++x){int side=b.at(x,y);
                if(side==c)ours.set(20*y+x);else if(side)theirs.set(20*y+x);}
            // Both tactical probes share this existing absolute window. Give
            // the own-turn proof only a small slice before defensive screening.
            const auto t0=Clock::now();
            const auto end=std::min(until,t0+std::chrono::milliseconds(std::min<long long>(350,left/4)));
            const auto own_end=std::min(end,t0+std::chrono::milliseconds(std::min<long long>(24,left/20)));
            Move attack=own_attack(b,c,ours,theirs,Probe{own_end});
            if(attack.x>=0)return attack;
            std::vector<Candidate> pool;
            for(auto a:v){if(block&&!a.block)break;if(b.legal(a.m,c))pool.push_back(a);}
            const int n=static_cast<int>(pool.size());
            std::vector<int> queue,mark(n,0),loc(300,-1);
            std::vector<bool> queued(n);
            for(int i=0;i<n;++i)loc[20*pool[i].m.y+pool[i].m.x]=i;
            auto add=[&](int i){if(i>=0&&!queued[i]){queue.push_back(i);queued[i]=true;}};
            for(int i=0;i<std::min(24,n);++i){
                if(pool[i].own<100000)continue;
                auto positions=ours;positions.set(20*pool[i].m.y+pool[i].m.x);
                Bits force=forced_reply::wins(positions,theirs,exact);
                if(force.count()==1)for(int k=0;k<300;++k)if(force[k]){add(loc[k]);break;}
            }
            for(int i=0;i<n;++i)add(i);
            bool any_refuted=false;
            for(int i:queue){
                if(mark[i]||Clock::now()>=end)continue;
                Move m=pool[i].m; auto d=ours;d.set(20*m.y+m.x);
                // A hard query must not monopolize all the time intended for
                // screening other defenses. Never treat a timeout as a proof.
                auto slice=std::chrono::milliseconds(std::max<long long>(2,std::min<long long>(18,left/22)));
                Probe p{std::min(end,Clock::now()+slice)};
                Cert witness;
                if(p.bounded(theirs,d,witness,exact)){
                    mark[i]=2;any_refuted=true;
                    // A concrete winning line often refutes many low-priority
                    // defenses as well. Recheck the line anew, including every
                    // counter-win and actual winning endpoints, before removal.
                    for(int k=0;k<n&&Clock::now()<end;++k)if(!mark[k]){
                        auto d2=ours;d2.set(20*pool[k].m.y+pool[k].m.x);
                        if(p.replay(theirs,d2,witness,exact))mark[k]=2;
                    }
                }else if(Clock::now()>=p.stop){mark[i]=3;}
                else if(pool[i].own>=100000 && p.poisoned(b,m,c)){
                    mark[i]=2;any_refuted=true;
                }else mark[i]=Clock::now()>=p.stop?3:1;
            }
            if(any_refuted){
                std::vector<Candidate> vetted,unseen;
                for(int i=0;i<n;++i){
                    if(mark[i]==1)vetted.push_back(pool[i]);
                    else if(mark[i]!=2)unseen.push_back(pool[i]);
                }
                // Prefer an examined option if present. "Examined" means no
                // certificate in this bounded family, not game-theoretic safety.
                if(vetted.empty())vetted.swap(unseen);
                if(!vetted.empty()){
                    if(vetted.size()>24)vetted.resize(24);
                    legal.swap(vetted);best=legal.front().m;
                }
            }
        }
        if(team>0 && b.rule==Rule::Standard && b.n==15){
            try{return split(c,legal,best,team,fixed,log);}catch(const std::bad_alloc&){return best;}
        }
        count_nodes=log!=nullptr;
        for(int depth=1;depth<=(fixed?std::abs(fixed):iteration_ceiling);++depth){
            int a=-INF,value=-INF;Move next=best;
            // Keep the previous principal move first to improve alpha-beta pruning.
            auto position=std::find_if(legal.begin(),legal.end(),[&](const Candidate& x){return x.m.x==best.x&&x.m.y==best.y;});
            if(position!=legal.end())std::rotate(legal.begin(),position,position+1);
            for(auto& m:legal){put(m.m,c);int score=-search(3-c,depth-1,1,-INF,-a);pop(m.m,c);
                if(expired){if(log)log->nodes=evaluated;return best;}
                if(score>value){value=score;next=m.m;}a=std::max(a,score);
                if(value>=MATE-depth-1)break;
            }best=next;if(log){log->depth=depth;log->score=value;log->nodes=evaluated;}if(value>=MATE-depth-1||time_up())break;
        }
        return best;
    }
};
}
RootProbe root_split_probe(const Board& b,int c,int ms,int threads,int fixed,bool stock){
    RootProbe out;if(b.rule!=Rule::Standard||b.n!=15||b.cells.size()!=225||(c!=1&&c!=2))return out;
    auto deadline=budget_stop(Clock::now(),ms);auto r=root_split::resources(threads);Search search(b,ms,stock);search.until=deadline;
    out.move=search.run(c,false,stock?0:r.team,fixed,&out);out.returned_by_guard=out.depth==0;
    return out;
}
Move choose_standard_threaded_move(const Board& b,int c,int ms,int request,bool deep_search){
    const int cap=standard_iteration_ceiling(deep_search,ms);
    const bool deep=cap>10;
    if((request<=1 && !deep) || ms<175 || b.rule!=Rule::Standard||b.n!=15)return choose_move(b,c,ms);
    if((c!=1&&c!=2)||b.cells.size()!=225)return {-1,-1};
    if(request<=1){Search s(b,ms);s.iteration_ceiling=cap;return s.run(c);}
    auto deadline=budget_stop(Clock::now(),ms);auto r=root_split::resources(std::min(request,3));Search s(b,ms,r.team<=1);s.until=deadline;
    s.iteration_ceiling=cap;
    return s.run(c,false,r.team>1?r.team:0);
}
Move choose_ordinary_renju_move(const Board& b,int color,int millis){
    if(b.rule!=Rule::Renju||b.n!=15||b.cells.size()!=225||(color!=1&&color!=2))return {-1,-1};
    return Search(b,millis).run(color,true);
}
Move choose_move(const Board& b,int color,int millis) {
    if((color!=1&&color!=2)||b.n<=0||b.cells.size()!=static_cast<std::size_t>(b.n)*b.n)return {-1,-1};
    return Search(b,millis).run(color);
}
}
