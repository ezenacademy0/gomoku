# Lab 1 이후의 분리 실험

아래는 **Lab 1 바이너리에 들어 있지 않습니다.** [Lab 1 경기기록](lab1-matches.md)과 이 실험의 수치를 섞으면 안 됩니다. 동일 기준으로 새 후보를 시험하기 전까지 원본의 성능을 바꿨다고 간주하지 않습니다.

| 실험 | 관측 | 해석 |
|---|---|---|
| [역공을 놓친 사삼 판정](standard-counterfour.md) | 표준룰에서 특정 흑 후보를 원본이 6수 패배로 읽었지만 실제로는 7수 안에 이기는 수였습니다. [별도 수정](../patches/standard-counterfour.patch) 후 대칭 8개에서 모두 7수 승리로 읽었습니다. | 원본과 수정본 모두 더 빠른 승착을 골랐습니다. 이 사례에서 실제 최종 착수는 바뀌지 않았습니다. |
| [AVX-512 VNNI 경로](mix9-head4.md) | [두 번째 계산 최적화](../patches/mix9-head4-vnni.patch)와 첫 타일 최적화를 합쳐 원본과 비교했을 때 12개 혼합 국면에서 96쌍의 탐색 출력과 노드 수가 같았고 처리량이 7.29% 늘었습니다. | 첫 최적화 대비 두 번째 패치의 표준룰 한정 추가 이득은 뚜렷하지 않습니다. 기력이나 대국 속도의 일반적 배수로 해석할 수 없습니다. |
| [Swap2 최초 제안](swap2-offer.md) | 새 국면을 생성하는 정책은 탈락했습니다. 기존 9개 중 3개로 좁히는 외부 정책은 깊이 20에서 평가 절댓값 평균이 30에서 24로 작아졌습니다. | 색 교환 뒤의 예상 불리함을 대신 측정한 지표입니다. 이미 본 9개 국면을 더 깊게 읽었고, 실제 대국이나 새로운 국면 검증이 아닙니다. |

원본에서 한 가지 변경만 보는 실험은 [재현 안내](reproduce.md)의 기준 작업 트리를 복제하고 대상 패치만 한 번 적용합니다. Git 커밋 이전에 만든 시험 바이너리는 별도 코드나 새 릴리스가 아니라 문서화한 실험 기록입니다. 빌드와 측정의 해시, CPU 설정, 검사 방법을 각 문서에서 확인하세요.

## 통합 예고판을 별도로 재현하기

[Lab 2 예고판 패치](../patches/lab2-preview.patch)는 **Lab 1에만** 한 번 적용합니다. 위 사삼 판정과 VNNI 계산 변경 두 개를 합치고 식별 문자열을 바꾼 것입니다. Swap2 선택기나 추가 탐색 정책은 포함하지 않습니다. 개별 패치와 이 통합 패치를 동시에 적용하지 마세요.

```sh
git worktree add --detach ../rapfi-preview 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../rapfi-preview apply "$PWD/patches/lab2-preview.patch"
python3 -B tools/build_rapfi.py --source ../rapfi-preview --output build/lab2-preview --isa avx512vnni
python3 -B tools/verify_standard_counterfour.py --base build/stock/pbrain-rapfi \
 --candidate build/lab2-preview/pbrain-rapfi --config runtime/config.toml
python3 -B tools/verify_renju_endpoint.py --base build/stock/pbrain-rapfi \
 --candidate build/lab2-preview/pbrain-rapfi --config runtime/config.toml
python3 -B tools/check_pro.py --stock build/stock/pbrain-rapfi \
 --candidate build/lab2-preview/pbrain-rapfi --runtime runtime --all-replies
```

[빌드 명세](../analysis/build-lab2-preview.json)의 실행 파일을 위 도구로 확인했습니다. 표준룰 [역공 후보 평가](../analysis/standard-counterfour-results.json)와 렌주 [수비 후보 검사](../analysis/renju-endpoint-results.json)는 각각의 기존 JSON과 바이트가 같았고, [Pro·Long Pro 결과](../analysis/pro-opening-lab2-preview.json)는 Lab 1과 실행 파일 해시만 달랐습니다. 이 예고판은 **검사 전용**이며 Lab 1의 표준룰 A·B 및 배포판 진단 도중에 교체하지 않습니다.

## 추가로 분리한 두 실험

- [표준룰 5판째에서 놓친 I10](standard-quiet-threat.md): 즉시 위협처럼 보이지 않아도 다음 사삼 공격 수가 늘어나는 경우 초반 수읽기를 덜 줄이는 방식입니다. 원래 국면에서는 좋아졌지만 반사한 한 방향에서 원본이 고른 승착을 놓쳤습니다. 이 같은 대국으로 조정하고 평가한 결과이므로 기본 수읽기에 반영하지 않았습니다.
- [Swap2 엔진 내부의 9개 제안 재정렬](swap2-native.md): Lab 1 선택 패치로, 새 국면을 만들거나 9개 중 6개를 빼는 방식과 다릅니다. 9개 모두 남기고 선택 확률만 바꿔, 깊이 22에서 예상 불리함의 대용 지표가 25.56에서 21.11로 낮아졌습니다. 같은 아홉 국면에서 측정한 결과이며 실전 승패가 아닙니다.

## 종반 완전 탐색

[Tail-1](tail-oracle.md)은 남은 칸이 14개 이하일 때만 시도하는 별도 패치입니다. 개발 무승부 6판에서 뽑은 종반의 응답은 빨라졌지만, 모든 합법 수가 무승부인 국면이었습니다. 승률의 근거가 아닙니다.

## 느린 강제승과 수비 질의

[Cert-1과 Shield](standard-proof.md)는 표준룰에서 즉시 사를 만들지 않는 공격도 상대의 모든 방어에 대해 확인합니다. 한 개발 국면에서 3초 제한으로 승착을 찾은 방향은 4/8에서 8/8로 늘었습니다. 짧은 제한에서는 한 방향이 퇴행했고, 추가 수비 검사로 실제로 선택을 바꾼 경우는 없었습니다. 두 패치는 서로 겹치므로 각각 새 Lab 1 작업 트리를 사용합니다.

## Caro 착수와 형세 판정

[C++ 착수 검사](caro-root.md)에서 즉승·방어·3수 위협을 확인합니다. 양끝이 상대에게 막힌 오목을 잘못 승리로 간주한 함정 등을 고쳤지만 깊은 탐색은 여전히 표준룰입니다. [별도 외부 판정 대조](caro-adapter.md)는 같은 원본 두 개에 서로 다른 정책을 붙인 진단으로, 개량판의 원본 상대 승률이 아닙니다.
