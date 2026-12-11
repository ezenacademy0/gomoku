#include "root_split_resource.hpp"
#include <cassert>
using namespace gomoku::root_split;
int main(){
 assert(quota_threads(150000,100000)==1&&quota_threads(200000,100000)==2&&quota_threads(-1,100000)==0&&quota_threads(0,100000)==-1);
 assert(limit(9,3,2)==2&&limit(8,3,-1)==3&&limit(0,4,3)==1&&limit(100,32,0)==16);
}
