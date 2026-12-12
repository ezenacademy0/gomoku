# TwoFork-1 · 단기 패배 후보를 제외한 실제 응답

[검사 전 규약·증명 논리](twofork.md) · [전체 결과](../analysis/twofork/report.json) ·
[실제 응답](../analysis/twofork/paired.jsonl) · [증명 묶음](../analysis/twofork/witness.txt)

## 첫 검사 결과

| 구분 | 비교 쌍 | 실제 제거 동작 | Lab 1의 증명된 패착 | 새 실험판의 증명된 패착 | 기존 착수 제거 | 제거 후 미확정 수 선택 | 새 패착 | 서로 다른 선택 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 중점 국면 · 4,096노드 요청 | 16 | 16 | 1 | 0 | 1 | 1 | 0 | 3 |
| 중점 국면 · 500ms 외부 한도 | 16 | 16 | 0 | 0 | 0 | 0 | 0 | 0 |
| 대조 국면 · 두 한도 | 14 | 6 | 0 | 0 | 0 | 0 | 0 | 4 |

**기본 채택은 보류합니다.** 중점 국면의 좌우 반전(`focus-1`)·9스레드·
4,096노드 요청에서만 이 검사로 증명된 패착을 실전 응답에서 제외했습니다.
해당 판의 0부터 센 좌표로 [5,9] → [8,10], 원래 방향으로는 J10 → G11입니다.
J10은 이 좁은 공격으로 지는 수이고 G11은 **그 공격으로 패배가 입증되지
않은 수**입니다. G11의 승리나 무승부를 확인한 것은 아닙니다. 노드 수를
제한하지 않은 500ms 중점 검사 16쌍은 모두 같은 수를 반환해 시계 조건에서의
효과는 확인하지 못했습니다. 9스레드에서는 반복해도 같은 수가 나온다고
보장할 수 없습니다. 이번 92응답의 최대 외부 경과 시간은 329.44ms입니다.

판 전체의 최선 수를 찾은 것이 아닙니다. 여기서 **패착**은 이번 검사기가
실제로 패배를 증명한 수에만 붙였습니다. 미확정 수 역시 다른 공격으로 질 수
있습니다. 중점 국면은 같은 개발 문제의 회전·반사 8방향을 1·9스레드로
검사했습니다. 대조 국면 7개는 9스레드만 사용합니다. 한 쌍은 Lab 1과
Lab 1에 이 패치만 더한 실험판이 똑같은 문제에서 각각 한 수를 고르는
검사입니다. **대국 0판**이며, 20초 성적이나 승률로 환산할 수 없습니다.

## 평면 보드에서 다시 센 수비

- [기존 공개 국면 15개](../tools/check_twofork.py)에 대한 2,074건,
  별도 합성 국면 128개에서의 1,175건에 패배 증명이 나왔습니다.
  이 숫자는 서로 다른 대국이 아니라 **국면별 빈칸**입니다. 양성 수마다
  반격과 양쪽 승리점을 재검사해 수비 총 650,680개를 확인했습니다.
  [일반 검사](../analysis/twofork/kernel.json)와
  [주소·정의되지 않은 동작 검사](../analysis/twofork/sanitized.json)의
  기록이 일치했습니다. 이 검사는 별도 커널 대상이며 전체 엔진에
  새니타이저를 적용했다는 뜻은 아닙니다.
- 중점 국면 원형에서 전체 빈칸 211개 중 186개가 이 좁은 패배 조건을
  만족했습니다. [앞선 패착](vote-losses-results.md) J10도 포함됩니다.
  이 수가 실엔진의 루트 후보에 없었다면, 전체 판 검사에 잡혔다고 해서
  이번 실행에서 실제로 제거했다고 세지 않습니다.
- `witness.txt` 각 줄은 국면 이름, 225비트 패배 마스크, 열거한 수비 수,
  양성 후보 수, 후보별 `m:q:r1:a1:b1:r2:a2:b2`입니다. 점 번호는
  `x+15*y`, 마스크 오른쪽 끝이 0번입니다. `m`이 후보, `q`가 상대의
  응수이고 나머지는 각각 갈래의 착수점과 승리점 쌍입니다.

## 재현

[Lab 1 및 자산](reproduce.md), Linux·GCC 14.2·AVX-512 VNNI를 사용합니다.
[빌드 지문](../analysis/twofork/build.json) · [설정 단계 검사](../analysis/twofork/setup.json)

```sh
git worktree add --detach ../tf 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../tf apply --check "$PWD/patches/twofork.patch"
git -C ../tf apply "$PWD/patches/twofork.patch"
mkdir -p build
g++-14 -std=gnu++17 -O2 -Wall -Wextra -pedantic -I../tf/Rapfi tests/verify_twofork.cpp -o build/tf-check
TF=analysis/twofork
BIN=ca5291869582b0ae5490765a670ba020298c41841a5c59d05b540e5f3db81f94
POST=b79e6a9355b432799bc738dc9b168233da73c969b2db18703521c4d859e664db
python3 -B tools/check_twofork.py --checker build/tf-check --write-certificates build/tf-traces.txt kernel | cmp - "$TF/kernel.json"
cmp build/tf-traces.txt "$TF/witness.txt"
python3 -B tools/check_twofork.py --checker build/tf-check verify --candidate-sha256 "$BIN" \
  --log "$TF/paired.jsonl" --log-sha256 "$POST" | cmp - "$TF/report.json"
```

감사에는 빌드한 커널만 필요합니다. 새 엔진으로 다시 조사할 때는 이전
기록과 섞지 않고 빈 파일명으로 따로 남기세요. CPU 0~8을 따로 비워 둡니다.
스레드 순서와 중단 시점에 따라 선택은 달라질 수 있습니다.

```sh
python3 -B tools/build_rapfi.py --source ../tf --output build/twofork --isa avx512vnni --jobs 2
C=build/twofork/pbrain-rapfi
CANDIDATE=$(sha256sum "$C" | cut -d' ' -f1)
taskset -c 0-8 python3 -B tools/check_twofork.py --checker build/tf-check run \
  --candidate-sha256 "$CANDIDATE" --lab1 build/candidate/pbrain-rapfi --candidate "$C" \
  --runtime runtime --log build/twofork-fresh.jsonl
```

공개된 Lab 1 해시와 실행 파일이 다르면 비교가 거부됩니다. 양쪽을 같은
AVX-512 VNNI 플래그로 만들었다고 해서 다른 환경에서 해시가 같다는
보장은 없습니다. 여기서 측정한 실제 주체와 단독 실행 여부까지 공개
기록으로 공증하지는 못합니다.
