#include "../src/gomoku.hpp"
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <string>
using namespace gomoku;
namespace {
int nchecks=0;
void require(bool b,const char* msg){++nchecks;if(!b)throw std::runtime_error(msg);}
bool eq(Move m,int x,int y){return m.x==x&&m.y==y;}
void forcewin(int dx,int dy,int x,int y,Rule r){Board b(15,r);int color=1;
    b.set({x-dx,y-dy},2);for(int i=0;i<4;++i)b.set({x+i*dx,y+i*dy},color);
    Move p=choose_move(b,color,12);require(eq(p,x+4*dx,y+4*dy),"missed immediate five");}
}
int main(){try{
    for(auto r:{Rule::Freestyle,Rule::Standard,Rule::Renju,Rule::Caro}){
        forcewin(1,0,4,5,r);forcewin(0,1,5,4,r);forcewin(1,1,5,4,r);forcewin(1,-1,5,9,r);
        Board b(15,r);require(eq(choose_move(b,1,1),7,7),"empty-board center");
        b.set({2,7},2);for(int i=3;i<=6;++i)b.set({i,7},1);
        Move p=choose_move(b,2,10);require(eq(p,7,7),"must block unique winning point");
    }
    {Board b;for(int i=3;i<=6;++i){b.set({i,5},1);b.set({i,8},2);}
     auto p=choose_move(b,1,4);require(b.wins(p,1),"win before blocking");}
    {Board b(15,Rule::Standard);for(int x:{2,3,4,6,7})b.set({x,5},1);
     b.set({1,7},2);for(int x=2;x<=5;++x)b.set({x,7},1);
     require(eq(choose_move(b,1,10),6,7),"must not prefer exact-rule overline");}
    {Board b(15,Rule::Renju);for(auto p:{Move{6,7},Move{8,7},Move{7,6},Move{7,8}})b.set(p,1);
     require(!b.legal({7,7},1),"fixture is not a foul");auto before=b.cells;
     auto p=choose_move(b,1,35);require(b.legal(p,1),"search returned Renju foul");require(b.cells==before,"board mutation leaked");}
    {Board b(5);for(auto& s:b.cells)s=1;require(eq(choose_move(b,1,10),-1,-1),"full board");}
    {Board b(15);b.set({7,7},1);b.set({6,7},2);b.set({9,6},1);
     require(eq(choose_move(b,0,10),-1,-1),"invalid color");
     auto t=std::chrono::steady_clock::now();auto p=choose_move(b,2,40);
     auto ms=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-t).count();
     require(b.legal(p,2),"budget fallback invalid");require(ms<500,"clock runaway (40ms budget, 500ms scheduling tolerance)");}
    std::cout<<"search checks passed: "<<nchecks<<"\n";
}catch(const std::exception& e){std::cerr<<e.what()<<"\n";return 1;}}
