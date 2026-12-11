#include "renju_budget.hpp"
#include <array>

namespace gomoku {
namespace {
constexpr Move dirs[]={{1,0},{0,1},{1,1},{1,-1}};
Move off(Move p, Move d, int i) { return {p.x+i*d.x,p.y+i*d.y}; }
int value(const Board& b, Move p) { return b.at(p.x,p.y); }
bool known(Rule r) {
    return r==Rule::Freestyle || r==Rule::Standard || r==Rule::Renju || r==Rule::Caro;
}
// Treat the center as the hypothetical stone, irrespective of what an internal
// caller has put there. Public entry points check center occupancy separately.
int run(const Board& b, Move m, int c, Move d, int& lo, int& hi) {
    lo=-1; hi=1;
    while (value(b,off(m,d,lo))==c) --lo;
    while (value(b,off(m,d,hi))==c) ++hi;
    return hi-lo-1;
}
struct Runs { bool five=false, overline=false; };
Runs black_runs(const Board& b, Move m) {
    Runs s;
    for (auto d: dirs) {
        int l,h; int n=run(b,m,1,d,l,h);
        s.five |= n==5; s.overline |= n>5;
    }
    return s;
}

// Count distinct four-stone sets. The two winning ends of .XXXX. describe
// one four, while two distinct broken fours may intersect on the *same* axis.
bool double_four(const Board& b, Move m) {
    int count=0;
    for (auto d:dirs) {
        int seen[5], nseen=0;
        for (int start=-4; start<=0; ++start) {
            if (value(b,off(m,d,start-1))==1 || value(b,off(m,d,start+5))==1)
                continue; // the completion would make an overline
            int mask=0, stones=0, empty=0;
            for (int i=start;i<start+5;++i) {
                int v=value(b,off(m,d,i));
                if (v==1) {mask |= 1<<(i+4); ++stones;}
                else if (v==0) ++empty;
                else break;
            }
            if (stones!=4 || empty!=1) continue;
            bool duplicate=false;
            for (int k=0;k<nseen;++k) duplicate |= seen[k]==mask;
            if (!duplicate) { seen[nseen++]=mask; if (++count==2) return true; }
        }
    }
    return false;
}

// Up to 16 windows (four per axis) contain a newly placed stone. An open
// three has a *legal* extension to a straight four, not merely a visual
// pattern. Filter cheap geometric candidates before recursive foul checks.
struct Extension { int key; Move m; };
using Stop = std::chrono::steady_clock::time_point;
struct Expired {};
bool black_legal_placed(Board& b, Move m, const Stop* stop) {
    if (stop && std::chrono::steady_clock::now() >= *stop) throw Expired{};
    auto r=black_runs(b,m);
    if (r.five) return true; // RIF 9.2, even with a simultaneous foul
    if (r.overline || double_four(b,m)) return false;
    std::array<Extension,16> candidates{};
    int n=0;
    for (int axis=0; axis<4; ++axis) {
        Move d=dirs[axis];
        for (int start=-3;start<=0;++start) {
            if (value(b,off(m,d,start-1))!=0 || value(b,off(m,d,start+4))!=0 ||
                value(b,off(m,d,start-2))==1 || value(b,off(m,d,start+5))==1)
                continue; // both endpoints must complete an exact five
            int mask=0, stones=0, empty=0;
            Move extension;
            for(int i=start;i<start+4;++i) {
                Move p=off(m,d,i);
                int v=value(b,p);
                if (v==1) { ++stones; mask |= 1<<(i+3); }
                else if (v==0) { ++empty; extension=p; }
                else break;
            }
            if (stones==3 && empty==1)
                candidates[n++]={axis*128+mask,extension};
        }
    }
    if (n<2) return true;
    bool distinct=false;
    for (int k=1;k<n;++k) distinct |= candidates[k].key!=candidates[0].key;
    if (!distinct) return true;
    int first_key=-1;
    for (int k=0;k<n;++k) {
        const auto e=candidates[k];
        if (first_key==e.key) continue;
        b.set(e.m,1);
        // RIF definition of a three excludes a winning extension. Every
        // recursive invocation adds a stone; no heuristic depth cutoff.
        bool usable=!black_runs(b,e.m).five && black_legal_placed(b,e.m,stop);
        b.set(e.m,0);
        if (!usable) continue;
        if (first_key!=-1) return false;
        first_key=e.key;
    }
    return true;
}
bool legal_impl(const Board& board,Move m,int color,const Stop* stop) {
    if ((color!=1 && color!=2) || !known(board.rule) || board.at(m.x,m.y)!=0) return false;
    if (board.rule!=Rule::Renju || color!=1) return true;
    // Fewer than four nearby black stones cannot make any forbidden shape.
    int neighbors=0;
    for (auto d:dirs) {
        for (int sign:{-1,1}) {
            for (int i=1;i<=4;++i) {
                int v=value(board,off(m,d,i*sign));
                if (v==-1 || v==2) break;
                neighbors += v==1;
            }
        }
    }
    if (neighbors<4) return true;
    Board work=board;
    work.set(m,1);
    return black_legal_placed(work,m,stop);
}
}
bool Board::legal(Move m,int color) const { return legal_impl(*this,m,color,nullptr); }
std::optional<bool> legal_before(const Board& b,Move m,int c,Stop stop) {
    if (std::chrono::steady_clock::now()>=stop) return std::nullopt;
    try {
        bool result=legal_impl(b,m,c,&stop);
        if(std::chrono::steady_clock::now()<stop) return result;
    } catch(const Expired&) {}
    return std::nullopt;
}
bool Board::wins(Move m,int color) const {
    if ((color!=1 && color!=2) || !known(rule) || at(m.x,m.y)!=0) return false;
    for (auto d:dirs) {
        int lo,hi; int len=run(*this,m,color,d,lo,hi);
        if (rule==Rule::Freestyle || (rule==Rule::Renju && color==2)) {
            if (len>=5) return true;
        } else if (len==5) {
            if (rule!=Rule::Caro) return true;
            // Tournament standard Caro, not "overline wins" variants. Two
            // *opponent stones* block a five; the board edge is not a stone.
            int opp=3-color;
            if (value(*this,off(m,d,lo))!=opp || value(*this,off(m,d,hi))!=opp)
                return true;
        }
    }
    return false;
}
} // namespace gomoku
