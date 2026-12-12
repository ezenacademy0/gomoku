# Policy-M1: 같은 국면에서 후보 수의 원시 점수를 다시 쓸 수 있을까?

[RC1](lab2-rc1.md) 뒤에만 적용하는 [독립 실험](../patches/mix9-policy-memo.patch)이다.
[타일](mix9-tile.md)과 [값 평가](mix9-head4.md)의 처리량 수치에 이 결과를 더하지 않는다.
목표는 **같은 탐색을 더 빨리 끝내기**이며 대국 승률, 20초 제한에서의 기력, 9스레드 성능은 측정하지 않는다.

### 변경점과 반증 방법

정적 평가를 전이표에서 얻더라도 수를 정렬하려면 Mix9svq 정책망이 다시 필요할 수 있다.
M1은 15×15에서만 평가기·흑백별로 256개 국면을 둔다. 해시로 슬롯을 찾고, 수평 15행의
64비트 점유 정보가 모두 같으며 이번 요청의 모든 칸이 저장되어 있을 때만 원시 float 값을 사용한다.
`getKeyAt<STANDARD>(Pos(5,y),0)`은 행 전체를 일정량 회전하는 함수다. 다른 룰에도
표준룰의 판정을 적용하는 것이 아니다. 정책값 정규화, 히스토리, 후보 정렬은 캐시하지 않는다.
요청 일부만 있으면 전부 원래 방식으로 계산한다. 판을 초기화하면 캐시도 비운다.

적중 시에는 아직 적용하지 않은 착수·되돌리기 큐를 건드리지 않는다. 다음 실제 평가 전에 반영하거나
반대 동작으로 취소한다. 별도 `AUDIT` 빌드는 적중 시에도 실제 계산을 수행해 요청한 출력의 비트를
비교하고 하나라도 다르면 즉시 종료한다. 일반 M1은 큐를 건드리지 않으므로 이 감사만으로 충분하지 않다.
실제 양쪽 실행의 수순과 노드 수도 별도로 비교한다. 새 정책이나 시간 배분은 없다.
색당 최대 320KiB, 스레드당 최대 640KiB(배열 외 할당 부가비용 제외)를 더 쓰며, 적중이 적거나
메모리 접근 비용이 크면 오히려 늦어질 수 있다.

### 실행 전 결정한 문턱

[실행기](../tools/bench_mix9_policy.py)는 Linux 논리 CPU 하나에 고정한다. 매번 새 엔진 프로세스,
동일 설정·가중치, 1스레드, 강도 100, 시간·노드 제한 없이 고정 깊이, 데이터베이스·상대 시간 탐색 끔.
`BOARD` 뒤 착수를 받은 다음에만 `END`를 보낸다. 매 실행의 실제 착수와 깊이별 노드 수·평가·표시 승률·
선택 깊이·예상 수순의 지문이 RC1과 M1에서 달라지면 탈락이다. 시계는 엔진의 `TOTALTIME`(ms)이다.
일부 국면만 골라 재계산하지 않는다. 개발판 원본과 Lab 1은 탐색이 달라질 수 있어 맥락으로만 기록한다.

1. [구조 검사](../tests/mix9_policy_memo.cpp): 같은 64비트 해시에 15행의 각 64비트를 바꾼 960회,
   요청 교집합·부분집합·합집합, 색 분리, 초기화, float 비트를 확인한다. ASan·UBSan으로도 실행한다.
   그 후 기존 타일 검사 인덱스 0·4·8·6에서 깊이 16으로 원본·Lab 1·RC1·M1·감사판을 각각 실행한다.
   15×15 표준·자유·렌주의 합산 적중률 ≥5%, 재계산 대조 ≥5,000칸, 비트 차이 0건,
   20×20 자유룰에서는 캐시가 비활성이어야 한다. 여기서 실패하면 시간 비교를 시작하지 않는다.
2. 시드 453917로 15×15 합성 국면을 룰별 4개씩 만든다. 중앙부터 4에서 7수를 두며
   같은 색 3개가 직선상 5칸 안에 드는 국면은 처음부터 생성 대상에서 제외한다.
   깊이 17에서 각 국면을 원본·Lab 1·RC1·M1 순서가 균형을 이루도록 4차례 교차한다(총 192회).
   48쌍 합산 처리량 비율 `ΣRC1_ms / ΣM1_ms` ≥1.02, 쌍별 비율 중앙값 ≥1.01,
   30쌍 이상 및 국면 합산 기준 8개 이상에서 빨라야 하며 룰별 합산 비율도 모두 ≥0.99여야 한다.
3. 통과한 경우에만 같은 12국면에서 깊이 18, RC1과 M1에 한해 2회 순서를 바꾼다.
   합산 비율 >1, 국면 합산 7개 이상에서 빨라야 하고 각 룰 합산 비율 ≥0.99여야 한다.
   같은 표본의 깊이를 바꾼 확인이지 별도 독립 검증은 아니다. 이 문턱은 채택 전 선별 조건이며
   통계적 유의성이나 다른 컴퓨터에서의 효과를 보장하지 않는다.

### 재현

[공통 재현 절차](reproduce.md)로 `build/stock`, `build/lab1`, `runtime`을,
[RC1 빌드](lab2-rc1.md)로 `build/rc1`을 준비한다. 모든 빌드의 컴파일러와 ISA는 동일해야 한다.
다음은 AVX-512 VNNI와 BMI2를 지원하는 Linux, GCC 14, 저장소 최상위, 새 폴더 기준이다.

```sh
git worktree add --detach ../m1-src HEAD
for p in lab2-rc1 mix9-policy-memo; do
  git -C ../m1-src apply --check "$PWD/patches/$p.patch" &&
  git -C ../m1-src apply "$PWD/patches/$p.patch" || exit 1
done
python3 -B tools/build_rapfi.py --source ../m1-src --isa avx512vnni --output build/m1
# 별도 감사용 컴파일러 래퍼: 이 매크로는 두 변경 번역 단위에서만 쓰인다.
printf '%s\n' '#!/bin/sh' 'exec g++-14 -DGOMOKU_POLICY_AUDIT "$@"' > build/m1-audit-cxx
chmod +x build/m1-audit-cxx
python3 -B tools/build_rapfi.py --source ../m1-src --isa avx512vnni \
  --output build/m1-audit --cxx "$PWD/build/m1-audit-cxx"
g++-14 -O2 -std=gnu++17 -I../m1-src/Rapfi/eval tests/mix9_policy_memo.cpp -o build/check-m1
build/check-m1
g++-14 -O2 -std=gnu++17 -I../m1-src/Rapfi/eval tests/mix9_policy_memo.cpp \
  -fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -no-pie -o build/check-m1-san
ASAN_OPTIONS=detect_leaks=0 build/check-m1-san
run_phase() {
  taskset -c 4 python3 -B tools/bench_mix9_policy.py "$1" "build/m1-$1.jsonl" \
    --stock build/stock/pbrain-rapfi --lab1 build/lab1/pbrain-rapfi \
    --rc1 build/rc1/pbrain-rapfi --memo build/m1/pbrain-rapfi \
    --audit build/m1-audit/pbrain-rapfi --runtime runtime
}
run_phase pilot
# pass_mechanism이 true인 경우에만 run_phase compare
# compare의 pass_time이 true인 경우에만 run_phase confirm
python3 -B tools/bench_mix9_policy.py replay build/m1-pilot.jsonl
```

`replay`는 실행 순서, 국면, 지문 일관성 및 계산 결과를 재확인한다.
실제 실행을 증명하는 외부 서명이나 하드웨어 검증은 아니다.
