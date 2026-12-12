# Gomoku-Lab 1: 원본과 달라진 점

[기준 빌드](../analysis/build-stock.json)와 [통합 빌드](../analysis/build-lab1.json)는 개발판 0.44.01을 GCC 14.2, AVX-512 VNNI로 빌드한 것입니다. 소스 트리와 바이너리 해시가 다르고, 컴파일러·옵션·대국용 모듈은 같습니다. `ABOUT`의 버전 문자열에 `Gomoku-Lab 1`을 덧붙여 원본과 구분했습니다.

- **렌주**: 한 줄에 두 사가 겹치는 흑 금수 지점도 백의 합법적인 방어가 될 수 있습니다. [수비 후보 복구](renju-endpoint.md)를 통해 백에게 유일한 승착이 있는 국면에서 과거 착수 순서 때문에 그 수를 놓치는 현상을 고쳤습니다. [통합판 실제 응답](../analysis/renju-endpoint-results.json)은 그 순서에서 0/8 → 8/8, 대조 수순에서는 8/8 → 8/8입니다. 서로 다른 대국 8판이 아니라 **한 국면의 대칭 8종**입니다.
- **Pro / Long Pro**: 두 번째 수를 정할 때부터 흑의 세 번째 수에 대한 제한을 읽습니다. [전용 명령과 열 가지 규칙의 지원 범위](pro-opening.md), [두 엔진 간 개국 인계](pro-handoff.md). [통합판 재검증](../analysis/pro-opening-lab1.json)도 전용 패치만 적용한 결과와 일치했습니다. 두 변형에서 백의 가능한 두 번째 수를 모두 입력한 448건은 깊이 2에서 합법적이었고, 깊이 2~10의 응수 예측 18건도 금지 영역 밖이었습니다. 이 검사는 실전 승패가 아닙니다.
- **평가 속도**: [Mix9SVQ 변경만 적용한 실험](mix9-tile.md)에서 고정 깊이 탐색의 처리량이 4.85% 늘었습니다. 그 수치를 통합판 속도나 승률 변화로 해석하지 않습니다.
- **다중 스레드 수 선택**: [선택 함수](../Rapfi/search/ab/rootvote.h)는 깊이가 없거나 아직 점수가 없는 보고를 제외하고 후보별 가중치를 모두 합친 다음 비교합니다. 원본은 마지막에 읽은 보고가 강제 패배를 나타내면 앞선 일반 평가를 덮어쓸 수 있었습니다. 강제 승리가 있으면 가장 짧은 수순을, 다른 보고가 전부 강제 패배라면 가장 오래 버티는 수순을 선택합니다. 일반 평가가 실제로도 패배를 피한다는 보장은 없습니다. 같은 표를 먼저 받은 순서가 점수를 바꾸지 않도록 집계 후 깊이·평가 순으로 비교하며 완전 동점은 기존 순서를 유지합니다. 단일 스레드와 기록용 DB 우회는 유지했습니다.

## 검증 명령

[빌드 안내](reproduce.md)에 따라 원본과 통합판을 준비한 뒤 실행합니다. Lab 1에 이미 들어간 변경을 재검사할 때는 **수정 전** 소스에 해당 패치를 한 번만 적용합니다. Lab 1 이후의 별도 실험은 기준 소스가 다릅니다. [변형별 빌드 안내](variants.md)에서 대상과 적용 순서를 확인하세요.

```sh
python3 -B -m unittest discover -s tests -p 'test_*.py'
g++-14 -std=c++17 -Wall -Wextra -O2 tests/root_vote.cpp -o build/check-votes
build/check-votes
python3 -B tools/verify_renju_endpoint.py --base build/stock/pbrain-rapfi \
  --candidate build/candidate/pbrain-rapfi --config runtime/config.toml
python3 -B tools/check_pro.py --stock build/stock/pbrain-rapfi \
  --candidate build/candidate/pbrain-rapfi --runtime runtime --all-replies
```

수 선택 검사는 합성 사례 11개와 네 스레드의 보고 순서를 바꾼 24가지 조합입니다. 실제 대국에서 해당 조건이 얼마나 자주 발생하는지는 측정하지 않았습니다.

## 표준룰 개발 국면과 평가 국면의 구분

[개발용 네 국면](../openings/standard-development-v3.json)은 오직 원본에만 물어보고 순서대로 골랐습니다. 깊이 7과 10의 평가 절댓값이 100 이하, 13에서는 150 이하라는 기준은 깊은 수읽기에서 균형이 맞는다는 보장이 아닙니다. 6수와 12수 후보군에는 통과한 것이 없어 7·10·11·14수에서 하나씩 선택했습니다. [740개 국면에 대한 전체 기록](../analysis/standard-development-v3.json)은 아래와 같이 오프라인에서 검사합니다. 이 네 국면은 개발용이므로 20초 표준룰 본시험에서는 재사용하지 않습니다.

```sh
python3 -B tools/screen_standard.py --extend-six --fallback \
  --record analysis/standard-development-v3.json --split openings/standard-development-v3.json
```

기록의 수치까지 직접 다시 만들려면 동일 해시의 원본 실행 파일로 위 명령에 `--baseline build/stock/pbrain-rapfi --config-dir runtime`을 추가하고, 두 출력 경로를 새로 지정합니다. 실행 파일·가중치·빌드가 다르면 중단합니다.
