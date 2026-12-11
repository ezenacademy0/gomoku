// Line-oriented Piskvork/Gomocup engine. Coordinates are zero-based x,y.
#include "gomoku.hpp"
#include "pro_policy.hpp"
#include "root_split_probe.hpp"
#include "root_split_resource.hpp"
#include <algorithm>
#include <charconv>
#include <cctype>
#include <cstdlib>
#include <iostream>
#include <optional>
#include <sstream>
#include <string>
#include <vector>

namespace {
using namespace gomoku;
struct Stone { Move p; int field; };

std::string trim(const std::string &s) {
    auto a = s.find_first_not_of(" \t\r\n");
    return a == std::string::npos ? "" : s.substr(a, s.find_last_not_of(" \t\r\n")-a+1);
}
std::string upper(std::string s) {
    for (char& c : s) c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
    return s;
}
bool number(const std::string &token, int &v) {
    const std::string s = trim(token);
    if (s.empty()) return false;
    const auto r = std::from_chars(s.data(),s.data()+s.size(),v);
    return r.ec == std::errc{} && r.ptr == s.data()+s.size();
}
bool positions(const std::string& s, int (&v)[3], int n) {
    size_t from=0;
    for (int i=0;i<n;++i) {
        auto end=s.find(',',from);
        if ((i==n-1)!=(end==std::string::npos)) return false;
        if (!number(s.substr(from,end-from),v[i])) return false;
        if (end!=std::string::npos) from=end+1;
    }
    return true;
}
void say(const std::string &s) { std::cout << s << '\n' << std::flush; }
std::string xy(Move p) { return std::to_string(p.x)+","+std::to_string(p.y); }
std::optional<Rule> rule_from(int v) {
    switch (v) {
    case 0: return Rule::Freestyle;
    case 1: return Rule::Standard;
    case 4: return Rule::Renju;
    case 9: return Rule::Caro; // Gomocup standard Caro. Not bit 8 alone.
    default: return {};
    }
}

struct Session {
    int requested_threads=1; bool deep_search=false;
    bool saw_swap_negotiation=false;
    int n=0, self=0, rule_id=0, timeout=1000, time_left=2147483647;
    std::optional<Board> board;
    pro::Mode opening=pro::Mode::None, bound_opening=pro::Mode::None;
    bool finished=false, awaiting_swap_board=false;
    void reset(int size) {
        n=size; self=0; saw_swap_negotiation=false; finished=false; awaiting_swap_board=false;
        board.emplace(n,rule_from(rule_id).value_or(Rule::Freestyle));
    }
    bool ready(bool replacing=false) {
        if (!board) { say("ERROR START required"); return false; }
        auto r=rule_from(rule_id);
        if (!r) { say("ERROR unsupported rule"); return false; }
        if (!pro::compatible(opening,n,*r)) { say("ERROR unsupported opening/rule/size"); return false; }
        if (!replacing && !empty() && opening!=bound_opening) {
            say("ERROR opening changed: RESTART or send fresh chronological BOARD"); return false;
        }
        board->rule=*r;
        return true;
    }
    int budget() const {
        int ms=std::max(1,std::min({timeout,time_left,20000}));
        return std::max(1,ms-std::min(50,ms/8));
    }
    bool ordinary_standard() const {
        return board && n==15 && rule_id==1 && opening==pro::Mode::None && !saw_swap_negotiation;
    }
    int ceiling() const {return standard_iteration_ceiling(deep_search && ordinary_standard(),budget());}
    bool team_requested() const {
        return ordinary_standard() && requested_threads>1 && std::min(timeout,time_left)>=200;
    }
    bool empty() const {
        return std::all_of(board->cells.begin(),board->cells.end(),[](int c){return c==0;});
    }
    bool terminal(Board& b) const {
        for (int y=0;y<n;++y) for (int x=0;x<n;++x) {
            Move p{x,y}; int c=b.at(x,y);
            if (c!=0) {
                b.set(p,0); const bool won=b.wins(p,c); b.set(p,c);
                if (won) return true;
            }
        }
        return std::none_of(b.cells.begin(),b.cells.end(),[](int c){return c==0;});
    }
    int stones() const {
        return static_cast<int>(std::count_if(board->cells.begin(),board->cells.end(),[](int c){return c!=0;}));
    }
    void emit_move() {
        const int ply=stones();
        const bool restricted=pro::enabled(opening) && self==1;
        Move p;
        if (restricted && ply==0) p={7,7}; // forced by the opening law
        else if (restricted && ply==2) p=pro::third_choice(*board,opening,budget());
        else if(board->rule==Rule::Renju && opening==pro::Mode::None && n==15 && ply>=6)
            // emit_move requests a stone, not a swap, proposal, selection, or color.
            p=choose_ordinary_renju_move(*board,self,budget());
        else if(team_requested() || ceiling()>10)
            p=choose_standard_threaded_move(*board,self,budget(),requested_threads,deep_search);
        else p=choose_move(*board,self,budget());
        if (board->at(p.x,p.y)!=0 || !board->legal(p,self) || !pro::permitted(opening,p,self,ply)) {
            say("ERROR no legal move found"); return;
        }
        finished=board->wins(p,self); board->set(p,self); bound_opening=opening;
        say(xy(p));
    }
    void info(const std::string& args) {
        std::istringstream ss(args);
        std::string key, token, extra;
        ss>>key>>token;
        key=upper(key); int v;
        bool single=!(ss>>extra);
        if (key=="OPENING") {
            auto name=upper(token);
            if (!single) opening=pro::Mode::Invalid;
            else if (name=="NONE") opening=pro::Mode::None;
            else if (name=="PRO") opening=pro::Mode::Pro;
            else if (name=="LONGPRO" || name=="LONG-PRO") opening=pro::Mode::LongPro;
            else opening=pro::Mode::Invalid;
            return;
        }
        bool ok=single && number(token,v);
        // INFO has no protocol reply; every malformed setting fails closed to off.
        if (key=="DEEP_SEARCH") {deep_search=single && token=="1";return;}
        if (key=="THREAD_NUM") {requested_threads=(ok&&v>=1)?v:1;return;}
        if (key=="RULE") rule_id=ok?v:-1;
        else if (key=="TIMEOUT_TURN" && ok && v>=0) timeout=v;
        else if (key=="TIME_LEFT" && ok) time_left=v;
    }
    void turn(const std::string& args) {
        if (!ready()) return;
        if (awaiting_swap_board) { say("ERROR BOARD required after Swap2"); return; }
        if (finished) { say("ERROR terminal position"); return; }
        int pos[3]{};
        if (!positions(args,pos,2)) { say("ERROR malformed coordinate"); return; }
        int side=self ? self : 2;
        Move p{pos[0],pos[1]};
        if (board->at(p.x,p.y)!=0 || !board->legal(p,3-side) || !pro::permitted(opening,p,3-side,stones())) {
            say("ERROR illegal opponent move"); return;
        }
        finished=board->wins(p,3-side); board->set(p,3-side); self=side; bound_opening=opening;
        if (finished) { say("ERROR terminal position"); return; }
        emit_move();
    }
    // Buffer and validate transactionally. For Renju, the protocol requires
    // chronology. In ordinary Gomoku BOARD records may be in any order.
    void load_board(const std::vector<Stone>& in) {
        int own=0,other=0;
        for (auto s:in) {
            if (s.field==1) ++own;
            else if (s.field==2) ++other;
            else { say("ERROR unsupported BOARD field"); return; }
        }
        if (other!=own && other!=own+1) { say("ERROR impossible stone counts"); return; }
        int side=(other==own)?1:2;
        Board b(n,*rule_from(rule_id)); int ply=0;
        for (auto s:in) {
            int c = s.field==1 ? side : 3-side;
            if (b.at(s.p.x,s.p.y)!=0) { say("ERROR duplicate or out-of-bounds stone"); return; }
            if (pro::enabled(opening) && (c!=1+ply%2 || !pro::permitted(opening,s.p,c,ply))) {
                say("ERROR invalid Pro opening history (chronological BOARD required)"); return;
            }
            if (b.rule==Rule::Renju && (c!=1+ply%2 || !b.legal(s.p,c))) {
                say("ERROR invalid Renju history"); return;
            }
            if (b.rule==Rule::Renju && b.wins(s.p,c)) { say("ERROR terminal Renju history"); return; }
            if (pro::enabled(opening) && b.wins(s.p,c)) { say("ERROR terminal Pro history"); return; }
            b.set(s.p,c); ++ply;
        }
        if (terminal(b)) { say("ERROR terminal position"); return; }
        board=std::move(b); self=side; finished=false; awaiting_swap_board=false; emit_move();
    }

    // SWAP2BOARD is negotiated separately from INFO rule. After this opening
    // the manager supplies an authoritative BOARD assigning relative colors.
    // Our baseline chooses a legal offer, takes black if its stones are close,
    // otherwise stays white. Choosing to add a fourth/fifth pair is optional.
    void swap2(const std::vector<Stone>& in) {
        if (opening!=pro::Mode::None || board->rule!=Rule::Standard || (in.size()!=0 && in.size()!=3 && in.size()!=5)) {
            say("ERROR invalid Swap2 stage or non-standard rule"); return;
        }
        if (in.empty()) {
            int c=n/2; saw_swap_negotiation=true; awaiting_swap_board=true;
            say(xy({c,c})+" "+xy({c+1,c})+" "+xy({c-1,c+1}));
            return;
        }
        Board b(n,Rule::Standard);
        for (size_t i=0;i<in.size();++i) {
            Move p=in[i].p;
            if (b.at(p.x,p.y)!=0) { say("ERROR invalid Swap2 opening"); return; }
            b.set(p,1+static_cast<int>(i%2));
        }
        auto connected=[](Move a,Move z){
            int dx=std::abs(a.x-z.x),dy=std::abs(a.y-z.y);
            return (dx==0||dy==0||dx==dy)&&std::max(dx,dy)<=2;
        };
        bool take_black=connected(in[0].p,in[2].p);
        if(n==15 && in.size()==5){
            // All three possible first black pairs lead to the same board
            // and color-choice right. Majority preserves the most old choices
            // (each pair appears in exactly four of the twelve valid histories).
            const Move a=in[0].p,b3=in[2].p,b5=in[4].p;
            take_black=(int(take_black)+int(connected(a,b5))+int(connected(b3,b5)))>=2;
        }
        if (take_black) { saw_swap_negotiation=true; awaiting_swap_board=true; say("SWAP"); return; }
        Move p=choose_move(b,2,budget());
        if (b.at(p.x,p.y)!=0 || !b.legal(p,2)) say("ERROR no legal Swap2 choice");
        else { saw_swap_negotiation=true; awaiting_swap_board=true; say(xy(p)); }
    }
    void block(bool swap) {
        std::string line; std::vector<Stone> input;
        bool malformed=false, done=false;
        while(std::getline(std::cin,line)) {
            line=trim(line); if (upper(line)=="DONE") { done=true; break; }
            if (line.empty()) continue;
            int v[3]{};
            if (!positions(line,v,swap?2:3) || input.size()>=static_cast<size_t>(n*n)) {
                malformed=true; continue;
            }
            input.push_back({{v[0],v[1]},v[2]});
        }
        if (!done) return;
        if (!ready(!swap)) return;
        if (malformed) { say("ERROR malformed position"); return; }
        if (swap) swap2(input); else load_board(input);
    }
    void run() {
        std::string line;
        while(std::getline(std::cin,line)) {
            line=trim(line); if (line.empty()) continue;
            size_t k=line.find_first_of(" \t");
            std::string cmd=upper(line.substr(0,k));
            std::string args=(k==std::string::npos?"":trim(line.substr(k+1)));
            if (cmd=="END") break;
            if (cmd=="INFO") { info(args); continue; }
            if (cmd=="YXSEARCHPROFILE") {
                const auto r=rule_from(rule_id);
                if (!args.empty() || !board || !r || !pro::compatible(opening,n,*r))
                    say("ERROR invalid search profile query or context");
                else {
                    int team=team_requested()?root_split::resources(std::min(requested_threads,3)).team:1;
                    say("SEARCH_PROFILE v1 deep_search="+std::to_string(deep_search)+
                        " ceiling="+std::to_string(ceiling())+" thread_num="+std::to_string(requested_threads)+
                        " team_limit="+std::to_string(team));
                }
                continue;
            }
            if (cmd=="YXOPENINGINFO") {
                auto r=rule_from(rule_id);
                if (!board || !r || !pro::compatible(opening,n,*r))
                    say("ERROR unsupported opening/rule/size");
                else say(opening==pro::Mode::Pro ? "OPENING PRO" :
                         opening==pro::Mode::LongPro ? "OPENING LONGPRO" : "OPENING NONE");
                continue;
            }
            if (cmd=="ABOUT") { say("name=\"Gomoku baseline\", version=\"0.1\""); continue; }
            if (cmd=="START") {
                int size; if (!number(args,size) || size<5 || size>22) {
                    say("ERROR supported square board sizes are 5 to 22"); continue;
                }
                reset(size); say("OK"); continue;
            }
            if (cmd=="RESTART") {
                if (!board) say("ERROR START required"); else { reset(n); say("OK"); }
            } else if (cmd=="TURN") turn(args);
            else if (cmd=="BEGIN") {
                if (!ready()) continue;
                if (awaiting_swap_board) { say("ERROR BOARD required after Swap2"); continue; }
                if (!empty() || finished) { say("ERROR BEGIN requires empty board"); continue; }
                self=1; emit_move();
            } else if (cmd=="BOARD" || cmd=="SWAP2BOARD") block(cmd=="SWAP2BOARD");
            else say("UNKNOWN");
        }
    }
};
}
int main() {
    std::ios::sync_with_stdio(false); std::cin.tie(nullptr);
    Session{}.run(); return 0;
}
