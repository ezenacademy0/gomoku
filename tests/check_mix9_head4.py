#!/usr/bin/env python3
"""Compare actual Mix9svq value-head code on signed synthetic inputs and weights.

Run with source roots containing Rapfi/. Linux x86_64; --isa must match the CPU.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def body(code, ns):
    preprocess = code[code.index('    template <int OutSize, int InSize>\n    void preprocess('):
                      code.index('\n};\n\nstatic Evaluation::WeightRegistry')]
    kernels = code[code.index('template <int OutSize, int InSize>\ninline void\nstarBlock('):
                   code.index('}  // namespace\n\nnamespace Evaluation::mix9svq {')]
    value = code[code.index('std::tuple<float, float, float> Accumulator::evaluateValue'):
                 code.index('void Accumulator::evaluatePolicy')]
    return ('namespace ' + ns + ' {\n' + preprocess + '\n' + kernels + '''
struct Accumulator {
    ValueSumType valueSumTable[1];
    int currentVersion = 0;
    int getBucketIndex() { return 0; }
    std::tuple<float, float, float> evaluateValue(const Weight &w);
};
''' + value + '\n}\n')


TEST = r"""
}  // namespace Evaluation::mix9svq

#include <cstdio>
#include <random>
#include <stdexcept>

int main()
{
    using namespace Evaluation::mix9svq;
    static_assert(FeatureDim == 64 && ValueDim == 64);
    std::mt19937 rng(374661);
    auto a = std::make_unique<Weight>();
    auto b = std::make_unique<Weight>();
    auto &ref = a->buckets[0];
    auto &opt = b->buckets[0];
    A::Accumulator left;
    B::Accumulator right;
    constexpr int trials = 96;
    constexpr int rows = 128;
    size_t checked = 0;
    for (int t = 0; t < trials; ++t) {
        auto fill = [&](auto &fc) {
            for (auto &w : fc.weight)
                w = t == 0 ? -128 : t == 1 ? 127 : t % 2 ? int(rng() % 256) - 128
                                                            : int(rng() % 13) - 6;
            for (auto &v : fc.bias) {
                switch (t % 9) {
                case 2: v = INT32_MIN; break;
                case 3: v = INT32_MAX; break;
                default: v = int(rng() % 24001) - 12000;
                }
            }
        };
        auto block = [&](auto &x, auto &y) {
            fill(x.value_corner_up1);
            fill(x.value_corner_up2);
            fill(x.value_corner_down);
            y = x;
            A::preprocess(x);
            B::preprocess(y);
        };
        block(ref.value_corner, opt.value_corner);
        block(ref.value_edge, opt.value_edge);
        block(ref.value_center, opt.value_center);
        block(ref.value_quad, opt.value_quad);
        fill(ref.value_l1);
        fill(ref.value_l2);
        fill(ref.value_l3);
        simd::preprocessLinear<64, 320>(ref.value_l1.weight);
        simd::preprocessLinear<64, 64>(ref.value_l2.weight);
        simd::preprocessLinear<4, 64>(ref.value_l3.weight);
        opt.value_l1 = ref.value_l1;
        opt.value_l2 = ref.value_l2;
        opt.value_l3 = ref.value_l3;
        for (int r = 0; r < rows; ++r) {
            alignas(64) int8_t in[4][64], expected[4][64], actual[4][64], center[64];
            for (int i = 0; i < 4; ++i) {
                for (int j = 0; j < 64; ++j)
                    in[i][j] = r < 4 ? int((r * 64 + j + i) % 256) - 128
                                     : int(rng() % 256) - 128;
                A::starBlock<64, 64>(expected[i], in[i], ref.value_corner);
                B::starBlock<64, 64>(center, in[i], opt.value_corner);
                if (std::memcmp(center, expected[i], sizeof(center)))
                    throw std::runtime_error("single-input block mismatch");
            }
            B::starBlock4({actual[0], actual[1], actual[2], actual[3]},
                          {in[0], in[1], in[2], in[3]}, opt.value_corner);
            if (std::memcmp(expected, actual, sizeof(actual)))
                throw std::runtime_error("four-input block mismatch");
#if defined(USE_AVX512) && defined(USE_VNNI)
            // Check raw pre-activation i32 arithmetic, including extreme
            // biases and signed byte endpoints, not just saturated outputs.
            alignas(64) int32_t raw[4][64], got[4][64], up[4][128], upGot[4][128];
            alignas(64) int8_t shifted[4][64];
            for (int i = 0; i < 4; ++i) {
                const auto &d = ref.value_corner.value_corner_down;
                const auto &u = ref.value_corner.value_corner_up1;
                simd::linear<64, 64, true>(raw[i], in[i], d.weight, d.bias);
                simd::linear<128, 64>(up[i], in[i], u.weight, u.bias);
                for (int k = 0; k < 64; ++k)
                    shifted[i][k] = int(uint8_t(in[i][k])) - 128;
            }
            const int8_t *s[] = {shifted[0], shifted[1], shifted[2], shifted[3]};
            const int8_t *p[] = {in[0], in[1], in[2], in[3]};
            B::linear4(got, s, opt.value_corner.value_corner_down);
            B::linear4(upGot, p, opt.value_corner.value_corner_up1);
            if (std::memcmp(raw, got, sizeof(raw)) || std::memcmp(up, upGot, sizeof(up)))
                throw std::runtime_error("raw affine mismatch");
            checked += 4 * (64 + 128);
#endif
            auto &sums = left.valueSumTable[0];
            for (auto &v : sums.global)
                v = int(rng() % 120001) - 60000;
            for (auto &row : sums.group)
                for (auto &group : row)
                    for (auto &v : group)
                        v = int(rng() % 16001) - 8000;
            right.valueSumTable[0] = sums;
            if (left.evaluateValue(*a) != right.evaluateValue(*b))
                throw std::runtime_error("complete value head mismatch");
        }
    }
    std::printf("PASS: %d value tuples, %d four-way batches, %zu raw i32 values\n",
                trials * rows, trials * rows, checked);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('reference', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--isa', choices=['sse', 'avx2', 'avx512', 'vnni'], default='avx2')
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    src = args.reference.resolve() / 'Rapfi'
    relative = 'Rapfi/eval/mix9svqnnue.cpp'
    reference = (args.reference / relative).read_text()
    candidate = (args.candidate / relative).read_text()
    head = reference[:reference.index('class Accumulator :')]
    if head != candidate[:candidate.index('class Accumulator :')]:
        raise SystemExit('layout changed between inputs')
    code = head + body(reference, 'A') + body(candidate, 'B') + TEST
    flags = ['-std=gnu++17', '-O2', '-msse4.1', '-DUSE_SSE', '-ffp-contract=off',
             '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections']
    if args.isa != 'sse':
        flags += ['-mavx2', '-DUSE_AVX2']
    if args.isa in ('avx512', 'vnni'):
        flags += ['-mavx512f', '-mavx512dq', '-mavx512bw', '-mavx512vl', '-DUSE_AVX512']
    if args.isa == 'vnni':
        flags += ['-mavx512vnni', '-DUSE_VNNI']
    if args.sanitize:
        flags += ['-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                  '-fno-omit-frame-pointer', '-no-pie']
    with tempfile.TemporaryDirectory() as tmp:
        harness = Path(tmp) / 'compare.cpp'
        harness.write_text(code)
        binary = Path(tmp) / 'check'
        includes = ['-I' + str(src / 'external' / name / 'include')
                    for name in ('cpptoml', 'lz4', 'simde', 'cxxopts')]
        subprocess.run([os.environ.get('CXX', 'g++'), *flags, *includes, '-I' + str(src / 'eval'),
                        harness, src / 'core/platform.cpp', '-lpthread', '-o', binary], check=True)
        subprocess.run([binary], check=True, timeout=120)


if __name__ == '__main__':
    main()
