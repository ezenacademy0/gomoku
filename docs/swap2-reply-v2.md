# Swap2 Reply v2: 실제로 둘 백수와 두 돌 제안의 가치를 나눠 확인

**기본값 끔. 대국이 아닌 고정 깊이 선택 실험**이다. Gomoku-Lab 1
`4822c4812faaa5c6cfda48d677b050ef4db592d5`에 `patches/swap2-reply-v2.patch`
하나만 적용한다. 기존 가중 추첨, Reply v1과 중첩하지 않는다. 개발판
`1387d113`, Lab 1, 새 후보를 구별한다. 안정판과의 비교는 아니다.

## 바꾼 이유

[Reply v1](swap2-reply.md)은 새 입력 64개에서 선택이 한 번도 바뀌지 않았다.
추가 128개 중 6개에서만 두 수를 검토했고 모두 기각됐다. 여기서 찾은 문제는
둘이다. 첫째, 탐색 깊이에 따라 백의 최선수가 바뀌면 각 시점의 최선값은 지금
둘 **특정 백수**의 값이 아니다. 둘째, 일반 탐색이 고른 흑5는 백4에 대한
가장 강한 대응이다. Swap2에서 백4·흑5 두 수를 모두 두는 사람은 상대에게
색 선택권을 넘긴다. 그 사람에게 필요한 흑5는 최강의 흑수가 아니라 양쪽 차이가
작은 흑수다. 따라서 v1의 점수 임계값만 완화하는 대신 평가할 행동을 바꾼다.

## 네 단계, 한 시계

설정은 `START 15`, `INFO rule 1`, `INFO strength 100`, `INFO pondering 0`,
`INFO timeout_match 0`, `INFO hash_size 16384`, `INFO timeout_turn 20000`,
`INFO swap2_reply 2`다. `INFO swap2_reply 0`으로 끈다. 1은 v1의 값이라 거절한다.
`SWAP2BOARD`부터 `DONE`까지 시간순 0/3/5개 돌을 `x,y` 또는 교대 태그
`x,y,1`·`x,y,2`로 받는다. `INFO rule 6`은 자유룰이므로 거절한다. 빈 판은
상류의 9개 균등 추첨을 그대로 쓴다. [v1의 입력·탐색 제약](swap2-reply.md)도 적용한다.

1. **직접 선택.** 세 돌(H3) 또는 다섯 돌(H5)에서 일반 탐색을 한다. 마지막
   완료 깊이를 `d`, 네 번의 연속 완료 백 관점 값을 `vᵢ`, 해당 수를 `Wᵢ`,
   최신 수를 `W*`라 하자. 네 수가 모두 같고 부호가 충돌하지 않으면 원래
   선택을 유지한다. 최종 주 스레드 기록과 실제 선택이 다르거나 전술 특수값,
   얕은 탐색이면 모험하지 않는다.
2. **백수 확정 후 재평가.** `d≥6`이고 위의 부호 충돌 또는 최선수 변경이
   있으면 복제 판에 `W*`를 놓고 일반 흑 차례를 `d−1`까지 확인한다.
   백 관점 값 `kᵢ`는 이 흑 평가의 음수다. 백을 가졌을 때는 같은 수를 이미
   읽었으면 `min(vᵢ,kᵢ)`, 아니면 그 수를 실제로 읽은 `kᵢ`를 쓴다. 흑을
   가졌을 때는 상대가 백수를 고르므로 `−max(vᵢ,kᵢ)`다. 직접 선택을
   뒤집으려면 같은 명목 깊이끼리 네 쌍 중 세 쌍 이상에서 우세하고 네 값 중
   최솟값도 더 커야 한다. H5는 여기서 결정이 끝난다.
3. **흑5 후보 생성.** H3이고 `d≥7`이며 백·흑 각각의 관측 최솟값이 모두
   음수인 경우에만 같은 백4에서 상류의 `BALANCE_ONE`을 편향 0으로 한 번
   호출한다. 깊이 `max(5,⌊d/2⌋)`의 **흑5 좌표만** 가져온다. 균형 탐색의
   내부 점수는 다음 단계에 쓰지 않는다. 이전 판과 평행이동·색 교환으로
   같은 수라고 가정하지 않는다.
4. **실제 제안 검증.** 별도의 초기화한 판에 백4·흑5를 놓고 제한 없는 일반
   탐색을 `d−2`까지 한다. 마지막 네 백 차례 값이 `qᵢ`이면 제안 이후 상대가
   유리한 색을 고를 수 있으므로 `−max|qᵢ|`가 두 직접 선택의 관측 최솟값을
   모두 엄격히 넘어야 두 돌을 출력한다. 동점은 직접 선택이다.

입력 파싱 전부터 한 번만 잰다. 추가 단계는 앞 단계보다 짧아야 하며 총 잔여 시간에서
최소 15ms(큰 표에서는 `KiB/2048`ms)를 남긴다. 40ms 미만이면 새 단계에 진입하지
않는다. 각 가상 판 전후에 탐색표와 검색 상태를 지우고 네트워크 평가를 새 판에
동기화한다. 확인이 덜 끝났거나 중단된 경우에는 **추가 선택을 전부 버리고 원래
응답으로 돌아간다**. 프로토콜 판에는 마지막 실제 결정만 반영한다. 시계는 협력적으로
중단되므로 외부 시간 검사가 별도로 필요하다.

## 사전 고정한 관찰 단위

[계획](../analysis/swap2-reply-v2/registration/plan.json)과
[검사 대상 해시](../analysis/swap2-reply-v2/registration/SHA256SUMS)를 먼저 고정한다.

- **주 표본 64개**: 좌표 생성군 32개와 상류 엔진이 균형수를 만든 32개를 따로
  집계한다. 두 군 각각 H3 24개, H5 8개다. 후자는 미리 만든 흑1·백2에
  상류 `YXBALANCEONE 0` 깊이 7로 흑3을 붙인다. H5라면 상류 일반 탐색 깊이
  8로 백4, 균형 탐색 깊이 7로 흑5를 붙인다. 실제 상류가 자발적으로 두 수를
  제안했다는 주장이 아니다. 점수로 입력을 채택·배제하지 않는다.
- **중복 방지**: 15×15 판 전체의 여덟 대칭만 인정하여 흑·백 색별 H3 집합을
  대조한다. 책 9개, v1의 64+128개, 앞서 생성한 새 H3를 모두 제외한다.
  생성군은 상류에 질의하기도 전에 과거 두 흑점 중 어느 하나라도 해당 백점과
  같은 대칭 쌍이 되는 흑1·백2를 배제한다. 상류가 돌려준 결과는 교체하지 않는다.
- **분리**: 기존 책 9개는 익숙한 입력으로 따로 기록한다. 최초 64개 및
  추가 전용 최대 128개에서 실제 제안자가 최종 백·흑이 된 예를 각각 확인한
  순간 추가 열을 멈춘다. 책 입력은 이 중지 조건에도 넣지 않는다. 한쪽이
  안 나오면 미확인으로 두며 색·응답·착점을 강제하지 않는다.
- H3 수신자는 최초 2번석이고, H5 수신자는 최초 1번석이다. 제안이 나오면
  매번 실제 상류 엔진에 H5를 넘긴다. 상대가 `SWAP`으로 흑을 택하면 제안자가
  백6을 `YXNBEST 1`로 둔다. 상대가 백6을 두면 그 좌표를 `TURN`으로 받아
  제안자가 흑7을 둔다. 보존된 판에서의 결과와 새 `BOARD`를 대조한다. 주 표본에서
  입력 길이별로 백 유지와 흑 교환의 첫 예도 확인한다. 합성 검사는 이 실측을
  대체하지 않는다.
- 1스레드, 전력 100, 16 MiB 탐색표, 공통 Standard NNUE. 직접 깊이 10,
  확정수 9, 흑5 생성 5, 일반 확인 8이다. 모든 추가 단계는 깨끗한 별도 Lab 1으로
  재검사하고, 패치 끔·켬과 Lab 1의 직접 탐색 기록이 같은지도 검사한다.
- 선택이 달라진 주 표본만 상류 개발판으로 총 명목 깊이 14/13에서 다시 본다.
  흑 교환은 백 차례 값의 음수, 백 유지 시 백수 하나를 확정하고 흑 차례 값의 음수,
  두 수 제안은 확정된 두 수 뒤 백 차례 값의 절댓값의 음수다. 확정 수만큼
  판정 깊이를 줄이며, 같은 선택이면 짝 차이 0이다. 변화 ≥4개, 깊이 14의
  개선 수 > 악화 수, 차이 합 >0, 깊이 13의 차이 합 ≥0, 좌표 생성군만의
  깊이 14 차이 합 ≥0을 **모두** 요구한다.
- 같은 계통의 심사 엔진, 서로 상관된 반복 평가, 과감한 가지치기, 짧은 고정 깊이의
  한계가 있다. 이 조건을 넘겨도 승률·기력 상승이 입증되지는 않는다. 기존
  가중 추첨 대국이나 다른 규칙 대국의 점수와 합치지 않는다.

## 재현

저장소 루트에서 위에 명시한 Lab 1과 상류 개발판 빌드, 검증된 Networks
자산 경로를 준비한다. Linux/GCC 14 및 AVX512VNNI 기준이다. 각 명령은 동일한
한 CPU에 고정한다. 기존 결과와 같은 경로를 덮어쓰거나 실패한 선택을 재시도하지 않는다.

```sh
sha256sum -c analysis/swap2-reply-v2/registration/SHA256SUMS
git worktree add --detach ../reply2 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../reply2 apply --check "$PWD/patches/swap2-reply-v2.patch"
git -C ../reply2 apply "$PWD/patches/swap2-reply-v2.patch"
g++-14 -std=gnu++17 -I../reply2/Rapfi tests/swap2_reply2_synthetic.cpp -o reply2-unit
./reply2-unit
python3 -B tests/test_swap2_reply2.py
timeout -k 5 240 python3 -B tools/build_rapfi.py --source ../reply2 \
  --output build/reply2 --isa avx512vnni --jobs 1
timeout -k 5 180 python3 -B tools/check_swap2_reply2.py prepare --runtime runtime \
  --stock build/stock/pbrain-rapfi --output reply2-inputs.jsonl
S=$(sha256sum reply2-inputs.jsonl | cut -d' ' -f1)
C=$(sha256sum build/reply2/pbrain-rapfi | cut -d' ' -f1)
python3 -B tools/verify_swap2_reply2.py --seeds reply2-inputs.jsonl --seed-sha256 "$S"
# 위 두 해시와 생성 입력을 먼저 별도로 보존한 뒤에만 후보를 실행한다.
timeout -k 5 300 python3 -B tools/check_swap2_reply2.py screen --runtime runtime \
  --stock build/stock/pbrain-rapfi --lab build/lab1/pbrain-rapfi \
  --candidate build/reply2/pbrain-rapfi --candidate-sha256 "$C" \
  --seeds reply2-inputs.jsonl --seed-sha256 "$S" --output reply2-observations.jsonl
python3 -B tools/verify_swap2_reply2.py --seeds reply2-inputs.jsonl --seed-sha256 "$S" \
  --candidate-sha256 "$C" --receipt reply2-observations.jsonl
```

검사기는 기록의 일관성을 확인할 뿐 누가 해당 바이너리를 실행했는지를 인증하지는
않는다. 영수증의 외부 SHA-256도 대조한다. 패치는 GPL-3.0-or-later Rapfi의
수정본이며 상류 저작권 및 라이선스 표기를 유지한다.
