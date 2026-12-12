# Mix9svq 증분 계산: 같은 탐색에 걸리는 시간 비교

**이 실험은 속도 측정이다.** 대국 승률이나 기력 배수를 측정하지 않는다.
[원본 1387d113](https://github.com/dotb1ue/rapfi/commit/1387d11312190ec66665d361ff07a7c70221b78a)과
[이 패치 하나](../patches/mix9-local-tile.patch)만 적용한 빌드를 비교했다. 다른 탐색 변경을 포함한 빌드에는 이 수치를 그대로 적용할 수 없다.

## 변경 내용

CPU 한 개에서 표준룰 탐색 190만 노드의 실행 위치를 표본 조사한 결과, 1,334개 표본 중 471개(35.3%)가
`Evaluation::mix9svq::Accumulator::move`에 있었다. 프로파일링용 빌드는 아래 시간 측정에서 제외했다.

돌 하나가 바꾸는 특징 벡터는 4방향으로 최대 5칸씩 뻗는다. 각 위치의 3×3 합성곱을 반영할 영역은
따라서 최대 13×13칸이다. 이 범위의 변화량을 스택의 연속된 임시 배열(10,816바이트)에 누적하면
각 합성곱 항마다 버전 테이블을 통해 저장 위치를 조회할 필요가 없다. 유효한 좌표만 원래와 같은
순서로 새 버전에 반영한다. 판 바깥 한 칸의 여백은 두 출력층 어디에서도 읽지 않는다.
또한 코드북의 이전·새 행을 미리 불러오도록 요청하는 시점을 인덱스 계산 직후로 앞당겼다.
네트워크 가중치, 정수 연산, 수 선택, 탐색 깊이, 스레드 수와 제한시간은 바꾸지 않았다.

## 고정 깊이 결과

모든 쌍에서 착수, 깊이별 평가, 탐색 노드 수, 선택 깊이, 승률 표시값과 예상 진행 수순이 일치했다.
동일한 총 11,464,416노드를 탐색하는 데 보고된 엔진 내부 시간은 **39,373 → 37,553ms**였다.
총 시간이 4.62% 줄어든 것이며, 처리량으로는 4.85% 늘었다. 66쌍 중 59쌍에서 빨랐다.

| 구분 | 쌍 | 원본(ms) | 변경(ms) | 처리량 비율 |
| --- | ---: | ---: | ---: | ---: |
| 표준 | 24 | 16,906 | 16,170 | 1.046× |
| 자유 | 24 | 14,925 | 14,190 | 1.052× |
| 렌주 | 18 | 7,542 | 7,193 | 1.049× |
| 전체 중 패치 선택에 쓰지 않은 8국면 | 48 | 33,786 | 32,246 | 1.048× |

마지막 행은 앞 세 행에 이미 포함된 부분집합이다. [개별 측정값과 빌드·입력 해시](../analysis/mix9-tile.json).
Linux x86-64, AMD EPYC 9V74, GCC 14.2, AVX-512 VNNI, 1스레드, CPU 4 고정, 새 프로세스,
동일 32MiB 기본 해시 설정, 깊이 17, 국면별 6회. 순서는 매 회 국면별로 A/B와 B/A를 맞바꿨다.
공유 VM에서 다른 CPU의 부하와 시간 측정 단위(1ms)에 따른 변동이 있다. 다른 CPU, 다중 스레드,
20초 대국에 대한 보장은 아니다.

## 재현

1. 원본 소스를 `clean`에 준비하고 같은 소스를 복사한 `tile`에는 이 패치만 적용한다.
   이미 코드에 반영된 트리에는 다시 적용하지 않는다. 두 소스 루트에 `Rapfi/`가 있어야 한다.
2. 동일한 컴파일러와 옵션으로 두 실행 파일을 빌드한다. 이 기록은 GCC 14,
   `-std=gnu++17 -O3 -DNDEBUG -DMULTI_THREADING -DUSE_SSE -DUSE_AVX2 -DUSE_AVX512 -DUSE_BMI2 -DUSE_VNNI -ffp-contract=off -mavx512f -mavx512dq -mavx512bw -mavx512vnni -mavx512vl -mbmi2`,
   LTO 및 추가 명령 모듈 비활성 기준이다. 실행 환경에서 지원하는 명령어만 사용한다.
3. [동일한 설정과 가중치](https://github.com/dotb1ue/rapfi-networks/tree/7eeb19b55219a48138756293f92211a1539bab4d)를
   `runtime` 한 곳에 둔다. CPU 번호는 실제 환경에 맞춘다.

```sh
git -C tile apply --check "$PWD/patches/mix9-local-tile.patch"
git -C tile apply "$PWD/patches/mix9-local-tile.patch"
# 두 소스를 빌드한 후 각각의 실행 파일 경로를 지정한다.
taskset -c 4 python3 tools/bench_mix9_tile.py ./base-engine ./tile-engine ./runtime > comparison.json
```

[차등 검사](../tests/check_mix9_tile.py)는 두 소스에서 커널을 직접 추출해 합성 가중치로
5×5부터 22×22까지 보드 전체를 순서대로 또는 무작위로 채우고, 되물리고, 다른 수순을 둔다.
매 단계마다 두 구현의 유효 좌표별 모양 인덱스, 특징 합, 합성곱, 영역별·전체 합을 비교한다.
SSE4.1, AVX2, AVX-512 각각 **22,644개 상태, 6,917,346개 칸**이 일치했다.
AVX-512 주소·정의되지 않은 동작 검사(ASan/UBSan)도 통과했다. 이 VM에서 LeakSanitizer가
동작하지 않아 해당 메모리 누수 검사는 제외했다.

```sh
for isa in sse avx2 avx512; do
  CXX=g++-14 python3 tests/check_mix9_tile.py ./clean ./tile --isa "$isa"
done
ASAN_OPTIONS=detect_leaks=0 CXX=g++-14 python3 tests/check_mix9_tile.py ./clean ./tile --isa avx512 --sanitize
```
