#!/usr/bin/env python3
"""Differential test of the actual Mix9svq move/undo kernels, without weight files.

Usage: python3 tests/check_mix9_tile.py CLEAN_SOURCE PATCHED_SOURCE [--isa avx2]
Both source roots contain Rapfi/. Builds a temporary C++17 test on Linux x86_64.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

TEST = r"""
}  // namespace Evaluation::mix9svq

#include <cstdio>
#include <numeric>
#include <random>

int main() {
    using namespace Evaluation::mix9svq;
    std::mt19937 rng(48319);
    auto weight = std::make_unique<Weight>();
    for (auto &book : weight->codebook)
        for (auto &row : book)
            for (auto &v : row)
                v = int(rng() % 1024) - 512;
    for (auto &table : weight->mapping_index)
        for (auto &v : table)
            v = rng() % 65536;
    for (auto &kernel : weight->feature_dwconv_weight)
        for (auto &v : kernel)
            v = int(rng() % 65536) - 32768;
    for (auto &v : weight->feature_dwconv_bias)
        v = int(rng() % 65536) - 32768;

    size_t states = 0, cells = 0;
    for (int n = 5; n <= 22; ++n) {
        A acc(n);
        B tile(n);
        const int count = n * n;
        const int stride = n + 2;

        auto check = [&]() {
            const int v = acc.currentVersion;
            if (v != tile.currentVersion ||
                std::memcmp(&acc.valueSumTable[v], &tile.valueSumTable[v], sizeof(ValueSumType)))
                throw std::runtime_error("value sums or version differ");
            for (int i = 0; i < count; ++i) {
                const int idx = v * count + i;
                const int a = acc.versionInnerIndexTable[idx];
                const int b = tile.versionInnerIndexTable[idx];
                if (acc.indexTable[a] != tile.indexTable[b] || acc.mapSum[a] != tile.mapSum[b])
                    throw std::runtime_error("shape or feature differs");
                // Compare every playable cell, not the unused one-cell apron.
                const int oi = v * stride * stride + (i / n + 1) * stride + i % n + 1;
                const int ca = acc.versionOuterIndexTable[oi];
                const int cb = tile.versionOuterIndexTable[oi];
                if (acc.mapConv[ca] != tile.mapConv[cb])
                    throw std::runtime_error("convolution differs");
                ++cells;
            }
            ++states;
        };

        std::vector<int> order(count);
        std::iota(order.begin(), order.end(), 0);
        auto play = [&](int from) {
            for (int i = from; i < count; ++i) {
                int x = order[i] % n, y = order[i] / n;
                Color c = (i & 1) ? WHITE : BLACK;
                acc.move(*weight, c, x, y);
                tile.move(*weight, c, x, y);
                check();
            }
        };
        auto undoTo = [&](int depth) {
            while (acc.currentVersion > depth) {
                acc.undo();
                tile.undo();
                check();
            }
        };

        // Raster order stresses the board's edge. The second game is randomized.
        for (int pass = 0; pass < 2; ++pass) {
            acc.clear(*weight);
            tile.clear(*weight);
            check();
            if (pass)
                std::shuffle(order.begin(), order.end(), rng);
            play(0);
            undoTo(count / 2);
            std::shuffle(order.begin() + count / 2, order.end(), rng);
            play(count / 2);
            undoTo(0);
        }
    }
    std::printf("PASS: 5..22 boards, %zu states, %zu cells\n", states, cells);
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('clean', type=Path)
    parser.add_argument('patched', type=Path)
    parser.add_argument('--isa', choices=['sse', 'avx2', 'avx512'], default='avx2')
    parser.add_argument('--sanitize', action='store_true')
    args = parser.parse_args()
    src = args.patched.resolve() / 'Rapfi'
    relative = 'Rapfi/eval/mix9svqnnue.cpp'
    baseline = (args.clean / relative).read_text()
    candidate = (args.patched / relative).read_text()
    # Compile both original function bodies side by side. Only make the base
    # state public to the test, without modifying or writing either source tree.
    head = baseline[:baseline.index('class Accumulator :')]

    def body(code, class_name):
        decl = code[code.index('class Accumulator :'):code.index('}  // namespace Evaluation::mix9svq')]
        funcs = code[code.index('void Accumulator::clear'):code.index(
            'std::tuple<float, float, float> Accumulator::evaluateValue')]
        return (decl.replace(': private MixAccumulatorState', ': public MixAccumulatorState')
                .replace('class Accumulator ', 'class ' + class_name + ' ')
                .replace('explicit Accumulator(', 'explicit ' + class_name + '(')
                + funcs.replace('Accumulator::', class_name + '::'))

    if body(baseline, 'A') == body(candidate, 'A'):
        raise SystemExit('clean and patched kernels are identical')
    flags = ['-std=gnu++17', '-O2', '-msse4.1', '-DUSE_SSE', '-ffp-contract=off',
             '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections']
    if args.isa in ('avx2', 'avx512'):
        flags += ['-mavx2', '-DUSE_AVX2']
    if args.isa == 'avx512':
        flags += ['-mavx512f', '-mavx512dq', '-mavx512bw', '-mavx512vl', '-mavx512vnni',
                  '-DUSE_AVX512', '-DUSE_VNNI']
    if args.sanitize:
        flags += ['-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                  '-fno-omit-frame-pointer', '-no-pie']
    with tempfile.TemporaryDirectory() as tmp:
        harness = Path(tmp) / 'compare.cpp'
        harness.write_text(head + body(baseline, 'A') + body(candidate, 'B') + TEST)
        binary = Path(tmp) / 'check'
        includes = ['-I' + str(src / 'external' / name / 'include')
                    for name in ('cpptoml', 'lz4', 'simde', 'cxxopts')]
        subprocess.run([os.environ.get('CXX', 'g++'), *flags, *includes, '-I' + str(src / 'eval'),
                        harness, src / 'core/platform.cpp', '-lpthread', '-o', binary], check=True)
        subprocess.run([binary], check=True, timeout=120)


if __name__ == '__main__':
    main()
