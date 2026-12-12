# Swap2 제안 선택기: 원본 9가지 개국을 모두 남기는 실험

**[Lab 1](https://github.com/ezenacademy0/gomoku/commit/4822c4812faaa5c6cfda48d677b050ef4db592d5)에 따로 적용하는 [선택 패치](../patches/swap2-ranked.patch)입니다.** 일반 빌드와 기본 설정에서는 켜지지 않습니다. 15×15 표준룰의 첫 세 돌 제안만 바꿉니다. 후속 색 선택이나 일반 탐색을 다른 엔진에 넘기지 않습니다.

## 먼저 확인한 결과

[프로토콜 검사](../analysis/swap2-native.json)에서 실제 개량판의 `SWAP2BOARD`가 (8,5) (5,8) (6,7)을 제안했습니다. 수정하지 않은 Rapfi가 `SWAP`으로 흑을 가져가고 개량판이 백 (5,9)를 뒀습니다. 교환으로 최종 색이 바뀌므로 선제안자가 흑이라는 보장은 없습니다.

[더 깊은 판정 기록](../analysis/swap2-native-grade.jsonl)에서 아래 지표는 개선됐습니다. **측정한 대국은 0판이며 승률이나 Elo가 아닙니다.**

| 같은 9개 제안을 수정 전 Rapfi로 다시 읽은 깊이 | 원본 균등 추출 | 가중 추출 |
|---|---:|---:|
| 22 (주 지표) | 25.56 | 21.11 |
| 21 (보조 지표) | 31.89 | 28.73 |

상대는 세 돌을 보고 어느 쪽 색이든 가져갈 수 있습니다. 백이 둘 차례의 평가값을 v라 할 때, 상대가 흑과 백 중 유리한 쪽을 고르면 제안자의 추정 불리함은 |v|입니다. 표는 이 수치의 기댓값으로, 낮을수록 색 선택에 덜 취약한 것으로 봅니다. 깊이 22에서 약 17.4% 낮아졌습니다. 전체 추출 확률로 계산했으며 특정 시드에서 나온 한 제안을 원본 평균과 비교한 것이 아닙니다.

[원본의 9가지 개국](https://github.com/dotb1ue/rapfi/blob/1387d11312190ec66665d361ff07a7c70221b78a/Rapfi/search/opening.cpp)은 개발 중 이미 깊이 20까지 본 국면입니다. 깊이 21·22의 판정값은 이번 검증에서 새로 구했지만 **새 국면이나 독립된 신경망**이 아닙니다. 이 대용 지표는 상대가 두 돌을 더 제안하는 선택이나 최종 대국의 가치를 계산하지 않습니다. 실전 우위는 검증하지 않았습니다.

## 동작과 한계

- 무작위 위치를 새로 만드는 앞선 실험은 깊이 18의 평균 |v|가 20.78에서 21.33으로 악화됐습니다. 원본 후보 중 3개만 남기면 다양성이 줄어듭니다. 이 패치는 그 대신 기존 9개를 **모두** 남깁니다.
- `SWAP2BOARD`의 빈 국면에서 엔진 자신의 알파베타 탐색으로 9개를 평가합니다. 후보마다 캐시를 비우고, 주 탐색 스레드의 마지막 네 완성 깊이에서 나온 평가값 제곱의 합이 작은 순서대로 9, 8, …, 1장의 추첨권을 줍니다. 동점은 원본 순서를 따릅니다. 가장 낮은 순위도 선택 확률이 1/45입니다. 평가값이나 선호 개국 번호를 하드코딩하지 않았습니다.
- 20초 설정의 제안 검색 깊이는 최대 14입니다. 9회에 각각 20초를 부여하지 않고 **명령 하나의 남은 시간을 공유**하며 100ms를 남깁니다. 잔여 예산이 아니라 최초 보호 예산이 3초 미만이면 최대 깊이 10, 700ms 미만이면 최대 깊이 7입니다. 더 낮은 사용자 깊이 제한도 지킵니다. 시간 제한이 없으면 깊이로 멈춥니다.
- 9개를 다 평가하지 못하면 부분 순위를 버리고 기존처럼 9개 중 균등하게 뽑으며 `MESSAGE SWAP2_PICK uniform`을 알립니다. 모든 환경에서 응답 시한을 보장하는 별도 심판은 아닙니다. 실제 대국에서는 외부 시계와 오류 검사도 필요합니다.
- 세 돌 또는 다섯 돌을 받은 경우 기존 색 판단을 사용합니다. 선호도에 따라 흑을 선택해 `SWAP`을 답하거나 백 착수를 응답합니다. 이번 패치가 두 돌 추가 제안 전략을 새로 고르는 것은 아닙니다.

## 사용법

엔진에 `START 15`를 전송한 후 `OK`를 기다리고 다음처럼 보냅니다. `INFO rule 1`은 정확히 5목입니다. `INFO rule 6`은 자유룰 Swap2이므로 이 패치를 켠 채 사용하면 오류가 납니다.

```text
INFO rule 1
INFO thread_num 1
INFO hash_size 16384
INFO strength 100
INFO pondering 0
INFO timeout_match 0
INFO timeout_turn 20000
INFO show_detail 2
INFO swap2_policy 1
INFO swap2_seed 42
SWAP2BOARD
DONE
```

- `INFO swap2_policy 0`으로 끄면 기존 동작입니다. `INFO swap2_seed`는 재현용 선택 사항입니다. 음수는 시드 고정을 취소합니다. 고정 시드의 난수열은 추첨마다 진행합니다. 다시 같은 시드를 보내면 처음부터 시작합니다. 실제 여러 판에서 같은 시드를 매번 재설정해 한 개국만 반복하지 마세요.
- `INFO show_detail 2`는 각 후보의 `SWAP2_RISK`와 최종 `SWAP2_PICK`을 보여줍니다. 위치 번호는 0부터 셉니다. 후보마다 메시지가 나오지만 최종 응답은 B/W/B 좌표 한 줄입니다.
- 개량판이 세 돌 또는 다섯 돌을 받으면 `SWAP2BOARD`와 `DONE` 사이에 시간 순서대로 한 줄에 한 돌을 보냅니다. `x,y` 형식과 Rapfi의 교대 태그 `x,y,1` / `x,y,2` 형식을 모두 허용하지만 섞으면 거부합니다. 원본에 보낼 때는 교대 태그 형식을 사용합니다.
- 최대 강도 알파베타, 착수별 시간, 시작 깊이 2 및 최대 깊이 5 이상을 전제로 합니다. 별도 전체 대국 시간, 노드 제한, DB, 금지점 마스크, 상대 시간 탐색, 수마다 설정 재로딩은 거부합니다.

## 검증 범위

- GCC 14.2 AVX512-VNNI, 1스레드, 해시 16 MiB, 동일 표준룰 NNUE. 실제 시드 42의 깊이 14 제안은 두 번에 각각 **1.255초, 1.059초**가 걸렸습니다. 둘 다 같은 제안과 9개 위험값을 반환했습니다. 명령 송신부터 유휴 확인까지이며 최초 프로세스 시작은 포함하지 않습니다.
- 깊이 5에서 45개 추첨권을 실제 명령으로 하나씩 검사했습니다. 9개가 모두 나왔고 횟수도 9~1회로 일치했습니다. 이는 해당 구현을 검사하기 위한 시드이지 실전 확률 추정용 표본이 아닙니다.
- 모든 원본 제안에 대해 깊이 6에서 실제 색 결정을 확인했습니다. 세 돌 입력에서는 교환 5건·백 착수 4건, 다섯 돌 입력에서는 교환 2건·백 착수 7건이었습니다. 추가 두 돌은 검사 도구가 원본에 `YXBALANCETWO 0`을 요청해 엔진이 직접 정하도록 했습니다. **검사 도구가 분기를 요청한 것**이지 원본이 자발적으로 이 분기를 고른 것은 아닙니다. 각 경우 상대편의 다음 일반 착수까지 확인했습니다.
- 잘못된 태그, 중복 돌, 잘못된 규칙·설정 등 12건이 오류로 거부됐습니다. 50ms 입력에서는 평가 전, 실제 `STOP`에서는 한 후보 평가 후 균등 추출로 전환했습니다. 패치를 끈 상태에서 각 원본 개국의 깊이 2~14 평가값과 최종 백 착수는 Lab 1과 같았습니다. 모든 국면에서의 동등성을 입증한 것은 아닙니다.

## 재현

[빌드 도구와 runtime 준비](reproduce.md) 후 저장소 최상위에서 실행합니다. `build/stock`은 수정 전 개발판입니다. 이 실험은 정식 250615, 다른 패치와 통합된 새로운 빌드, 다른 대국 자료를 사용하지 않았습니다.

```sh
python3 -B -m unittest discover -s tests -p 'test_swap2_native.py' -v
git worktree add --detach ../swap2-lab1 4822c4812faaa5c6cfda48d677b050ef4db592d5
git worktree add --detach ../swap2-native 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../swap2-native apply "$PWD/patches/swap2-ranked.patch"
python3 -B tools/build_rapfi.py --source ../swap2-lab1 --output build/swap2-base --isa avx512vnni
python3 -B tools/build_rapfi.py --source ../swap2-native --output build/swap2-on --isa avx512vnni
python3 -B tools/grade_swap2_native.py --stock build/stock/pbrain-rapfi \
    --runtime runtime --output fresh-grade.jsonl
python3 -B tools/check_swap2_native.py --lab build/swap2-base/pbrain-rapfi \
    --candidate build/swap2-on/pbrain-rapfi --stock build/stock/pbrain-rapfi \
    --runtime runtime --grade fresh-grade.jsonl --output fresh-check.json
```

[기록한 빌드 명세](../analysis/build-swap2-ranked.json)와 동일한 환경이 아니라면 평가값·시간·추첨 결과가 다를 수 있습니다. AVX512-VNNI와 BMI2가 지원되는 CPU에서만 예시 옵션을 사용하고, 원본도 동일 옵션으로 빌드하세요. 45개 추첨권의 시드 검증은 GCC 14 libstdc++의 균등 정수 구현을 전제로 합니다. 첫 명령은 동봉 자료를 오프라인으로 검사합니다. 실제 엔진을 실행하는 마지막 두 명령은 기존 출력 파일을 덮어쓰지 않습니다.

## 후속 실전 진단

위 국면 등급 검사와 별개로 [빈 판 진단](empty-diagnostics.md)에서 첫 제안 좌석을 바꾸어 두 판을 뒀습니다. 순위 가중 제안은 첫 판에서 실제 사용됐고 두 판 모두 졌습니다. 20초 본 비교도, 같은 국면의 흑백 반전도 아니며, 기본 설정을 바꾸지 않았습니다.
