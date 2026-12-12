// SPDX-License-Identifier: GPL-3.0-or-later
// No Rapfi dependencies. Re-prove root-level loss messages from the played
// positions on a literal 15x15 board. Attack hints never restrict defenders.
#include <algorithm>
#include <array>
#include <cstdint>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
constexpr int N = 15, Area = N * N, More = Area, Empty = 0, D = 1, A = 2, Wall = 3;
constexpr int dx[] = {1, 0, 1, 1}, dy[] = {0, 1, 1, -1};
int pos(int x, int y) { return y * N + x; }
void must(bool ok, const char *why) { if (!ok) throw std::runtime_error(why); }

struct Board {
    std::array<char, Area> b {};
    bool exact = true;
    int read(int x, int y) const {
        return x < 0 || x >= N || y < 0 || y >= N ? Wall : int(b[pos(x,y)]);
    }
    bool line(int p, int c) const {
        for (int k = 0; k < 4; ++k) {
            int n = 1;
            for (int s : {-1, 1}) {
                int x = p % N, y = p / N;
                while (read(x += s * dx[k], y += s * dy[k]) == c) ++n;
            }
            if (exact ? n == 5 : n >= 5) return true;
        }
        return false;
    }
    int wins(int color) const {
        int r = -1;
        for (int p = 0; p < Area; ++p) if (!b[p] && line(p, color)) {
            if (r != -1) return More;
            r = p;
        }
        return r;
    }
    void place(int p, int c) {
        must(p >= 0 && p < Area && !b[p] && !line(p,c), "illegal or premature terminal");
        b[p] = char(c);
    }
    struct Put {
        Board &board;
        int p;
        Put(Board &board, int p, int c) : board(board), p(p) { board.place(p, c); }
        ~Put() { board.b[p] = 0; }
        Put(const Put &) = delete;
    };
};

struct Prover : Board {
    std::vector<int> setups, preferred;
    std::unordered_map<std::string, int> memo;
    int bestAttack = -1, bestFork = -1;
    uint64_t defenses = 0, queries = 0;
    int first = 0;

    Prover(bool standard, const std::vector<int> &history, std::vector<int> quiet,
           std::vector<int> urgent) : setups(std::move(quiet)), preferred(std::move(urgent)) {
        exact = standard;
        for (int i = 0; i < int(history.size()); ++i)
            place(history[i], (int(history.size()) + i) % 2 ? A : D);
        for (auto *hints : {&setups, &preferred})
            for (int p : *hints) must(p >= 0 && p < Area, "out of board hint");
    }

    bool fork(int p) {
        if (p < 0 || b[p]) return false;
        Put a(*this,p,A);
        if (wins(A) != More) return false;
        bestFork = p;
        return true;
    }

    int shortAt(int p, int left) {
        if (p < 0 || b[p]) return 0;
        Put a(*this,p,A);
        const int q = wins(A);
        if (q == More) return 3;
        if (q < 0 || left < 5 || line(q,D)) return 0;
        Put d(*this,q,D);
        if (wins(D) != -1) return 0;
        if (fork(bestFork)) return 5;
        for (int z : preferred) if (fork(z)) return 5;
        // After the single mandatory parry any surviving fork is enough.
        for (int z = 0; z < Area; ++z) if (fork(z)) return 5;
        return 0;
    }

    int attack(int left) {
        if (++queries > 5000000) throw std::runtime_error("independent replay budget exhausted");
        if (left < 1) return 0;
        if (wins(A) != -1) return 1;
        const int d = wins(D);
        if (d == More || left < 3) return 0;
        if (d >= 0) {
            Put a(*this,d,A);
            int bound = defend(left - 1);
            return bound ? 1 + bound : 0;
        }
        if (int w = shortAt(bestAttack, left)) return w;
        for (int p : preferred) if (int w = shortAt(p, left)) {
            bestAttack = p;
            return w;
        }
        for (int p = 0; p < Area; ++p) if (int w = shortAt(p, left)) {
            bestAttack = p;
            return w;
        }
        for (int p : setups) if (!b[p]) {
            Put a(*this,p,A);
            if (int w = defend(left - 1)) return 1 + w;
        }
        return 0;
    }

    int defend(int left, bool initial = false) {
        if (left < 2 || wins(D) != -1) return 0;
        const int forced = wins(A);
        if (forced == More) return 2;
        // Equality includes all cells and remaining depth. No hash-only proof.
        std::string key(b.data(), b.size());
        key.push_back(char(left));
        if (auto it = memo.find(key); it != memo.end()) return it->second;
        int worst = 0;
        for (int p = 0; p < Area; ++p) {
            // A single immediate completion can be stopped only at that point.
            if (b[p] || (forced >= 0 && p != forced)) continue;
            Put d(*this,p,D);
            ++defenses;
            if (initial) ++first;
            int v = attack(left - 1);
            if (!v) return memo[std::move(key)] = 0;
            worst = std::max(worst, v + 1);
        }
        return memo[std::move(key)] = worst;
    }

    int validate(int candidate, int reply, int bound, bool requireQuiet) {
        place(candidate, D);
        if (reply == candidate || line(reply, A)) return 0;
        place(reply, A);
        if (requireQuiet) must(wins(A) == -1 && wins(D) == -1, "non-quiet proof");
        int d = defend(bound - 2, true);
        return d ? d + 2 : 0;
    }
};

void smoke() {
    const int r = pos(7,7), p = pos(1,12);
    std::vector<int> h = {pos(0,0),pos(5,7),pos(14,0),pos(6,7),
                          pos(0,14),pos(7,5),pos(14,14),pos(7,6)};
    for (bool exact : {true, false}) {
        Prover v(exact,h,{},{});
        must(v.validate(p,r,6,true) == 6 && v.first == 215, "quiet double fork");
        auto counter = h;
        counter[0] = pos(4,2); counter[2] = pos(5,2); counter[4] = pos(6,2);
        must(!Prover(exact,counter,{},{}).validate(p,r,6,true), "ignored counter-four");
        auto weak = h;
        weak[7] = pos(3,0);
        must(!Prover(exact,weak,{},{}).validate(p,r,6,true), "accepted single threat");
        auto flank = h;
        flank.insert(flank.end(), {pos(0,4),pos(2,7),pos(14,10),pos(10,7)});
        const int d = Prover(exact,flank,{},{}).validate(p,r,6,true);
        must(d == (exact ? 0 : 6), "overline rule mismatch");
        must(!Prover(exact,h,{},{}).validate(p,r,4,true), "horizon overrun");
    }
    std::cout << "independent replay controls: 10 passed\n";
}

std::vector<int> read(std::istringstream &in, int n) {
    must(n >= 0 && n <= 2 * Area, "size out of range");
    std::vector<int> v(n);
    for (int &p : v) must(bool(in >> p) && p >= 0 && p < Area, "bad coordinate");
    return v;
}

void query(const std::string &record) {
    std::istringstream in(record);
    int id, rule, candidate, reply, bound, n, q, u, next;
    must(bool(in >> id >> rule >> candidate >> reply >> bound >> n >> q >> u >> next),
         "incomplete replay input");
    must((rule == 0 || rule == 1) && n >= 12 && n <= 210 && bound >= 6
         && bound <= 40 && bound <= Area - n && !(bound % 2)
         && candidate >= 0 && candidate < Area && reply >= 0 && reply < Area
         && next >= -1 && next < Area && next != candidate, "bad replay limits");
    auto history = read(in,n), quiet = read(in,q), urgent = read(in,u);
    in >> std::ws;
    must(in.eof(), "trailing input");
    Prover v(rule,history,quiet,urgent);
    int found = v.validate(candidate, reply, bound, true);
    must(found > 0 && found <= bound && v.first == Area - n - 2, "unproved loss");
    int alternate = -1;
    bool direct = false;
    if (next >= 0) {
        Prover a(rule,history,quiet,urgent);
        must(!a.b[next] && !a.line(next,D), "bad alternate");
        if (next == reply) direct = true;
        else {
            Board::Put d(a,next,D);
            must(!a.line(reply,A), "alternate allows instant win");
            Board::Put r(a,reply,A);
            direct = a.wins(D) != -1;
        }
        // A zero here means *only* that the old hints did not re-prove a
        // loss within the old bound. It says nothing about overall survival.
        alternate = direct ? 0 : a.validate(next, reply, bound, false);
    }
    std::cout << "{\"id\":" << id << ",\"proof\":" << found
              << ",\"first_defenses\":" << v.first << ",\"expanded_defenses\":" << v.defenses
              << ",\"same_attack_on_alternative\":" << alternate
              << ",\"direct\":" << int(direct) << "}\n";
}
}  // namespace

int main(int argc, char **argv) {
    try {
        if (argc == 2 && std::string(argv[1]) == "--self-test") smoke();
        else {
            must(argc == 1, "unexpected argument");
            for (std::string s; std::getline(std::cin,s);) query(s);
        }
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
