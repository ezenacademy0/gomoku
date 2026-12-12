# 자유룰 F1 · 엔진을 바꾸고 색을 뒤집은 10판

**Lab 1 기준 3승 3패 4무, 무효 0판.** 흑은 1승 2패 2무, 백은 2승 1패 2무였습니다.
무승부는 이긴 것으로 세지 않아 10판 중 9승 기준에 미달했습니다.
이는 15×15에서 장목도 승리인 자유룰 결과입니다. 표준룰, 정식 릴리스 상대 진단,
RC1 등 다른 후보의 성적과 합치지 않습니다.

| 시작 국면 | 개량판 흑 | 개량판 백 | 두 판을 비교하면 |
|---|---|---|---|
| f1-000080 | [무 225수](../benchmarks/lab1-freestyle-f1-20s/game-001.jsonl) | [무 225수](../benchmarks/lab1-freestyle-f1-20s/game-002.jsonl) | 두 번 만판 |
| f1-000124 | [무 225수](../benchmarks/lab1-freestyle-f1-20s/game-003.jsonl) | [무 225수](../benchmarks/lab1-freestyle-f1-20s/game-004.jsonl) | 두 번 만판 |
| f1-000129 | [승 61수](../benchmarks/lab1-freestyle-f1-20s/game-005.jsonl) | [패 65수](../benchmarks/lab1-freestyle-f1-20s/game-006.jsonl) | 흑 두 번 승 |
| f1-000152 | [패 52수](../benchmarks/lab1-freestyle-f1-20s/game-007.jsonl) | [승 46수](../benchmarks/lab1-freestyle-f1-20s/game-008.jsonl) | 백 두 번 승 |
| f1-000321 | [패 68수](../benchmarks/lab1-freestyle-f1-20s/game-009.jsonl) | [승 66수](../benchmarks/lab1-freestyle-f1-20s/game-010.jsonl) | 백 두 번 승 |

다섯 쌍 중 **2쌍은 두 번 모두 만판**, 3쌍은 원본과
개량판의 색을 바꿔도 같은 색이 이겼습니다. 따라서 이 열 판만으로 특정
엔진의 우세나 기력 배수를 말할 수 없습니다. 실제 기록에서 통신을 포함한
최장 응답은 19.5637초였습니다.

## 조건과 기록

[사전 규약 및 선별](freestyle-f1.md)대로 수정 전 개발판
`1387d113`과 [Lab 1](lab1.md)을 같은 조건에서 비교했습니다. 최대 강도
100, 9스레드, 1 GiB 탐색표, 데이터베이스·상대 시간 탐색 끄기,
내부 19.5초·통신 포함 20초입니다. 2판, 4판을 마친 지점에서만 다른
실험을 위해 대기했고, 같은 명세와 기록에 이어 뒀습니다. 진행 중인 판을
다시 두거나 불리한 시작 국면을 다른 것으로 바꾸지 않았습니다.

- [전체 대국과 장부](../benchmarks/lab1-freestyle-f1-20s) · [종료 기록](../benchmarks/lab1-freestyle-f1-20s/summary.json) · [독립 재검사](../analysis/lab1-freestyle-f1-20s-audit.json)
- 실제 파일 접근 확인은 별도 준비 과정에서 했습니다. [수정 전](../analysis/lab1-freestyle-f1-baseline.json) · [개량판](../analysis/lab1-freestyle-f1-candidate.json)
- [난수 시드](../analysis/freestyle-f1/seed.hex), [제외 키](../analysis/freestyle-f1/blocked.json), [개발판 단독 선별 원문](../analysis/freestyle-f1/stock.jsonl), [실제 출발점](../analysis/freestyle-f1/openings.json)

최종 종료 기록 SHA-256: `99f6e36afda7daf550c396d7a1ce3780eee3b091f6d4cd7c70eeae1d79d5c867`

아래 명령은 엔진을 실행하지 않습니다. 공개된 입력으로 선별과 기보를
다시 확인합니다. 숨김 파일 `.lock`을 포함해 원본 바이트를 보존해야 합니다.
공개 재검사는 실행 환경이나 비공개 파일명 목록을 공증하는 절차가 아닙니다.

```sh
python3 -B tools/public_f1_replay.py
python3 -B tools/rapfi_scorecard.py --check
```
