# 빈 판에서 시작하는 Pro·Long Pro·Swap2 비교

아래에 **사전 조건과 진단 결과**를 함께 남깁니다. 승률 시험이 아닙니다. [세 명세](../analysis/empty-registration.json)를 미리 고정했습니다. 각 변형을 독립적으로 두 판만 두고 합산하지 않습니다. 두 엔진 모두 개발판 계열 0.44.01, 15×15, 정확히 5목, 동일한 설정·모델, 강도 100, 2스레드, 해시 128 MiB, 내부 350ms, 통신 포함 **한 결정에 최대 500ms**입니다. 시간 제한을 20초로 바꾸거나 같은 첫 수를 반복해도 이 도구는 정식 기준을 통과했다고 판정하지 않습니다.

| 변형 | 후보 | 상대·좌석 |
|---|---|---|
| Pro | [Lab 1](lab1.md)의 `YXPRO` | 수정 전 표준룰 + 외부 B3 제한, 흑백 교대 |
| Long Pro | Lab 1의 `YXLONGPRO` | 수정 전 표준룰 + 외부 B3 제한, 흑백 교대 |
| Swap2 | [Lab 1 + 제안 패치](swap2-native.md), 정책 켜기 | 수정 전 엔진의 `SWAP2BOARD`, 첫 제안자 교대 |

## 실제 단축 결과

[사전 등록](https://github.com/ezenacademy0/gomoku/commit/0d4c4b83)한 뒤 세 비교를 한 차례씩 실행했습니다. [사후 해시와 검사 기록](../analysis/empty-results.json) · [오프라인 검증표](scorecard.md). 실행 중 다른 검사는 별도 CPU에서 진행했으며 이 대국은 7·8번에 고정했습니다.

| 비교 | 첫 판: 후보 색·결과 | 둘째 판: 후보 색·결과 | 최장 응답 | 무효 |
|---|---|---|---:|---:|
| [Pro](../benchmarks/lab1-pro-500-2t) | 흑, 73수 승 | 백, 79수 패 | 326.546ms | 0 |
| [Long Pro](../benchmarks/lab1-long-pro-500-2t) | 흑, 55수 승 | 백, 43수 패 | 327.757ms | 0 |
| [Swap2](../benchmarks/lab1-ranked-swap2-500-2t) | 백, 95수 패 | 흑, 118수 패 | 332.018ms | 0 |

- Pro에서는 두 판의 첫 세 돌이 같았지만 Long Pro에서는 달랐습니다. 두 비교 모두 흑이 이겼습니다. 두 판씩만으로 개선이 입증되지는 않습니다.
- Swap2에서는 첫 판의 후보가 실제로 순위 가중 제안을 사용했고, 둘째 판은 원본이 다른 세 돌을 제안했습니다. 두 판 모두 상대 좌석이 색을 바꿨습니다. 최종 흑백은 한 번씩이지만 **똑같은 국면의 흑백 반전은 아닙니다**. 이 두 판으로 제안 정책의 독립 효과를 추정하지 않습니다.
- [Pro 재생](../analysis/lab1-pro-500-2t-audit.json) · [Long Pro 재생](../analysis/lab1-long-pro-500-2t-audit.json) · [Swap2 재생](../analysis/lab1-ranked-swap2-500-2t-audit.json). 별도 설정 확인: [Pro](../analysis/lab1-pro-500-2t-assets.json), [Long Pro](../analysis/lab1-long-pro-500-2t-assets.json), [Swap2](../analysis/lab1-ranked-swap2-500-2t-assets.json).

## 누가 수를 결정하는가

- **Pro**: 양쪽 흑의 중앙 B1은 실제 `BEGIN`입니다. Lab 1은 W2를 읽는 중에도 B3 제한을 적용합니다. 수정 전 Rapfi는 W2를 일반 표준룰로 고르며, 실제 B3 직전에만 후보 범위를 전체 판으로 바꾸고 중앙 5×5를 `YXBLOCK`으로 제외합니다. **Long Pro**는 중앙 7×7을 제외합니다. 원본의 B3 뒤에는 마스크와 후보 범위를 지우고 기본 `square3_line4`로 복귀합니다. 이 과정에서 원본이 캐시를 지울 수 있어 순수 탐색 변경의 효과만 재는 실험은 아닙니다. [개국 조건 설명](pro-opening.md).
- **Swap2**: 첫 좌석이 빈 판에서 흑·백·흑 세 돌을 제시합니다. 두 번째 좌석이 `SWAP`이면 흑을 가져가고, 한 점을 두면 백 W4를 둔 것입니다. 백 W4와 흑 B5 두 점을 추가 제안하면 처음 좌석이 흑을 가져가거나 백 W6을 둡니다. 이 도구는 네 경로를 검증하지만 원본이 스스로 두 점 제안을 선택한다는 보장은 없습니다. 양쪽 캐시와 개국 설정을 초기화하고, 새 소유권과 전체 수순으로 각자 첫 일반 수를 요청한 뒤 `TURN`으로 계속합니다.
- 최초 제안은 한 번의 결정입니다. 후보의 아홉 국면 순위 계산도 모두 그 시간에 포함합니다. 후보가 마치지 못해 균등 추출로 전환하면 그대로 기록하고 다시 뽑지 않습니다. 첫 좌석을 번갈아도 **실제 흑백 횟수는 달라질 수 있습니다**. 이때도 재경기나 색 강제 변경을 하지 않습니다.

## 재현

Linux·Python 3.11 이상에서 [기준 빌드와 설정](reproduce.md)을 준비합니다. 해시까지 고정하므로 다른 컴파일 조건·빌드를 몰래 섞을 수 없습니다. 아래에서 `$RUN`은 아직 존재하지 않는 새 폴더이고, 부모 폴더는 있어야 합니다. CPU 번호는 이 진단에 사용한 예시입니다.

```sh
# 아래 두 변수만 함께 바꾸면 Long Pro 또는 Swap2를 사용할 수 있습니다.
VARIANT=pro
CANDIDATE=build/candidate/pbrain-rapfi
# VARIANT=long-pro; CANDIDATE=build/candidate/pbrain-rapfi
# VARIANT=swap2; CANDIDATE=build/swap2-on/pbrain-rapfi
RUN="fresh-$VARIANT"
RUNNER=tools/rapfi_pro_match.py
if [ "$VARIANT" = swap2 ]; then RUNNER=tools/rapfi_swap2_match.py; fi

set -- --baseline build/stock/pbrain-rapfi --candidate "$CANDIDATE" --config-dir runtime
series() {
  taskset -c 7,8 python3 -B "$RUNNER" --baseline build/stock/pbrain-rapfi \
    --candidate "$CANDIDATE" --config-dir runtime --variant "$VARIANT" --pairs 1 \
    --threads 2 --hash-kib 131072 --turn-ms 500 --margin-ms 150 --output "$RUN" "$@"
}
series --prepare-only
# 위에서 받은 manifest_sha256을 따로 기록하고 PRE에 넣습니다.
taskset -c 7,8 python3 -B tools/probe_empty_assets.py "$@" --run "$RUN" \
  --manifest-sha256 "$PRE" --output "$RUN-assets.json"
series --manifest-sha256 "$PRE"
# 방금 출력한 summary_sha256을 따로 기록하고 POST에 넣습니다.
python3 -B tools/verify_empty_match.py "$RUN" --manifest-sha256 "$PRE" \
  --summary-sha256 "$POST" --code tools --assets runtime \
  --baseline build/stock/pbrain-rapfi --candidate "$CANDIDATE"
```

재실행 시 매니페스트의 생성 시각과 난수가 달라지므로 새로 받은 해시를 사용합니다. 전용 초기화 검사는 실제 설정·평가 파일의 해시와 접근, 엔진이 선택한 네트워크 및 흑백 평가 출력을 별도 프로세스에서 기록합니다. 대국 착수나 과거 프로세스 실행의 공증은 아닙니다.

상대가 불법 수를 내거나 시간·프로토콜 오류가 나도 후보 승리로 올리지 않습니다. 무효 판은 격리하고 그 진단을 중단합니다. 이미 온전하게 끝난 판의 경계에서만 이어서 실행할 수 있습니다. `.lock`과 기보 원본까지 보존하세요.

오프라인 재검사만 할 때는 마지막 검증 명령에서 `--assets`, `--baseline`, `--candidate`를 생략합니다. [검증기](../tools/verify_empty_match.py)는 실행기의 코드를 불러오지 않고 교환·실제 흑백·개국 제한·수순·시계·종국·요약을 다시 계산합니다. 일관성을 검증할 뿐 난수의 공정성이나 실행 사실 자체를 인증하지 않습니다. 합성 검사는 실제 엔진 실행 없이 진행합니다.

```sh
python3 -B -m unittest discover -s tests -p 'test_rapfi_pro_match.py'
python3 -B -m unittest discover -s tests -p 'test_rapfi_swap2_match.py'
python3 -B -m unittest discover -s tests -p 'test_probe_empty_assets.py'
```
