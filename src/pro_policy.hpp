// Project-specific INFO opening extension, separate from INFO rule. This
// policy is part of the competitor, not the independent Python referee.
#pragma once
#include "gomoku.hpp"
#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <vector>

namespace gomoku::pro {
enum class Mode { None, Pro, LongPro, Invalid };
inline bool enabled(Mode m) { return m==Mode::Pro || m==Mode::LongPro; }
inline bool compatible(Mode m,int size,Rule rule) {
    return m==Mode::None || (enabled(m) && size==15 && rule==Rule::Standard);
}
inline bool permitted(Mode m,Move p,int color,int stones_already) {
    if (!enabled(m)) return m==Mode::None;
    if (color!=1 || (stones_already!=0 && stones_already!=2)) return true;
    int d=std::max(std::abs(p.x-7),std::abs(p.y-7));
    return stones_already==0 ? d==0 : d>=(m==Mode::Pro ? 3 : 4);
}

namespace detail {
// Change in static five-window potential from placing one stone. Windows
// containing both colors contribute zero; a placement also spoils enemy lines.
inline int gain(const Board& b, Move p, int color) {
    static constexpr int w[]{0,2,13,95,720,9000};
    static constexpr int dx[]{1,0,1,1},dy[]{0,1,1,-1};
    int score=0;
    for (int axis=0;axis<4;++axis) for (int off=-4;off<=0;++off) {
        const int x=p.x+off*dx[axis], y=p.y+off*dy[axis];
        const int endx=x+4*dx[axis], endy=y+4*dy[axis];
        if (x<0||y<0||endx<0||endy<0||x>=b.n||y>=b.n||endx>=b.n||endy>=b.n) continue;
        int mine=0,theirs=0;
        for (int j=0;j<5;++j) {
            int c=b.at(x+j*dx[axis],y+j*dy[axis]);
            mine+=c==color; theirs+=c==(3-color);
        }
        if (!theirs) score+=w[mine+1]-w[mine];
        if (!mine) score+=w[theirs];
    }
    return score;
}
}

// Complete one-ply ranking of every permitted empty black third placement,
// then compare the opponent's strongest one-ply reply for top choices.
// Choices depend on the actual white stone, not on referee-selected moves.
inline Move third_choice(const Board& initial,Mode mode,int millis) {
    using Clock=std::chrono::steady_clock;
    const auto until=Clock::now()+std::chrono::milliseconds(
        std::clamp(millis-1,0,400));
    struct Choice {Move p; int value;};
    std::vector<Choice> ranked;
    for(int y=0;y<initial.n;++y) for(int x=0;x<initial.n;++x) {
        Move p{x,y};
        if (initial.at(x,y)==0 && permitted(mode,p,1,2)) {
            const int center=std::abs(x-7)+std::abs(y-7);
            ranked.push_back({p,detail::gain(initial,p,1)*16-center});
        }
    }
    std::stable_sort(ranked.begin(),ranked.end(),[](auto a,auto b){return a.value>b.value;});
    if (ranked.empty()) return {};
    Board b=initial;
    int best=-10000000; Move chosen=ranked.front().p;
    for (size_t i=0;i<std::min<size_t>(ranked.size(),32);++i) {
        if (Clock::now()>=until) break;
        auto a=ranked[i]; b.set(a.p,1);
        int penalty=0;
        for(int y=0;y<b.n;++y) for(int x=0;x<b.n;++x)
            if (!b.at(x,y)) penalty=std::max(penalty,detail::gain(b,{x,y},2));
        b.set(a.p,0);
        int value=a.value-penalty*16;
        if(value>best) {best=value; chosen=a.p;}
    }
    return chosen;
}
}
