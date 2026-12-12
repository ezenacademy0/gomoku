# QCounter-1 · 렌주에서 금수인 맞사 대응점

[RC1](lab2-rc1.md)에만 적용하는 분리 패치입니다. 본 대국에 쓰는 Lab 1,
고정된 D1 시험판 및 RC2와 별개입니다. 실제 대국이 아니라 **후보수 평가**가
틀렸는지에 관한 사전 계획입니다. 이미 놓은 돌은 후보마다 같습니다.

## 가설

공격자가 사를 만들고 백이 유일한 방어점에서 다시 사를 만들면, 기존 연속 사
탐색은 백 방어 후의 흑을 공격자 쪽 경로로 넘깁니다. 백이 한 군데에서
바로 이길 수 있고 흑에게 즉시 승착이 없을 때, 정적 평가를 그대로 채택하기
전에 그 한 곳이 흑의 금수인지 확인해야 합니다. 예전에는 별도 수비 경로에서만
이를 검사했습니다. 탐색 결과가 바뀌는지, 특히 흑이 두려던 수의 점수와
순위가 바뀌는지는 따로 확인해야 합니다.

[패치](../patches/renju-counter-guard.patch)는 즉시 5목 판정을 먼저
적용한 뒤, 렌주 흑이 상대 승점을 하나만 마주한 경우 기존 생성기로
방어점을 찾고 실제 금수 검사를 호출합니다. 금수 표식만으로 결론 내리지
않습니다. 유일한 응수가 금수이면 두 수 뒤 패배로 반환하되 지정한 최대
수보다 늦은 승리는 무승부로 처리합니다. 렌주 이외에는 이 경로가 없습니다.

## 검사 전 고정

15×15, 좌표는 0부터 시작합니다. 공격 전 18수는 다음과 같습니다.

```text
7,7 3,7 8,3 8,4 5,8 8,5 6,8 8,6 7,8 0,0 9,8 0,3 10,8 0,6 4,7 1,12 5,7 13,13
```

- 본 문제에서 흑 (6,7) 뒤 백 (8,7)이 둔 맞사의 다음 승점은 (8,8)입니다.
  흑이 여기를 막으면 장목이라는 가설입니다. 대조군은 흑 (9,8), (10,8)을
  각각 (10,13), (14,10)으로 옮겨 장목을 제거합니다. 모든 접두 수의 적법성,
  수비 가능성, 금수는 별도 독립 검사기로 확인합니다. 이 전제가 맞지 않으면
  해당 문제에 대한 주장을 보류합니다.
- 두 판형을 회전·대칭 8개씩 시험합니다. 이들은 독립된 16개 대국이
  아닙니다. 수정 전 개발판·RC1·실험판의 PBrain 진입점에 각각 동일하게
  렌주, 한 스레드, 새 프로세스, DB·상대 시간 탐색 끔, 깊이 1만 사용합니다.
  루트에서 (6,7)과 (8,7) 이외의 후보를 막고 두 수를 함께 평가합니다.
  이 제한은 두 번째 수 이후의 방어점을 막지 않습니다. 교대 색상과
  전력을 비교하는 대국용 조건이 아닙니다.
- 최소 판정은 ① 독립 검사가 통과하고 ② 실험판에서 문제 8회 모두
  공격 수를 4수 패배로 읽으며 ③ 대조군의 해당 수 점수가 매번 기존
  RC1과 같고 4수 패배가 아니며 ④ RC1이 문제에서 한 번 이상 점수를
  놓치는 것입니다. 원본의 수치와 첫 선택이 바뀐 횟수도 모두 공개합니다.
  결과가 다르면 실패나 미확인으로 남깁니다. 누락, 추가 실행, 시간 초과나
  오류는 통과에 넣지 않습니다. 결과가 좋아도 실전 기력 향상이나 일반적인
  증명으로 확대하지 않습니다.

## 재현 절차

먼저 [독립 증명](vcf-counter-witness.md)의 검사와 아래 회귀 검사를 적용하세요.
증명이 실패한 경우 그 국면으로 엔진 점수 확인을 진행하지 않습니다.
기준 엔진과 모델은 [검증 안내](reproduce.md), RC1 준비는 [빌드 안내](variants.md)를
따릅니다. 패치 대상은 Lab 1이 아니라 RC1 소스입니다. 바이너리 지문이
다른 환경에서 바뀌면 기존 기록을 덮어쓰거나 같은 검증으로 간주하지 마세요.

```sh
python3 -B -m unittest discover -s tests -p test_vcf_counter_witness.py
python3 -B -m unittest discover -s tests -p test_renju_qcounter.py
python3 -B tools/prove_vcf_counter.py > proof.json
# RC1이 적용된 별도 작업 트리에서 한 번만 적용. git apply 전후 트리를 확인.
git -C "$RC1_WORKTREE" apply --check "$PWD/patches/renju-counter-guard.patch"
git -C "$RC1_WORKTREE" apply "$PWD/patches/renju-counter-guard.patch"
python3 -B tools/build_rapfi.py --source "$RC1_WORKTREE" --output build/qcounter --isa avx512vnni
# 열어 본 빌드 지문을 외부에 별도 보관하고 TRIAL에 넣습니다.
taskset -c "$CPU" python3 -B tools/check_renju_qcounter.py run \
  --stock "$STOCK" --rc1 "$RC1" --trial build/qcounter/pbrain-rapfi --runtime "$ASSETS" \
  --candidate-sha256 "$TRIAL" --log observations.jsonl
# 실행기가 마지막에 출력한 SHA-256을 별도로 보관하고 POST에 넣습니다.
python3 -B tools/check_renju_qcounter.py verify --candidate-sha256 "$TRIAL" \
  --log observations.jsonl --log-sha256 "$POST"
```

대국이 아니므로 각 깊이 1 요청의 상한을 3초(내부 2.8초), 탐색표를
32 MiB로 고정합니다. 새 로그만 생성합니다. 기존 로그의 검산에는
대국 엔진이나 모델이 필요하지 않습니다.
