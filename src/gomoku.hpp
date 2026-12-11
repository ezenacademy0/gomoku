#pragma once
#include <vector>
namespace gomoku {
enum class Rule { Freestyle, Standard, Renju, Caro };
struct Move { int x=-1,y=-1; };
struct Board {
 int n; Rule rule; std::vector<int> cells;
 explicit Board(int size=15, Rule r=Rule::Freestyle):n(size),rule(r),cells(size*size,0){}
 int at(int x,int y) const { return x<0||x>=n||y<0||y>=n ? -1 : cells[y*n+x]; }
 void set(Move m,int c){cells[m.y*n+m.x]=c;}
 bool legal(Move m,int color) const;
 bool wins(Move m,int color) const;
};
Move choose_move(const Board&,int color,int millis);
// Ordinary Renju placements only; opening/offer decisions must use their own path.
Move choose_ordinary_renju_move(const Board&,int color,int millis);
}
