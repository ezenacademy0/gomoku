// Test-only pthread_create interposer; never linked into the shipping candidate.
#include <pthread.h>
#include <dlfcn.h>
#include <atomic>
#include <cerrno>
#include <cstdlib>
static std::atomic<int> total{},allowed{-1},failed{};
extern "C" int creates(){return total;}
extern "C" int failures(){return failed;}
extern "C" void allow(int n){allowed=n;}
using Func=int(*)(pthread_t*,const pthread_attr_t*,void*(*)(void*),void*);
extern "C" int pthread_create(pthread_t* t,const pthread_attr_t* a,void*(*run)(void*),void* p){
    static auto fn=reinterpret_cast<Func>(dlsym(RTLD_NEXT,"pthread_create"));
    if(allowed==0){++failed;return EAGAIN;}
    int r=fn(t,a,run,p);if(r==0){++total;if(allowed>0)--allowed;}return r;
}
