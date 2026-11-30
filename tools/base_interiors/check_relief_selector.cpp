#include <algorithm>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
#include <random>
static std::string LowerString(std::string s){for(auto& c:s)c=char(tolower((unsigned char)c));return s;}
#include "selector_before.inl"
#include "selector_after.inl"
static unsigned checks=0;
static void Check(const char* s){int a=Before(s),b=After(s);++checks;if(a!=b){printf("FAIL %s: before=%d after=%d\n",s?s:"NULL",a,b);exit(2);}}
int main(){
    Check(nullptr);Check("");
    // Exercise every old rule independently, case folding, exporter suffixes,
    // wrong/prefix/suffix stems and one-character corruptions (including stamp).
    const char* stamps[]={"021211150031","030103145139","021124165307","021219125156"};
    std::vector<std::string> stems={"main_floor-1","main_floor-2","main_floor-3","main_floor-4","floor_rest","wall-1","wall-2","wall-3","wall-4","arcs+ccol",
        "bar_stojka-1","barrels","chairs-1","column_mask","column_mask-1","quad-table-1","f_place-1","f_place-2","f_place-3","br_bar_equip"};
    for(unsigned i=0;i<40;++i){char n[8];sprintf_s(n,"%02u",i);stems.push_back(std::string("bret_bar#2_")+n);stems.push_back(std::string("bret_bar#3-")+n);stems.push_back("bsbar-"+std::to_string(i));}
    for(auto const& stem:stems)for(auto stamp:stamps){
        std::string s=stem+".tga"+stamp;Check(s.c_str());Check((s+"_export").c_str());Check((s+".extra").c_str());
        auto upper=s;for(auto& c:upper)c=char(toupper((unsigned char)c));Check(upper.c_str());
        Check(("x"+s).c_str());Check((stem+"x.tga"+stamp).c_str());
        for(size_t i=0;i<s.size();++i){auto altered=s;altered[i]='x';Check(altered.c_str());}
        for(size_t i=0;i<s.size();++i)Check(s.substr(0,i).c_str());
    }
    for(auto s:{"r_bs_01.tga","r_bar_03.tga021211150031","barbican_b_12.tga021210213524","news.tga021211150031","bsbar-3l.tga021219125156","wall-3.tga"})Check(s);
    std::mt19937 rng(1234);for(unsigned i=0;i<10000;++i){std::string s(rng()%64,'a');for(auto& c:s)c="abcde0123._#-"[rng()%12];Check(s.c_str());}
    printf("PASS identical selection: %u positive, boundary and random cases\n",checks);
    // The hot non-Bretonian case reported by the actual rh_biz_03 deck.
    const char* inputs[]={"r_bs_01.tga","r_battleship_floor.tga","r_bar_03.tga021211150031","bret_bar#2_11.tga030103145139","bsbar-3l.tga021219125156"};
    volatile int sink=0;const unsigned n=100000;
    auto bench=[&](int(*f)(const char*)){auto start=std::chrono::steady_clock::now();for(unsigned i=0;i<n;++i)sink+=f(inputs[i%5]);return std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-start).count();};
    double old=bench(Before),now=bench(After);printf("Selector CPU %u calls: before %.3f ms, after %.3f ms (%.1fx); checksum %d\n",n,old,now,old/now,int(sink));
}
