#include "root_split_probe.hpp"
#include "root_split_resource.hpp"
#include <chrono>
#include <filesystem>
#include <iostream>
#include <fstream>
#include <sys/resource.h>
#include <string>
#include <thread>
#include <utility>
#include <vector>
using namespace gomoku;
std::vector<std::vector<Move>> fixtures{
 {{7,7},{9,7},{6,9},{8,5},{5,8},{10,5}},
 {{7,7},{9,8},{6,8},{7,5},{5,6},{10,6},{8,9},{6,4}},
 {{7,7},{9,9},{8,6},{5,8},{6,5},{10,6},{5,9},{7,10},{8,11},{4,7}},
 {{7,7},{10,8},{7,9},{8,6},{5,5},{6,5},{10,10},{11,7},{9,11},{6,10},{4,8},{7,11}},
 {{7,7},{7,8}},
 {{7,7},{0,0},{8,7},{0,2},{9,7},{0,4},{10,7},{0,6}},
 {{1,2},{8,8},{3,2},{8,9},{4,3},{8,10},{5,5},{8,11},{8,7},{9,9}},
};
int process_hwm_kib(){
 std::ifstream f("/proc/self/status");std::string l;
 while(std::getline(f,l))if(l.rfind("VmHWM:",0)==0){std::istringstream is(l.substr(6));int kib=0;if(is>>kib)return kib;}
 return -1;
}
int live(){int n=0;for(auto& e:std::filesystem::directory_iterator("/proc/self/task")){(void)e;++n;}return n;}
int main(int argc,char** argv){
 if(argc!=6)return 2;
 int f=std::stoi(argv[1]),ms=std::stoi(argv[2]),threads=std::stoi(argv[3]),depth=std::stoi(argv[4]),stock=std::stoi(argv[5]);
 Board b(15,Rule::Standard);root_split_probe(b,1,100,1,0); // exclude cold static pattern-table init, same for all
 int s=1;for(auto m:fixtures.at(f)){if(!b.legal(m,s)||b.wins(m,s))return 3;b.set(m,s);s=3-s;}
 auto before=b.cells;int nt=live();auto t=std::chrono::steady_clock::now();auto r=root_split_probe(b,s,ms,threads,depth,stock);
 auto us=std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now()-t).count();
 if(before!=b.cells||!b.legal(r.move,s))return 4;
 int nt2=live();for(int j=0;j<5&&nt2!=nt;++j){std::this_thread::sleep_for(std::chrono::milliseconds(2));nt2=live();}
 struct rusage ru{};getrusage(RUSAGE_SELF,&ru);auto resources=root_split::resources(threads);
 std::cout<<"{\"fixture\":"<<f<<",\"ms\":"<<ms<<",\"requested\":"<<threads<<",\"team\":"<<r.team<<",\"quota\":"<<resources.quota<<",\"affinity\":"<<resources.affinity<<",\"stock\":"<<stock<<",\"fixed\":"<<depth<<",\"depth\":"<<r.depth<<",\"score\":"<<r.score<<",\"x\":"<<r.move.x<<",\"y\":"<<r.move.y<<",\"nodes\":"<<r.nodes<<",\"elapsed_us\":"<<us<<",\"rss_kib\":"<<ru.ru_maxrss<<",\"proc_hwm_kib\":"<<process_hwm_kib()<<",\"threads_after\":"<<nt2<<",\"threads_before\":"<<nt<<",\"root_scores\":[";
 for(size_t k=0;k<r.ordered_scores.size();++k){if(k)std::cout<<',';std::cout<<r.ordered_scores[k];}std::cout<<"]}\n";return nt2!=nt?5:0;
}
