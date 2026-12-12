# Pro / Long Pro 개국 탐색과 규칙별 지원 범위

**정확성 검사이며 승률 시험이 아닙니다.** 개발판 Rapfi에서 평범한 표준룰로 두 번째 수를 읽으면, 실제 Pro 개국에서는 허용되지 않는 중앙 응수를 전제로 착수를 정할 수 있습니다. 세 번째 수를 둘 때만 바둑판 중앙을 막아도, 이미 백이 그 응수를 예상하고 두었다는 문제는 남습니다.

## 무엇을 바꿨나

[개발판 1387d113](https://github.com/dotb1ue/rapfi/tree/1387d11312190ec66665d361ff07a7c70221b78a) 전용 [패치](../patches/pro-opening.patch)입니다. 기존 명령과 신경망 가중치를 바꾸지 않고 알파베타 탐색용 명령 두 개를 더했습니다.

- 15×15, 좌표는 0부터 셉니다. 첫 수(흑 B1)는 (7,7), 두 번째 수(백 W2)는 나머지 빈칸 중 하나입니다. 세 번째 수(흑 B3)는 Pro에서 중앙 5×5 **밖**, Long Pro에서 중앙 7×7 **밖**이어야 합니다. 이후는 정확히 5개가 이어져야 이기는 표준룰입니다.
- `YXPRO`와 `YXLONGPRO`는 **한 번의 판단에만** 적용합니다. W2를 고를 때 가상의 B3에도 제한을 적용하며, 실제 B3를 고를 때도 같은 제약을 씁니다. 근처 후보만으로 좁히기 전에 허용 영역 전체를 생성합니다. 이후 대칭 제거와 일반적인 탐색 가지치기는 남습니다. 모든 응수를 끝까지 읽었다는 뜻은 아닙니다.
- B3 이전까지 표준·Pro·Long Pro의 탐색 캐시 키를 분리하고, 캐시에서 가져온 B3도 검사합니다. W2를 읽을 때 일반 표준룰의 정적 평가만 보고 B3의 합법적 응수 전체를 건너뛰는 조기 가지치기를 억제합니다. B3를 둔 뒤에는 표준룰과 같은 키를 쓸 수 있습니다. 별도 Pro 신경망을 학습한 것은 아닙니다.
- 잘못된 첫 수나 단계, 패스, 다른 규칙, 루트 금지점, 데이터베이스, 상대 시간 중 탐색, 매 수 설정 재로딩, 비알파베타 탐색은 거부합니다. 오류가 나면 일반 착수로 대체하지 마세요. 외부 심판이 착수와 시계를 별도로 검증해야 합니다.

## 실행 예시

각 엔진에 `START 15`를 보내고 `OK` 확인 뒤 설정합니다. 아래는 백이 Long Pro W2를 고르는 예입니다. `YXBOARD`의 입력은 시간 순서대로 `x,y,1`(자기 돌), `x,y,2`(상대 돌)입니다. `DONE`은 국면 입력만 마치며 마지막 명령이 탐색을 시작합니다.

```text
INFO rule 1
INFO strength 100
INFO thread_num 1
INFO pondering 0
INFO timeout_match 0
INFO timeout_turn 20000
YXBOARD
7,7,2
DONE
YXLONGPRO
```

흑은 첫 수에 일반 `BEGIN`으로 중앙을 둡니다. 예를 들어 실제 백 응답이 (7,6)이면 흑의 세 번째 수 요청은 다음과 같습니다.

```text
YXBOARD
7,7,1
7,6,2
DONE
YXLONGPRO
```

Pro는 두 요청 모두 마지막 줄만 `YXPRO`로 바꿉니다. 매번 실제 `x,y` 응답을 기다리고, W4부터 일반 `BOARD` 또는 동기화한 `TURN`을 사용합니다. 이 예시에서 20초는 엔진에 전달하는 제한일 뿐, 통신까지 포함한 대국 시간 준수를 검증한 것이 아닙니다.

## 재현 및 관측

다른 후보 변경의 영향을 배제하기 위해 [원본 빌드와 runtime 준비](reproduce.md)를 마친 다음 원본에 **개국 패치만 한 번** 적용한 별도 작업 트리를 사용합니다. 통합된 엔진 위에 패치를 다시 적용하지 마세요. 저장소 최상위에서:

```sh
git worktree add --detach ../rapfi-pro-only 8169a47ff88d04ab969d128e21bc51c7ed7c5ee4
git -C ../rapfi-pro-only apply "$PWD/patches/pro-opening.patch"
python3 -B tools/build_rapfi.py --source ../rapfi-pro-only --output build/pro-only
python3 -B tools/check_pro.py --stock build/stock/pbrain-rapfi \
  --candidate build/pro-only/pbrain-rapfi --runtime runtime --all-replies > probe.json
python3 -B -m unittest discover -s tests -p 'test_pro_opening.py' -v
```

두 바이너리의 ISA와 빌드 옵션을 일치시키세요. [기록한 검사](../analysis/pro-opening-probe.json)는 GCC 14, AVX512-VNNI, 개발판용 동일 가중치, 강도 100, 1스레드, 깊이 제한을 썼습니다. 오프라인 단위 테스트는 동봉한 기록을, 위 실시간 명령은 새로 실행한 엔진 출력을 검사합니다.

| 관측 대상 | 결과 |
|---|---|
| 중앙 B1 뒤 표준룰 | 원본과 패치를 끈 후보의 최종 W2는 모두 (6,5). 깊이 2~10에서 출력한 예상 B3 아홉 개도 같았고 전부 중앙 5×5 안이었습니다. **표준룰에서는 합법**입니다. |
| 같은 후보 프로세스에서 Pro → Long Pro | W2는 차례로 (4,3), (4,4). 각 깊이 2~10에서 예상 B3가 모두 해당 금지 영역 밖이었습니다. 일반 명령으로 돌아가면 중앙 응수가 다시 나왔습니다. |
| 가능한 W2 전수 입력 | `INFO caution_factor 0`으로 기본 후보 범위를 좁혀도 깊이 2에서 Pro 224개, Long Pro 224개 모두 합법적인 B3를 돌려줬습니다. |
| 거부 사례 | 빈 판, 비중앙 B1, B3 이후, 자유룰, 루트 금지점, 상대 시간 탐색, 패스 포함 등 7건 모두 명시적 오류. |

이는 기록한 빌드 및 호출 순서에서 관측한 착수입니다. 개국 전용 기능을 끄면 항상 모든 국면의 선택이 같다는 증명이나, 실전 승률이 올랐다는 증명이 아닙니다. 이 검사로 집계하는 대국은 **0판**입니다.

## 열 가지 요청 항목과 원본의 경계

원본의 [규칙 정의](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/core/types.h), [통신 명령](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/command/gomocup.cpp), [개국 선택](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/search/opening.cpp)에 근거합니다. 아래는 원본과 **이 패치만** 비교한 것으로 대국기·심판 지원이나 승패 기록이 아닙니다. 알 수 없는 `INFO rule` 번호는 원본에서 오류 후 자유룰로 돌아가므로 그 대국을 유효하게 채점하면 안 됩니다.

| 항목 | 원본 지원과 추가로 필요한 것 |
|---|---|
| Taraguchi-10 | 전용 모드 없음. 순차 영역 제한, 교환 기회와 10개 제안 분기까지 의사결정이 필요합니다. |
| Swap2 | 원본 `SWAP2BOARD` 지원. 정확히 5목 기준은 `INFO rule 1`과 조합합니다. 6은 자유룰입니다. 원본은 빈 판에서 세 돌을 제시하고 3·5수에서 색 교환 또는 착수를 선택합니다. 두 돌 추가 제안을 고르는 정책은 확인되지 않습니다. 심판은 최초 좌석과 최종 색을 구분해야 합니다. |
| Soosõrv-8 | 전용 모드 없음. 넷째 수와 함께 1~8개 제안 수 선언, 재교환 및 선택이 필요합니다. |
| Yamaguchi | 전용 모드 없음. 첫 세 수와 함께 제안 수를 정하고 대칭 중복 없는 다섯째 수 후보를 제시·선택해야 합니다. |
| RIF Opening Rule | 전용 모드 없음. 26가지 기본형, 색 선택, 4수, 두 가지 5수 후보와 선택, 6수가 필요합니다. |
| 렌주 | 원본 `INFO rule 4` 지원. 위 네 협상 개국 절차와 일반 렌주 착수는 다릅니다. 흑 금수 심판이 필요합니다. |
| 표준 고모쿠 | 원본 `INFO rule 1`, 정확히 5목. |
| 자유 고모쿠 | 원본 `INFO rule 0`, 5목 이상. |
| Caro / Gomoku+ | 전용 모드 없음. 양끝이 상대 돌에 막힌 5목 처리 등 채택할 변형을 엔진과 심판 양쪽에 구현해야 합니다. 표준룰로 대체하지 않습니다. |
| Pro / Long Pro | 원본 전용 모드 없음. 이 패치는 후보의 W2·B3를 지원합니다. 원본에 별도 제한 어댑터를 붙인 경기는 상대를 그 이름으로 밝혀야 하며, 두 변형 점수를 합치지 않습니다. |

이전 프로젝트에서 사용한 [협상 개국 검토](https://github.com/ezenacademy0/gomoku/blob/e3cf1717468b72a99ce85290bdc7e3906014d6c8/docs/renju-offer-support.md) 및 [Pro 대국 어댑터](https://github.com/ezenacademy0/gomoku/blob/e3cf1717468b72a99ce85290bdc7e3906014d6c8/docs/pro-game-v2.md)는 개발 참고자료입니다. 그때의 250615 릴리스 실험이나 다른 엔진의 승패를 여기로 옮기지 않습니다.
