// SPDX-License-Identifier: GPL-3.0-or-later
// Standalone structural test for the policy memo on a patched RC1 tree.
#include "mix9policymemo.h"
#include <array>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <random>

using Memo = Evaluation::mix9svq::PolicyMemo15;

struct Request
{
    std::array<bool, Memo::Cells> flags {};
    std::array<float, Memo::Cells> values {};
    bool getComputeFlag(int i) const { return flags[i]; }
    float &operator()(int i) { return values[i]; }
};

static void check(bool ok)
{
    if (!ok)
        std::abort();
}

int main()
{
    auto black = std::make_unique<Memo>();
    auto white = std::make_unique<Memo>();
    std::array<uint64_t, Memo::Size> rows {};
    auto row = [&](int y) { return rows[y]; };
    const uint64_t key = 0;
    Request dst;
    dst.values.fill(-7.25f);
    dst.flags[0] = true;
    dst.flags[224] = true;
    auto *slot = black->lookup(key,row,dst);
    check(slot);
    slot->remember(0, -0.0f);
    slot->remember(224, 5.75f);
    check(!black->lookup(key,row,dst));
    float negzero = -0.0f;
    check(!std::memcmp(&dst(0),&negzero,sizeof(float)) && dst(224) == 5.75f);
    check(dst(1) == -7.25f);
    check(white->lookup(key,row,dst));  // distinct owner even with same key

    dst.flags[224] = false;
    check(!black->lookup(key,row,dst));  // subset
    dst.flags[100] = true;
    dst.values.fill(-7.25f);
    slot = black->lookup(key,row,dst);   // partial overlap: no partial output
    check(slot && dst(0) == -7.25f && dst(100) == -7.25f);
    slot->remember(100, 0.25f);
    dst.flags[224] = true;
    check(!black->lookup(key,row,dst));  // union now available
    check(dst(100) == 0.25f && dst(224) == 5.75f);
    check(black->lookup(key + Memo::Slots,row,dst));  // index collision
    check(black->lookup(key,row,dst));

    // Force the very same full hash on every row change, including the high
    // bit. Reusing the hash or checking only part of the row would fail here.
    std::mt19937 random(160317);
    std::array<uint32_t, Memo::Cells> pattern {};
    for (int y=0; y<Memo::Size; ++y) {
        for (int j=0; j<64; ++j) {
            rows[y] ^= uint64_t(1) << j;
            dst.flags.fill(true);
            slot = black->lookup(key,row,dst);
            check(slot);
            for (int p=0; p<Memo::Cells; ++p) {
                uint32_t v = random();
                if ((v & 0x7f800000u) == 0x7f800000u)
                    v |= 0x00400000u;  // avoid signaling NaNs
                pattern[p] = v;
                float f;
                std::memcpy(&f,&v,sizeof(f));
                slot->remember(p, f);
                dst.flags[p] = random()%3 != 0;
            }
            dst.values.fill(-7.25f);
            check(!black->lookup(key,row,dst));
            for (int p=0; p<Memo::Cells; ++p)
                check(dst.flags[p] ? !std::memcmp(&dst(p),&pattern[p],sizeof(float))
                                   : dst(p)==-7.25f);
        }
    }
    black->clear();
    check(black->lookup(key,row,dst));
    std::printf("PASS: %d forced equal-hash boards; %zu bytes per owner\n",
                Memo::Size * 64, sizeof(Memo));
}
