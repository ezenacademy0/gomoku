# Swap2 Reply v2를 실제 두 판에서 점검하는 방법

**목적은 대국 중 동작 확인이다.** 기존 [선택 실험](swap2-reply-v2.md)은 정해진
그림에서 같은 깊이의 판단을 비교했다. 이번엔 제한 시간 아래 빈 판부터 양쪽 엔진이
직접 결정하고 끝까지 둔다. 앞서 시험한 가중 추첨판, 안정판, 선택 실험의 수치나
다른 규칙 성적과 합산하지 않는다. 두 판은 기력·승률 추정이나 20초 10국 합격
판정에 쓰지 않는다. 후보는 **Lab 1 + Reply v2**라서 승패를 이 옵션 하나의
효과로 귀속할 수도 없다.

## 대국 전 고정

- [약속한 조건](../analysis/swap2-reply-v2/paired/protocol.json), [검사할 파일과 해시](../analysis/swap2-reply-v2/paired/SHA256SUMS).
  상류 개발판 `1387d113`과 [단독 패치](../patches/swap2-reply-v2.patch)를 적용한
  Lab 1을 비교한다. 두 실행 파일의 SHA-256, 도구, 가중치, 구성 파일, CPU,
  빈 판 계획을 경기 전 `manifest.json`에 고정하고 그 해시를 별도 보관한다.
- Linux, 하나의 동일한 논리 CPU, 각각 1스레드, 탐색표 16 MiB, 전력 100,
  공통 Standard NNUE와 구성, 데이터베이스·상대 시간 탐색 끔. 깊이·노드 수
  추가 제한 없음. 15×15, `INFO rule 1`(정확히 5목). `INFO rule 6`인
  자유룰과 다르다. 게임별로 양쪽 프로세스를 새로 띄우고, 같은 고정
  `TRACESEARCH`로 평가기 로드를 확인한 뒤 표와 판을 지운다. 이 준비 검사는
  대국 위치를 쓰지 않는다.
- 후보가 제1석인 판, 제2석인 판을 **각 한 번** 진행한다. `SWAP2BOARD`에
  고정 입력, 임의로 고른 유리한 순서, 외부 추첨값을 주지 않는다. 양쪽 모두
  맨 처음 본래의 9개 책에서 엔진이 직접 뽑는다. 같은 제안의 반복, 같은 색을
  연달아 맡는 경우, 불리한 결과, 옵션 미작동을 이유로 바꾸지 않는다.
  **두 판의 자리를 바꾸는 것이지 같은 시작도를 색만 바꿔 재생하는 것이 아니다.**

## 착수와 시간

1. 제1석이 흑1·백2·흑3을 제시한다. 제2석의 답은 흑을 고르는 `SWAP`,
   백4 한 수, 또는 백4·흑5 두 수 제안이다. 제안 뒤에는 제1석이 흑을 고르는
   `SWAP`이나 백6을 결정한다. 한 수만 놓은 쪽이 백이다. 흑을 고르면
   **새 돌을 놓지 않는다**. 두 돌을 제안한 사람의 최종 색은 상대가 결정한다.
2. 후보에만 `INFO swap2_reply 2`를 주되 양쪽의 협상 출력은 모두
   `INFO show_detail 2`다. 상류 `Opening::decideAction`은 백4 또는 교환만
   택하므로 두 판이 완료될 때 후보의 H3(세 돌 수신) 기회는 **한 번**이다.
   H5는 후보가 실제로 두 수를 제안해야만 상류가 받는다. 이 상대와는 후보가
   H5를 받는 상황 자체가 생기지 않는다. 자료를 만들려고 대신 착수하지 않는다.
3. 각 협상 응답 전체와 일반 착수 각각에 양쪽 똑같이 **내부 350ms, 외부 500ms**를
   준다. 실제 초시계는 첫 명령 쓰기 전부터 행동 응답이 읽힌 시점까지다.
   3개·2개 돌을 내더라도 한 번의 시계다. 내부 350ms는 협력적으로 중지하는
   목표이며 150ms는 전송·중지 오차를 포함한 양쪽 동일한 여유다.
   자식 탐색에 새 착수시간을 부여하지 않는다. 후보의 확정수 재평가, 두 돌
   생성, 검증은 모두 남은 시간에서만 진행된다. `native`·`clock`·`incomplete`
   등 합법적인 복귀도 그대로 둔다. 외부 한계를 넘기거나 엔진이 실패하면
   기술 무효로 남기고 중단한다. 미완료·손상된 판도 보존하고 재시도하지 않는다.
4. 각 행동 **이후** 다음 명령을 받을 상태인지만 `ABOUT`과
   `YXSHOWHASHUSAGE`로 확인한다. 이때 상대 수나 다음 판은 전달하지 않는다.
   `start_ns`·`read_ns`·`elapsed_ns`·`idle_ns`와 응답 경계 표식을 보존한다.
   색 결정 후 양쪽에 똑같이 상세 출력 해제, `INFO rule 1`, `YXHASHCLEAR`와
   `RESTART`를 보낸다. 후보의 Reply도 끈다. 각 엔진의 첫 일반 차례에만
   **그 차례의 시계 안에서** 실제 착수 순서 전부를 `BOARD`로 건넨다.
   이후 `TURN`으로 둔다. 백4/백6을 누락하거나 중복하지 않는다.

## 재검사와 해석

실행기나 C++ 엔진을 불러오지 않는 별도 검사기가 `.lock`과 판별 SHA-256,
경기 전·후 해시, 엔진 식별과 종료, 실행 순서와 시계, 응답 단계, 시작 좌석과
실제 색, 겹친 돌·불법 좌표·장목·승부 후 착수·만판 무승부를 다시 확인한다.
후보의 직접 탐색을 상세 출력과 대조하고 내부 검사가 실제 시작된 경우
제안에 쓴 좌표, 잔여시간, 보수적 평가와 색 변경 조건을 별도로 계산한다.
마지막 탐색이 중단될 때는 마지막 **완료** 깊이의 부호만으로 실전에서 내놓은
행동이 달라졌다고 추정하지 않는다. 기록의 일관성을 확인할 뿐 실행 주체와
난수의 공정성 또는 미출력 내부 상태까지 증명하지는 않는다.

판별 `candidate_seat`(최초 1·2석), `candidate_color`(최종 1=흑·2=백),
`choices`(응답·단계·시간), `result`(후보 시점)를 분리한다. `distinct_H3`는
세 돌의 실제 좌표와 순서가 같은 경우만 합친다. `candidate_receiver_decisions`,
`candidate_audits_started`, `candidate_overrides`는 각각 후보가 직접 받은 결정,
내부 재탐색에 진입한 결정, 비교 가능한 직접 응답을 실제로 바꾼 결정의 수다.
모두 0인 항목도 그대로 보고한다. 시계 복귀와 무효를 승리로 세지 않는다.

## 실행 예시

저장소 루트에서 이전 문서와 같은 동결 바이너리와 자산을 준비한다.
한 번의 실험에 새 빈 이름 하나만 쓴다. 아래 `PRE`와 `POST`는 **각 단계에서
별도 보관한 값**이다. 검사 중인 파일에서 즉석으로 다시 구해 통과시키지 않는다.

```bash
CPU=2
RUN="$PWD/reply2-pair"
BASE="$PWD/build/stock/pbrain-rapfi"
CAND="$PWD/build/reply2/pbrain-rapfi"
ASSETS="$PWD/runtime"
go=(taskset -c "$CPU" python3 -B)
common=(--baseline "$BASE" --candidate "$CAND" --config-dir "$ASSETS")
args=("--output" "$RUN" --variant swap2 --pairs 1 --threads 1 --hash-kib 16384 \
      --turn-ms 500 --margin-ms 150)
sha256sum -c analysis/swap2-reply-v2/paired/SHA256SUMS
"${go[@]}" tests/test_rapfi_reply2_match.py
"${go[@]}" tools/rapfi_reply2_match.py "${common[@]}" "${args[@]}" --prepare-only
# 여기서 출력된 manifest_sha256을 별도 고정하고 PRE에 지정한다.
"${go[@]}" tools/probe_reply2_match.py "${common[@]}" --run "$RUN" \
    --manifest-sha256 "$PRE" --output "$RUN-assets.json"
# 자산 확인은 별도 프로세스의 준비 단계이며 대국이나 협상은 하지 않는다.
# 계획과 PRE 검토 후에만 아래를 한 번 실행한다. 실패 시에도 덮어쓰지 않는다.
timeout -k 5 360 "${go[@]}" tools/rapfi_reply2_match.py "${common[@]}" "${args[@]}" \
    --manifest-sha256 "$PRE"
# summary_sha256을 별도 고정하여 POST에 지정한다. .lock도 함께 보존한다.
"${go[@]}" tools/verify_reply2_match.py "$RUN" --manifest-sha256 "$PRE" \
    --summary-sha256 "$POST" --code tools --assets "$ASSETS" \
    --baseline "$BASE" --candidate "$CAND"
```
