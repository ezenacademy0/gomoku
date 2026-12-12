// Independent certificate for a 15x15 Standard (exact-five) diagnostic position.
// No engine code, neural evaluator, move generation tables or hash-only cutoffs.
// Build: c++ -std=c++17 -O3 verify_standard_line.cpp -o verify_standard_line
#include <algorithm>
#include <array>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
constexpr const char *Prefix =
    "H8 I8 J7 H9 J6 G7 G10 G9 G6 I5 G8 I6 I7 J5 K5 L4 K4 J9 I9 L7 K8 K3 L6 K6 "
    "I4 M5 N6 M7 M6 K10 L11 J11 L9 H10 F8 F7 J3 J2 I1 N9 M8 I2 H6 K2 H2 J4 L2 D8 "
    "H12 J12 J10 I11 K13 L12 E10 F5 H5 H3 E6 F4 F6 D6 D7 F9 E9 E12 D10 C10 C11 B12 D12 I10";
constexpr int Black = 1, White = 2, Wall = 3;
constexpr int Directions[] = {1, 32, 31, 33};
std::array<int, 1024> board;
std::vector<int> cells;
int ordinary = 0, replies = 0, rootReplies = 0;
std::unordered_map<std::string, int> cache;

void require(bool ok) {
    if (!ok) throw std::runtime_error("invalid position or incomplete certificate");
}

int cell(int x, int y) { return x + 8 + (y + 8) * 32; }
int cell(const std::string &s) { return cell(s[0] - 'A', std::stoi(s.substr(1)) - 1); }

struct Play {
    int pos;
    Play(int p, int color) : pos(p) {
        require(board.at(pos) == 0);
        board[pos] = color;
    }
    ~Play() { board[pos] = 0; }
};

// Test the length on either side of a real or hypothetical stone. Six is not five.
bool exactFive(int p, int color) {
    for (int step : Directions) {
        int length = 1;
        for (int z = p + step; board[z] == color; z += step) ++length;
        for (int z = p - step; board[z] == color; z -= step) ++length;
        if (length == 5) return true;
    }
    return false;
}

// Scan every empty square. 0: none; -1: multiple; positive: sole winning square.
int wins(int color) {
    int found = 0;
    for (int p : cells) {
        if (board[p] || !exactFive(p, color)) continue;
        if (found) return -1;
        found = p;
    }
    return found;
}

// A double threat is conclusive if Black has no immediate win. A White stone
// cannot add a Black winning square: it can only remove or block one.
bool forkAt(int p) {
    if (board[p]) return false;
    Play move(p, White);
    return wins(White) < 0;
}

bool forkAvailable() {
    static const int priorities[] = {cell("D11"), cell("G11"), cell("M12"),
                                     cell("I12"), cell("H11")};
    for (int p : priorities) if (forkAt(p)) return true;
    return false;
}

// Look for a particular White forcing line. If White threatens a five, any
// Black alternative to the block already loses on White's next move.
bool winsInFive(int p) {
    if (board[p]) return false;
    Play move(p, White);
    int block = wins(White);
    if (block < 0) return true;
    if (!block) return false;
    Play reply(block, Black);
    return !wins(Black) && forkAvailable();
}

// A positive bound is a proof for White. Zero always means unknown, not a draw.
int blackToMove();
int whiteToMove() {
    ++replies;
    if (wins(White)) return 1;
    int forced = wins(Black);
    if (forced < 0) return 0;
    if (forced) {
        Play parry(forced, White);
        int d = blackToMove();
        return d ? d + 1 : 0;
    }

    // Only the winning side needs a strategy. These coordinates are proposed
    // witnesses for this fixture, never an opening book or an engine heuristic.
    if (forkAvailable()) return 3;
    static const int first = cell("K12"), second = cell("H11"), setup = cell("F13");
    if (winsInFive(first) || winsInFive(second)) return 5;
    for (int p : cells) if (forkAt(p)) return 3;
    for (int p : cells) if (winsInFive(p)) return 5;
    if (!board[setup]) {
        Play attack(setup, White);
        int d = blackToMove();
        if (d) return d + 1;
    }
    return 0;
}

int blackToMove() {
    // Equality compares the entire 225-cell position, not just the hash.
    std::string key;
    key.reserve(225);
    for (int p : cells) key.push_back(static_cast<char>(board[p]));
    auto it = cache.find(key);
    if (it != cache.end()) return it->second;
    if (wins(Black)) return 0;
    const int incoming = wins(White);
    if (incoming < 0) return 2;
    if (incoming) {
        Play block(incoming, Black);
        int d = whiteToMove();
        return cache[key] = d ? 1 + d : 0;
    }

    const bool root = ordinary++ == 0;
    int longest = 0;
    for (int p : cells) {
        if (board[p]) continue;
        if (root) ++rootReplies;
        Play defend(p, Black);
        int d = whiteToMove();
        if (!d) return 0;
        longest = std::max(longest, 1 + d);
    }
    return cache[key] = longest;
}
}  // namespace

int main() {
    board.fill(Wall);
    for (int y = 0; y < 15; ++y)
        for (int x = 0; x < 15; ++x) {
            cells.push_back(cell(x, y));
            board[cell(x, y)] = 0;
        }
    std::istringstream sequence(Prefix);
    int n = 0;
    for (std::string s; sequence >> s; ++n) {
        int p = cell(s), side = n % 2 ? White : Black;
        require(!board.at(p) && !exactFive(p, side));
        board[p] = side;
    }
    require(n == 72 && !wins(Black) && !wins(White));
    int plies = blackToMove();
    require(rootReplies == 153 && plies > 0 && plies <= 28);
    std::cout << "Standard, after 72 plies: White wins within " << plies
              << " further plies. Black root replies: " << rootReplies
              << "; distinct cached Black positions: " << cache.size()
              << "; Black moves checked explicitly: " << replies << ".\n";
}
