// SPDX-License-Identifier: GPL-3.0-or-later
// Read "<standard|freestyle> <225 cells encoded as 0,1,2>". Output one JSON record per board.
#include "tail_reference.h"
#include <iostream>
using namespace LiteralTail;

int main() {
    std::string rule, cells;
    while (std::cin >> rule) {
        require((rule=="standard" || rule=="freestyle") && bool(std::cin >> cells));
        require(cells.size()==225);
        Grid g {};
        int diff=0;
        for (int i=0;i<225;++i) {
            require(cells[i]>='0' && cells[i]<='2');
            g[i]=uint8_t(cells[i]-'0');
            diff += g[i]==1 ? 1 : g[i]==2 ? -1 : 0;
        }
        Reference r(g,rule=="standard");
        require((diff==0 || diff==1) && !r.holes.empty() && r.holes.size()<=14 && !r.terminal());
        int best=-200;
        std::cout << "{\"choices\":{";
        for (int p : r.holes) {
            int score=r.move(p,diff+1);
            best=std::max(best,score);
            if (p!=r.holes.front()) std::cout << ',';
            std::cout << '\"' << p << "\":" << distance(score);
        }
        std::cout << "},\"distance\":" << distance(best) << ",\"children\":" << r.replies << "}\n";
    }
}
