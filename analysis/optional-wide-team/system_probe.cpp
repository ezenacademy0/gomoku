#include "wide_team.hpp"
#include <iostream>
int main(){
 using namespace gomoku::root_split;
 auto z=resources(9);auto b=wide::discover();
 auto m=wide::memory(wide::unbounded); // exercise live proc_mem/RLIMIT_AS, not production authorization
 std::cout<<z.affinity<<" "<<b.cpu<<" "<<b.cgmem<<" "<<m.physical<<" "<<m.address<<" "<<m.thread_stack<<" "<<wide::potential(9,19950)<<"\n";
}
