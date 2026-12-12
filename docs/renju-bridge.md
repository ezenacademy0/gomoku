# 렌주 협상 개국에서 종국까지: 별도 단축 진단

**개발판 Rapfi + 공통 개국 어댑터**와 **Gomoku-Lab 1 + 같은 어댑터**를 비교하는 연동 검사입니다. 양쪽 모두 협상에 자기 엔진의 평가를 사용합니다. 원본 Rapfi가 해당 협상 규칙을 내장했다는 뜻이 아닙니다. 착수당 20초 정식 대국, 승률 합격 판정 또는 일반 렌주 사전 선별 대국과 분리합니다.

## 정해 둔 조건

- 개국별 사전 명세: [클래식 RIF](../protocols/renju-bridge/rif.json) · [Yamaguchi](../protocols/renju-bridge/yamaguchi.json) · [Soosõrv-8](../protocols/renju-bridge/soosyrv8.json) · [Taraguchi-10](../protocols/renju-bridge/taraguchi10.json). 고정된 두 실행 파일과 여섯 런타임 파일의 SHA-256, 시간, 스레드 수와 좌석 순서가 들어 있습니다. 특정 초기 국면이나 정답 착수는 없습니다.
- 각 규칙에서 후보는 **처음 A, 다음 B 좌석**으로 한 번씩만 시작합니다. A가 가흑입니다. 협상 결과에 따라 같은 최종 색으로 두 판을 둘 수도 있습니다. 좌석을 바꿨다고 흑백 교차 대국으로 세거나, 원하는 색이 나오게 다시 시작하지 않습니다.
- 빈 판부터 여섯째 수까지는 [공통 개국 정책](renju-negotiation.md)을 사용합니다. 양쪽 모두 1스레드, 고정 깊이 3, 16 MiB 해시, 강도 100입니다. 한 좌석의 연속 결정에 최대 20초를 줍니다. 교환하지 않고 두는 수, 여러 후보 제안, 후보 선택과 백 6수 같은 묶음 안에서 시계를 다시 시작하지 않습니다.
- 여섯 돌이 정해지면 두 개국용 프로세스를 종료합니다. 확정된 흑백과 수순을 그대로 검증해 새 일반 렌주 대국기에 넘깁니다. **흑 7수는 일반 대국기가 처음으로 한 번만 요청**합니다. 개국 전용 깊이 3 진단의 흑 7수를 미리 두거나 가져오지 않습니다.
- 흑 7수부터 양쪽 모두 2스레드, 해시 128 MiB, 강도 100, 외부 500ms, 엔진 요청 350ms입니다. 신경망·설정과 CPU 두 개는 동일합니다. 데이터베이스, 상대 차례 탐색, 패스는 쓰지 않습니다. 일반 착수는 승리·만판까지 두며 흑 금수, 판정 불일치, 응답 지연이나 기술적 오류를 승패로 바꾸지 않습니다.
- 첫 시도가 무효라면 해당 규칙의 두 번째 좌석은 시작하지 않습니다. 한 시도라도 무효이면 해당 묶음은 `invalid`입니다. 이전에 끝난 유효한 진단은 보존합니다. 도중에 저장이 끊기면 미완료로 남습니다. 같은 등록을 재사용하는 기능은 없습니다.

## 실행 전과 실행 후를 구분하기

[빌드와 가중치 안내](reproduce.md)를 참고하되, 여기서는 [원본](../analysis/build-stock.json)과 [Lab 1](../analysis/build-lab1.json)에 기록한 **바이너리 해시 자체**가 일치해야 합니다. 임의의 최신 빌드나 공식 배포판으로 바꾸지 않습니다. 준비와 실제 실행은 Linux에서, 확인은 Python 3.11 이상 표준 라이브러리로 합니다. 실제 실행 환경에서는 AVX-512 VNNI 등 해당 빌드의 명령어를 지원해야 합니다.

한 규칙에 대해 저장소 최상위에서 다음과 같이 등록합니다. 예시 CPU 번호 2,3은 해당 컴퓨터에서 단독으로 쓸 수 있는 두 번호로 바꿀 수 있습니다.

```sh
taskset -c 2,3 python3 -B tools/renju_bridge.py prepare \
  --rule rif --baseline build/stock/pbrain-rapfi --candidate build/lab1/pbrain-rapfi \
  --config-dir runtime --output rif-smoke
```

`prepare`는 대국을 실행하지 않습니다. 사전 명세의 SHA-256과 양측 빌드, 런타임, 실제 로드되는 파이썬 도구 16개의 SHA-256, CPU 번호, 등록 시각, 새 실행 식별자를 `registration.json`에 고정합니다. 식별자는 개국 선택용 난수가 아닙니다. **출력된 `registration_sha256`을 실행 전에 별도로 보관**합니다. `REG`가 그 값이라면:

```sh
taskset -c 2,3 python3 -B tools/renju_bridge.py run \
  --baseline build/stock/pbrain-rapfi --candidate build/lab1/pbrain-rapfi \
  --config-dir runtime --output rif-smoke --registration-sha256 "$REG"
```

실행이 끝나면 출력된 `summary_sha256`도 별도로 보관합니다. `SUM`이 그 값이라면, 엔진 실행 없이 아래처럼 재검사합니다. 추가로 `--baseline`, `--candidate`, `--config-dir`를 주면 해당 입력 파일도 대조합니다. 소스는 해당 등록 당시 버전을 사용하세요.

```sh
python3 -B tools/verify_renju_bridge.py rif-smoke \
  --registration-sha256 "$REG" --summary-sha256 "$SUM"
python3 -B -m unittest discover -s tests -p 'test_renju_bridge.py'
```

## 검증 구조와 해석

1. `A/`와 `B/`는 **후보의 처음 좌석**입니다. `opening.jsonl`에 양측 엔진 식별, 모든 결정자의 평가 요청·응답 요약, 제안과 교환, 실제 수순을 저장합니다. `replay_event`가 점수의 관점부터 행동과 합법성, 시간 합계까지 다시 계산합니다. 백 6수 확정 이후 개국 이벤트가 하나라도 더 있으면 거부합니다.
2. `handoff.json`은 등록 파일과 개국 기록의 해시, 확정된 여섯 돌의 순서 및 해시, 최초 좌석과 최종 흑백을 묶습니다. `wire_game`은 기존 대국기의 색 선택 번호입니다. 후보가 흑이면 1, 백이면 2입니다. 진행 순서가 아니며 두 좌석에 같은 번호가 나올 수 있습니다.
3. [기존 일반 렌주 대국기](../tools/rapfi_renju_match.py)의 `play`를 한 번 호출합니다. `ordinary.jsonl` 첫 줄의 `manifest_sha256`은 **해당 `handoff.json` 전체**를 가리킵니다. [일반 대국 검증기](../tools/verify_renju_match.py)의 `judge_rows`가 수순, 시계, 프로토콜, 세 가지 판정 구현을 대조합니다. 추가로 개국을 재구성해 흑 7수가 확정된 흑의 실제 `BOARD` 응답인지 확인합니다. 일반 대국기 단독 실행이나 별개의 개국 검사 결과를 합친 기록이 아닙니다.
4. `attempts.jsonl`에는 순서대로 각 시도 파일의 해시와 판정이, `summary.json`에는 시도 목록의 해시와 진단 집계가 들어갑니다. 검증기는 무효 후의 추가 시도를 거부합니다. 무효 기록에서는 보존된 파일의 일치 여부만으로 착수 전체가 정상이라고 판단하지 않습니다. 기술적 무효는 승리나 패배가 아닙니다.

재검사는 기록의 일관성을 확인합니다. 녹화나 외부 공증을 대신하지 않습니다. 실전 기력 비교에는 독립된 개국 표본과 충분한 대국 수가 따로 필요합니다.

## 이번 실행 전 등록

[네 규칙의 등록 원본](../analysis/renju-bridge/registration)과 [사전 해시](../analysis/renju-bridge/registration/SHA256SUMS)는 실제 종국까지의 대국을 시작하기 전에 공개했습니다. [별도 개국 절차 점검](renju-negotiation.md)은 흑 7수까지 확인하는 검사로 승패에 포함하지 않습니다.

## 별도 단축 대국 결과

[실행 전 등록 커밋](https://github.com/ezenacademy0/gomoku/commit/8adebf3c043227562042a1f462543b0798da0ba5) 뒤에 각 규칙의 A·B 좌석을 한 번씩만 실행했습니다. 교섭은 한 결정당 20초 상한·탐색 깊이 3입니다. 흑 7수부터 일반 렌주로 넘겨 2스레드, 엔진 350ms, 통신 포함 500ms 상한으로 진행했습니다. 아래는 **후보가 처음 맡은 좌석**별 실제 색·총 착수·결과입니다.

| 개국 | A 좌석 | B 좌석 | 흑 7수 이후 최장 응답 |
|---|---|---|---:|
| [클래식 RIF](../analysis/renju-bridge/rif) | 백, 27수 패 | 흑, 29수 승 | 324.801ms |
| [Yamaguchi](../analysis/renju-bridge/yamaguchi) | 흑, 27수 승 | 백, 29수 패 | 324.466ms |
| [Soosõrv-8](../analysis/renju-bridge/soosyrv8) | 흑, 29수 승 | 백, 29수 패 | 323.231ms |
| [Taraguchi-10](../analysis/renju-bridge/taraguchi10) | 백, 45수 패 | 흑, 225수 무 | 327.810ms |

8판 모두 무효 없이 재생 검증을 통과했습니다. 승패가 난 7판에서 모두 흑이 이겼습니다. RIF·Yamaguchi·Soosõrv-8은 서로 같은 여섯 돌에 도달했고 Taraguchi-10만 달랐습니다. 따라서 실제로는 **백 6수까지 서로 다른 수순이 두 가지**입니다. 규칙별로 통합하지 않으며, 통계적으로 독립인 8개 국면이나 승률 합격 자료로 해석하지 않습니다. 전용 개국 기능이 없는 원본을 위해 양쪽에 같은 외부 어댑터를 붙였습니다.

[사후 요약 해시](../analysis/renju-bridge/summary-sha256.json)와 [사전 등록 지문](../analysis/renju-bridge/registration/SHA256SUMS)을 별도로 대조합니다. 예를 들어:

```sh
python3 -B tools/verify_renju_bridge.py analysis/renju-bridge/rif \
  --registration-sha256 a6e6cf18ab0323867353c5d2840892ceb0dd716b0a63e644f4f77326d48ec365 \
  --summary-sha256 c2563f282da4849a885bfa8eeb4a6e0bb7712fe3c0a869a45df3c613f1159259
```
