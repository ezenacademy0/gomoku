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

## 선택적으로 검증한 규칙별 실험

### 종반의 최선 수와 응답 시간

[사전 등록한 C1](tail-challenge.md)에서 22개 합성 판형으로 만든 24개 규칙별 문제를 검사했습니다. [실제 응답과 독립 심판 결과](../analysis/tail-challenge/c1/README.md)에서 **Lab 1과 Tail-1 모두 24개 전부 최적 결과와 거리가 일치**했습니다. Tail-1이 더 빨리 답한 문제는 19개였지만 최선 수의 질이 높아진 결과는 아닙니다. 실전 대국은 없습니다.

### Caro에서 끝점까지 고려한 연속 사

[Caro v2](caro-proof.md)는 `caro-root.patch` 위에 `caro-proof.patch`를 적용한 별도 엔진입니다. 실제 명령 `YXCAROPROOF`를 넣은 22개 중 4개 국면에서 5·5·7·9수 이내 강제승을 확인했습니다. 처음 설계한 두 문제에서 더 짧은 승착이 나와 수정했고 원형도 회귀 검사에 넣었습니다. 전체 탐색·기본 명령은 여전히 전용 Caro 엔진이 아니므로 원본 Rapfi 상대 규칙별 승률로 집계하지 않습니다.

### Swap2의 세 돌·다섯 돌 응답

[응답 실험 v1](swap2-reply.md)은 첫 제안에 순위를 매긴 예전 실험과 다릅니다. `INFO`로 실험을 켜도 일반 64개 국면에서 **한 번도 Lab 1과 다른 선택을 하지 않았습니다**. 따라서 변경된 수만 검토하는 추가 심층 평가는 실행하지 않았습니다. 채택하지 않습니다.

- 셋째 돌까지 놓인 48개에서 두 번째 자리가 흑을 택한 경우 17개, 백을 택한 경우 31개였습니다. 다섯째 돌까지 놓인 16개에서 첫 자리가 흑을 택한 경우 6개, 백을 택한 경우 10개였습니다. 실제 대국의 흑백 횟수가 아닙니다.
- 추가 경로 확인용 128개에서 6번 두 돌 제안을 검토했지만 모두 기각했습니다. 엔진이 스스로 제안한 두 돌을 상대에게 넘기는 실전 경로는 검증되지 않았습니다.
- [응답 기록](../analysis/swap2-reply-v1/receipt.jsonl) · [독립 집계](../analysis/swap2-reply-v1/tally.json) · [빌드 지문](../analysis/swap2-reply-v1/build.json)

### 일반 렌주의 사전 검사

[등록한 R1용 로드 확인 절차](renju-profile-probe.md)는 실제 대국 직전과 동일한 9스레드·설정으로 자산 접근을 검사하기 위한 도구입니다. 이전 1스레드 검사, 새 검사의 실행 여부, 10판의 성적은 구별합니다. 검사기 자체가 대국을 수행하거나 승패를 인증하지 않습니다.

### 세 번째 분리 검사

- [렌주 흑의 금수 재선택](../analysis/renju-fallback/README.md): 이미 지는 모서리 문제의 8방향에서 원본과 Lab 1 모두 2회 금수를 선택했습니다. 수정판에서는 0회였습니다. 합법 수 208개도 모두 패배로 이어집니다. [최초 검사기](../analysis/renju-fallback/prior.py.txt) · [최초 설계](../analysis/renju-fallback/prior.md.txt)
- [Caro v3 종반](caro-search-results.md): 빈칸 6개인 백 종반 두 국면에서 v2의 패착 대신 유일하게 비기는 수를 골랐습니다. 일반 Rapfi가 Caro를 직접 지원한다는 뜻이나 공식 경기 성적이 아닙니다.
- [Swap2 응답 v2](swap2-reply-v2-results.md): 신규 64개 중 색 선택이 달라진 4개를 원본으로 더 읽었을 때 세 경우는 개선, 하나는 악화였습니다. 두 돌 제안이 실제로 나온 경우는 별도 128개 중 한 번입니다.
- [완료 깊이 투표](commit-vote-results.md): 같은 탐색 안에서 표 집계에 쓸 시점을 바꾸자 64회 중 네 번 반환 수가 달라졌습니다. 어느 선택이 나은지는 미확인입니다.
- [FastThreat-1 강제승](fast-threat.md): 합성 48문제 × 2규칙에서 42건의 7수 이내 승리 증명을 재검산했습니다. 나머지 54건의 3수 이내 승리는 사후 검사입니다. [최초 설계](../analysis/fast-threat/prior.md.txt)
- [RC1 독립 국소 검사](../analysis/rc1-witness/README.md): 표준룰에서 필요한 쌍 78,048개 중 누락을 찾지 못했습니다. 전체 탐색 검증과는 다릅니다.
- [표준룰 D1 단축 진단](lab2-d1.md): 수정 전 개발판 단독 선별을 끝내고 [대국 전 해시](../analysis/lab2-d1/match-registration.md)를 보관했습니다.

[투표 변경의 여섯 수를 모두 확인](vote-losses-results.md)했습니다. 표준룰에서 흑 J10을 두면 백 G10 이후 209가지 첫 수비 모두 패배합니다. H12의 결과는 미확정입니다. [D1 별도 선별 검산](lab2-d1-audit.md)에서도 사전 고정한 네 국면과 일치했습니다. 이는 D1 대국 결과가 아닙니다.

## 네 번째 분리 검사

[사전 고정한 파일](../analysis/programs-before-window4.json)로 아래 세 후보를 **따로** 검사했습니다.
현재 대국 중인 엔진으로 바꾸거나 결과를 합치지 않았습니다.

- [Policy-M1](mix9-policy-memo-results.md): 같은 12국면에서 RC1의 정책 계산을 재사용할 때 1스레드 처리량이 깊이 17에서 2.48%, 깊이 18에서 1.74% 늘었습니다. 두 단계의 기준을 통과했으나 여러 스레드의 실전 기력은 별도입니다.
- [RootRescue-1SF](root-rescue.md): 깊이 17에 맞춰 멈춘 진단 8쌍 중 3쌍에서 패착을 바꿨지만, 일반 제한시간 24쌍에서는 모두 최종 착수가 같았습니다.
- [TwoFork-1](twofork-results.md): 정적으로 패배가 확인된 3,249개 후보를 재검산했습니다. 실엔진의 4,096노드 요청에서는 1쌍에서 J10 패착을 피했지만, 같은 국면의 500ms 검사 16쌍에서는 차이가 없었습니다.
- [Swap2 Reply v2 두 자리 단축 진단](swap2-reply-v2-pair-results.md): 1승 1무로 두 판 모두 백이었습니다. 새 정책이 기존 결정을 바꾼 적은 없어 개선에 의한 승리로 보지 않습니다.

[다음 합성 종반 검사 사전 등록](../analysis/tail2-prior.json): 실제 판세에 영향을 줄 수 없는 빈칸까지 매번 하나씩 따로 탐색하는 대신 남은 수를 정확히 보존하는 실험입니다. 사전 등록은 성공 기록이 아닙니다.
