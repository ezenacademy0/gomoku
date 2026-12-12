# Lab 1: 원본 개발판과의 첫 표준룰 비교

**두 검사 모두 개량판의 우세를 보이지 못했습니다.** 첫 검사는 제한 시간을 줄인 진단입니다. 두 번째는 착수당 최대 20초였지만 흑이 이미 유리한 상태에서 시작했으므로 중립적인 기력 검사가 아닙니다. 다른 경기의 승수를 더하지 않습니다.

| 검사 | Lab 1 승·패·무 | Lab 1 흑 | Lab 1 백 | 무효 |
|---|---:|---:|---:|---:|
| 개발용 4개국 × 2색, 0.5초 | 1승 1패 6무 | 1승 1패 2무 | 4무 | 0 |
| A 예비 5개국 × 2색, 최대 20초 | 5승 5패 0무 | 5승 | 5패 | 0 |

상대는 같은 개발판 [1387d113](https://github.com/dotb1ue/rapfi/commit/1387d11312190ec66665d361ff07a7c70221b78a)을 그대로 빌드한 [원본](../analysis/build-stock.json)입니다. [개량판](../analysis/build-lab1.json)은 [4822c481](https://github.com/ezenacademy0/gomoku/commit/4822c4812faaa5c6cfda48d677b050ef4db592d5)입니다. 두 엔진 모두 동일한 컴파일러, 강도 100, 동일한 설정·평가 가중치, 15×15 표준룰(정확히 5목)입니다. DB·상대 시간 탐색은 껐습니다. 판마다 프로세스를 새로 만들어 사용했습니다. 비교 시간과 설정은 세트 안에서만 같습니다.

## 개발용 진단

[초기 740개 국면 검사](audit-and-openings.md)에서 얻은 서로 다른 네 국면을 흑백 교차로 사용했습니다. 2스레드(CPU 7·8), 해시 128 MiB, 외부 제한 500ms, 내부 요청 350ms입니다.

| 고정 수순 | 개량판 흑 | 개량판 백 |
|---|---|---|
| 7수 | 225수 무 | 225수 무 |
| 10수 | 225수 무 | 225수 무 |
| 11수 | 100수 패 | 225수 무 |
| 14수 | 99수 승 | 225수 무 |

첫 대국의 흑백을 바꿔 같은 이점이 유지되는지 따로 봤습니다. 무승부 두 쌍, 원본이 1승 1무 한 쌍, 개량판이 1승 1무 한 쌍입니다. 여섯 무승부는 모두 225칸을 다 채웠습니다. 이 자료는 다음 개선을 위한 개발용이지 별도의 검증 국면이 아닙니다.

[원본 기보](../benchmarks/lab1-dev-500-2t) · [기보 감사](../analysis/lab1-dev-500-2t-audit.json)

## 표준룰 A 예비 세트

[경기 전 명세와 해석 한계](standard-a.md)대로 진행했습니다. 9스레드(CPU 0~8), 해시 1 GiB, 외부 제한 20초, 내부 요청 19.5초였습니다. [원본만 사용한 사전 검사](../analysis/standard-a-screen.jsonl)에서 5개 모두 흑의 강제승 표시가 나와 **결과를 보기 전부터** 편향을 명시했습니다.

| 순번 | 고정 8수 이후 추가 착수 수(개량판 흑·백) | 승자 |
|---|---:|---|
| 1 | 7·7 | 모두 흑 |
| 2 | 7·7 | 모두 흑 |
| 3 | 9·9 | 모두 흑 |
| 4 | 7·7 | 모두 흑 |
| 5 | 5·5 | 모두 흑 |

20초는 한 수에 **쓸 수 있는 최대 시간**입니다. 모든 수순이 짧게 끝나 한 수가 가장 오래 걸린 경우도 외부 시계로 193ms 미만이었습니다. 한 쌍이 2분을 넘으면 쉬기로 한 조건은 발생하지 않았습니다. 흑의 전승으로 두 엔진의 승수는 같아졌습니다. 9승 기준을 통과하지 못했으며 이 결과만으로 긴 수읽기를 비교할 수도 없습니다.

[원본 기보](../benchmarks/lab1-standard-20s) · [기보 감사](../analysis/lab1-standard-20s-audit.json) · [국면 생성기](../tools/standard_pairs.py) · [고정된 첫 국면 파일](../openings/standard-holdout.json)

두 개의 **별도 초기화 검사**에서 같은 9스레드·1 GiB 설정으로 [원본](../analysis/lab1-standard-a-baseline.json)과 [개량판](../analysis/lab1-standard-a-candidate.json)의 설정 파일·고전 평가 파일·신경망 파일 접근 및 실제 평가 출력을 대조했습니다. 다른 가중치 파일의 헤더를 살펴볼 수 있어 단순 접근과 실제 선택을 구별했습니다. [검사 방법](rapfi-asset-probe.md). 이 확인은 경쟁 착수나 과거 프로세스의 메모리 검사로 계산하지 않습니다.

## 재검사

저장소 루트에서 다음 명령을 실행합니다. 시작 전에 고정한 해시와 종료 직후 기록한 결과 해시를 지정합니다. 실행 파일과 입력까지 검사하려면 [빌드](reproduce.md) 후 각 명령에 `--baseline build/stock/pbrain-rapfi --candidate build/candidate/pbrain-rapfi --assets runtime --code tools`를 더합니다. 빌드 바이트가 다르면 일치 검사를 통과하지 않습니다.

```sh
python3 -B tools/verify_rapfi.py benchmarks/lab1-dev-500-2t \
 --manifest-sha256 7f05996a99125e04a34bd8d32efedcec5a7bc46c6669c43553a06dbb30b39379 \
 --summary-sha256 58a5ccb57ad13d4621d92b324ded713df99a42c97f637066948f76dc654850de \
 --openings-sha256 e729b5659fe46b80d14b44d262b449ab43e11d9b33235f522c08e9832c4e0a4d
python3 -B tools/verify_rapfi.py benchmarks/lab1-standard-20s \
 --manifest-sha256 9505166dab55e367c125f89de05c8f9c32bed3a9cf56c7bd9f1dbbf4f45c6f07 \
 --summary-sha256 7b2fb4edb05257056247b019a54bc90a59f0da79a055e8c5ebe220e9ebbb64d4 \
 --openings-sha256 22dd1c8f1e4968742d5a78c68df3decdc4ea0be8ae92b2c47a61c7064d68d582
```

검증기는 기록의 해시·규칙·수순·시간 제한·결과 일치 여부를 다시 계산합니다. 실행 자체의 독립적 공증이나 관측한 성적의 장래 재현을 보장하지는 않습니다.
