// Include the searcher to inspect its internal immediate-mate decision directly;
// link src/board.cpp only. The exhaustive oracle below does not use Board::wins.
#include "../src/search.cpp"
#include <iostream>
#include <set>
#include <stdexcept>
using namespace gomoku;
namespace {
void chk(bool b,const char* m){if(!b)throw std::runtime_error(m);}
int id(Move p){return p.x+15*p.y;}
Move xy(int k){return {k%15,k/15};}
Move tr(Move p,int r){if(r&1)p.x=14-p.x;if(r&2)std::swap(p.x,p.y);if(r&4)p.y=14-p.y;return p;}
bool rays(const Board& b,Move m,int c){
    if(b.at(m.x,m.y)!=0)return false;
    for(Move v:{Move{1,0},Move{0,1},Move{1,1},Move{1,-1}}){
        int l=1,r=1;
        while(b.at(m.x-l*v.x,m.y-l*v.y)==c)++l;
        while(b.at(m.x+r*v.x,m.y+r*v.y)==c)++r;
        bool capped=b.at(m.x-l*v.x,m.y-l*v.y)==3-c && b.at(m.x+r*v.x,m.y+r*v.y)==3-c;
        if(l+r-1==5&&!capped)return true;
    }return false;
}
std::vector<Move> wins(const Board& b,int c){
    std::vector<Move> v;for(int i=0;i<225;++i)if(rays(b,xy(i),c))v.push_back(xy(i));return v;
}
std::set<int> reference(Board b,int c){
    std::set<int> safe;
    for(int k=0;k<225;++k){if(b.cells[k])continue;b.cells[k]=c;
        bool checked=true;
        for(int p=0;p<225;++p)if(rays(b,xy(p),3-c)){checked=false;break;}
        if(checked)safe.insert(k);
        b.cells[k]=0;
    }return safe;
}
std::set<int> calc(Board b,int c){
    std::set<int> safe;auto before=b.cells;auto t=wins(b,3-c);
    for(Move m:caro::parries(b,c,t))safe.insert(id(m));
    chk(before==b.cells,"failed to restore temporary occupancy");return safe;
}
const std::vector<Move> enemy={{3,7},{4,7},{6,7},{7,7},{8,8},{8,9},{8,11},{8,12}};
const std::vector<Move> friends={{2,7},{8,13},{0,0},{2,13},{13,1},{0,10},{14,14}};
Board reconstruct(std::vector<Move> a,std::vector<Move> d,int c,int r){
    Board b(15,Rule::Caro);
    for(auto m:a)b.set(tr(m,r),3-c);
    for(auto m:d)b.set(tr(m,r),c);
    return b;
}
int checked=0;
void fixture(const std::vector<Move>& a,const std::vector<Move>& d,int nThreat,
             const std::vector<Move>& expected){
    for(int r=0;r<8;++r)for(int c:{1,2}){
        Board b=reconstruct(a,d,c,r);
        chk((int)wins(b,3-c).size()==nThreat,"unexpected threat cardinality");
        std::set<int> want;for(Move m:expected)want.insert(id(tr(m,r)));
        chk(reference(b,c)==want && calc(b,c)==want,"mismatch against exhaustive all-cells ray oracle");
        ++checked;
    }
}
}
int main(){
    fixture(enemy,friends,2,{{8,7}});                       // shared remote cap
    fixture({{3,7},{4,7},{6,7},{7,7}},{{2,7}},1,{{5,7},{8,7}}); // single gap + its other end
    fixture({{0,7},{1,7},{3,7},{4,7}},{{5,7}},1,{{2,7}}); // edge is not an opponent
    fixture({{4,7},{5,7},{6,7},{7,7}},{{9,7}},2,{{3,7}}); // one endpoint defuses both threats
    fixture({{4,7},{5,7},{6,7},{7,7}},{},2,{});          // genuinely unstoppable
    for(int r=0;r<8;++r)for(int c:{1,2}){
        auto d=friends;if(c==1)d.push_back({14,3});
        Board b=reconstruct(enemy,d,c,r);Search s(b,150);
        int value=s.search(c,0,3,-INF,INF);
        chk(value>-MATE+4,"internal node still reported immediate forced mate");
        chk(id(choose_move(b,c,150))==id(tr({8,7},r)),"root missed unique shared cap");
        // Own immediate win takes precedence even when the two enemy threats exist.
        for(int x=1;x<=4;++x)b.set(tr({x,3},r),c);
        auto real=choose_move(b,c,150);chk(rays(b,real,c),"did not take immediate own counterwin");
    }
    // Additional sparse / dense shapes and incidental crossing threats. Fixed
    // seeds, force one exact opponent threat, retain diagrams with actual threats.
    unsigned state=485419;int extra=0;
    for(int i=0;i<32;++i){
        auto next=[&](){state=state*1664525+1013904223;return state;};
        int c=1+i%2; Board b(15,Rule::Caro);
        for(int k=0;k<50;++k){int p=next()%225;b.cells[p]=int((next()>>20)%2)+1;}
        int y=2+next()%11,x=2+next()%7;
        for(int j=-1;j<=5;++j)b.set({x+j,y},0);
        for(int j:{0,1,3,4})b.set({x+j,y},3-c);
        if(i%2)b.set({x-1,y},c);
        if(wins(b,3-c).empty())continue;
        chk(calc(b,c)==reference(b,c),"seeded comparison failed");++extra;
    }
    std::cout<<checked<<" controlled D4/side cases + "<<extra<<" seeded exhaustive comparisons; "
             <<"16 internal non-mate corrections and immediate counterwins passed\n";
}
