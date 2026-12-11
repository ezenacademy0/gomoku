// Exact rolling base-3 input codes for the search pattern table.
// No score, legality, node-selection or tactical logic lives in the cache.
#pragma once
#include "gomoku.hpp"
#include <array>
#include <cassert>
#include <cstdint>
#include <vector>

namespace gomoku {
class RayCodes {
    using Word=std::uint16_t;
    struct AxisCodes {Word black=0, white=0;};
    struct Edit {Word dest=0, weight=0;};
    struct Impact {int count=0; std::array<Edit,32> items;};
    std::vector<AxisCodes> codes;  // point * 4 + axis
    std::vector<Impact> impact;    // at most eight affected centers per axis
public:
    explicit RayCodes(const Board& b):codes(4*b.cells.size()),impact(b.cells.size()) {
        assert(b.cells.size()<=16384); // destination index fits a 16-bit word
        constexpr int dx[]{1,0,1,1},dy[]{0,1,1,-1};
        for(int i=0;i<b.n*b.n;++i) for(int d=0;d<4;++d) {
            const int dest=4*i+d; auto& v=codes[dest]; int weight=1;
            for(int t=-4;t<=4;++t) if(t) {
                const int x=i%b.n+t*dx[d],y=i/b.n+t*dy[d],s=b.at(x,y);
                // Edge or opponent=2, empty=0, friendly=1; center is implicit.
                v.black+=weight*(s==0?0:(s==1?1:2));
                v.white+=weight*(s==0?0:(s==2?1:2));
                if(s>=0) {
                    auto& inv=impact[y*b.n+x];
                    inv.items[inv.count++]={static_cast<Word>(dest),static_cast<Word>(weight)};
                }
                weight*=3;
            }
        }
    }
    int black(int i,int d) const {return codes[4*i+d].black;}
    int white(int i,int d) const {return codes[4*i+d].white;}
    void change(int i,int color,int sign) {
        assert((color==1||color==2)&&(sign==1||sign==-1));
        int db=color*sign,dw=(3-color)*sign;
        const auto& inv=impact[i];
        for(int k=0;k<inv.count;++k) {
            const auto edit=inv.items[k]; auto& v=codes[edit.dest];
            v.black+=db*edit.weight; v.white+=dw*edit.weight;
        }
    }
};
}
