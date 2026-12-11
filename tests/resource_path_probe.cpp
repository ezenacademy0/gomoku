#include "root_split_resource.hpp"
#include <iostream>
int main() {
 const auto r=gomoku::root_split::resources(8);
 std::cout<<r.affinity<<" "<<r.quota<<" "<<r.team<<"\n";
#ifdef __linux__
 return r.affinity>=1 && r.team>=1 && r.team<=r.affinity ? 0:1;
#else
 return r.affinity==1 && r.quota==-1 && r.team==1?0:1;
#endif
}
