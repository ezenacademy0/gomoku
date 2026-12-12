// SPDX-License-Identifier: GPL-3.0-or-later
// Independent flat-board replay of every reported losing action. No Rapfi linkage.
#include "search/ab/twofork.h"
#include <array>
#include <cstdlib>
#include <iostream>
#include <stdexcept>
#include <string>

namespace f = Search::AB::TwoFork;

namespace {
using Board = std::array<int,225>;
using Index = std::array<int,3>;
constexpr int dirs[4][2] = {{1,0},{0,1},{1,1},{1,-1}};

void check(bool b, const char *why)
{
    if (!b) throw std::runtime_error(why);
}

int at(const Board &b, int x, int y)
{
    return x < 0 || x >= 15 || y < 0 || y >= 15 ? -1 : b[x+15*y];
}

bool run(const Board &b, int x, int y, int color, int dx, int dy, bool exact)
{
    int n=1;
    for (int sign : {-1,1}) {
        int u=x+sign*dx, v=y+sign*dy;
        while (at(b,u,v)==color) {
            ++n;
            u+=sign*dx;
            v+=sign*dy;
        }
    }
    return n==5 || (n>5 && !exact);
}

bool wins(const Board &b, int p, int c, bool exact)
{
    for (auto &d : dirs)
        if (run(b,p%15,p/15,c,d[0],d[1],exact)) return true;
    return false;
}

// Before x, no single empty point wins for player 1. A new completion y
// must therefore lie on a line containing x, and within four steps: if x
// were farther away then a run of five not using x already existed.
void noCounter(const Board &b, int x, bool exact)
{
    for (auto &d : dirs) {
        for (int k=-4; k<=4; ++k) {
            if (!k) continue;
            int u=x%15+k*d[0],v=x/15+k*d[1];
            if (at(b,u,v)!=0) continue;
            check(!run(b,u,v,1,d[0],d[1],exact),"winning counter-four");
        }
    }
}

long long verify(Board b, int m, const f::Witness &proof, bool exact)
{
    check(m>=0 && m<225 && !b[m] && !wins(b,m,1,exact),"not a legal nonterminal candidate");
    b[m]=1;
    const int q=proof.setup;
    check(q>=0 && q<225 && !b[q],"bad setup");
    if (wins(b,q,2,exact)) return 0;
    b[q]=2;
    for (int x=0; x<225; ++x)
        if (!b[x]) check(!wins(b,x,1,exact),"winning first defense");
    long long count=0;
    for (int x=0; x<225; ++x) {
        if (b[x]) continue;
        b[x]=1;
        ++count;
        noCounter(b,x,exact);
        bool covered=false;
        for (const Index &triple : {proof.first, proof.second}) {
            int r=triple[0], a=triple[1], z=triple[2];
            check(r>=0 && r<225 && a>=0 && a<225 && z>=0 && z<225
                  && r!=a && r!=z && a!=z,"bad fork");
            if (b[r] || b[a] || b[z]) continue;
            if (wins(b,r,2,exact)) { covered=true; break; }
            b[r]=2;
            covered=wins(b,a,2,exact) && wins(b,z,2,exact);
            b[r]=0;
            if (covered) break;
        }
        // Player 1 cannot win at y; occupying either gap cannot alter the
        // run of player 2 through the other, even under exact-five rules.
        check(covered,"uncovered defense");
        b[x]=0;
    }
    check(count>=4,"insufficient space");
    return count;
}

void smoke()
{
    Board b{};
    b[0]=b[1]=b[2]=b[3]=b[5]=1;
    check(!wins(b,4,1,true) && wins(b,4,1,false),"overline");
    b.fill(0);
    b[12]=b[13]=b[15]=b[16]=1;
    check(!wins(b,14,1,false),"edge wrap");
    f::Cells src{};
    src[0]=src[1]=src[2]=src[3]=1;
    check(f::inspect(src,true,[]{return false;}).losses.none(),"immediate win");
    src[0]=42;
    check(f::inspect(src,true,[]{return false;}).losses.none(),"invalid state");
    check(f::inspect(src,false,[]{return true;}).losses.none(),"stop");
}
} // namespace

int main()
{
    try {
        smoke();
        std::string name, flat;
        int exact;
        while (std::cin>>name>>exact>>flat) {
            check((exact==0 || exact==1) && flat.size()==225,"input");
            f::Cells src{};
            Board board{};
            for (int i=0; i<225; ++i) {
                check(flat[i]>='0' && flat[i]<='2',"cell");
                board[i]=src[i]=uint8_t(flat[i]-'0');
            }
            f::Report result=f::inspect(src,bool(exact),[]{return false;});
            long long defenses=0;
            for (int i=0;i<225;++i)
                if (result.losses.test(i)) defenses+=verify(board,i,result.proof[i],bool(exact));
            std::cout<<name<<' '<<result.losses<<' '<<defenses<<' '<<result.losses.count();
            for (int i=0;i<225;++i) {
                if (!result.losses.test(i)) continue;
                auto &p=result.proof[i];
                std::cout<<' '<<i<<':'<<p.setup;
                for (int q : p.first) std::cout<<':'<<q;
                for (int q : p.second) std::cout<<':'<<q;
            }
            std::cout<<'\n';
        }
        check(std::cin.eof(),"read");
        return 0;
    } catch(const std::exception &e) {
        std::cerr<<e.what()<<"\n";
        return 1;
    }
}
