# 규칙별 실전 성적표

**공식 목표를 통과한 규칙: 0개.** 저장소 루트에서 `python3 -B tools/verify_scorecard.py`로 아래 실전 기록을 [엔진·네트워크 없이 다시 검사](offline-scorecard.md)할 수 있습니다. 목표는 최신 Rapfi의 최고 설정, 착수당 20초, 규칙마다 후보 흑 5·백 5, 10판 중 9승 이상입니다. 진단 대국, 중단된 판, 모의 심판 테스트 및 서로 다른 실행 파일의 승패를 섞지 않습니다. 표에는 규칙별로 검증한 서로 다른 후보와 제한시간을 구분했습니다. “없음”은 0승 0패 또는 패배가 아니라 **해당 조건의 완료 기록이 없다**는 뜻입니다.

| 요청 규칙 | 현재 후보·상대 지원 범위 | 검증한 성적 |
|---|---|---|
| Taraguchi-10 | [후보끼리 교환·착수·6수까지 진행](taraguchi-actors.md). 10개 제안 분기는 별도 4수 시작 위치에서 검증. 공식 Rapfi에 해당 개국 모드 없음 | 완료 성적 없음 |
| Swap2 | 양쪽 엔진이 제안과 색을 실제 선택. 표준 정확히 5목, 공식 Rapfi 방언 지원 | [150ms 진단](../benchmarks/swap2-diagnostic.json) 후보 2패, 최종 색 모두 백. 20초 성적 없음 |
| Soosõrv-8 | [후보끼리 제안 수·재교환 여부·6수까지 선택](../analysis/renju-declarations/README.md). 공식 Rapfi의 해당 개국 의사결정 미지원 | 완료 성적 없음 |
| Yamaguchi | [후보끼리 첫 3수·제안 수를 정하고 실제 6수까지 선택](../analysis/renju-declarations/README.md). 공식 Rapfi의 해당 개국 의사결정 미지원 | 완료 성적 없음 |
| RIF Opening Rule | [별도 정책으로 Classic RIF 개국을 협상](../analysis/rif-external/README.md)한 뒤 일반 렌주 엔진에 인계해 [종국까지 대국](../analysis/rif-full/README.md). 공식 Rapfi 자체에는 이 개국 모드가 없음 | **공식 조건 완료 없음.** 별도 500ms 어댑터 진단: 두 판 모두 후보가 최종 백, 25수·29수 패. 흑백 5판이나 정식 성적이 아님 |
| 렌주 | 엔진·독립 금수 판정·상대 NNUE 로딩/착수 확인. [일반 착수 단계의 렌주 전용 강제승 증명](../analysis/renju_proof.md). 별도 협상 개국은 포함하지 않음 | [500ms 일반 착수 진단](../benchmarks/ordinary-renju-29a5e9a2-500ms/receipt.json) 후보 흑 50수 패·백 31수 패. 두 판 모두 정확한 5목으로 종료. 20초 완료 성적 없음 |
| 표준 고모쿠 | 양쪽 엔진·독립 정확히 5목 심판·시계·기보 재생 | [초기 후보 20초](../benchmarks/standard-20s-interrupted.md) 흑 4패·백 4패, 9번째 중단, 10번째 미실시. [새 후보 500ms](../benchmarks/standard-deep-v3-500ms-status.json) 2패, 3번째 미완료, 4번째 미실시. [출고 후보 2.5초 진단](../benchmarks/standard-deep-08b0e60f-2500ms/README.md): 1국은 후보 흑의 한 수만 접수한 뒤 상대 응답 접수 기한에서 중단(승패 없음), 2국 미시작. [별도 2.3초 지시/3초 전체 진단](../benchmarks/standard-deep-08b0e60f-margin-3000-2300/README.md)은 1국의 엔진 설정 단계에서 중단되어 실제 착수 0수, 2국 미시작 |
| 자유 고모쿠 | 양쪽 엔진·독립 5목 이상 심판·시계·기보 재생 | 500ms 흑백 한 판씩, [초기 후보](../benchmarks/freestyle-smoke-500ms.jsonl) 2패, [별도 개정 후보](../benchmarks/freestyle-search-v2-500ms.jsonl) 2패. 20초 완료 성적 없음 |
| Caro / Gomoku+ | 후보는 Gomocup 표준 Caro(정확한 5, 양끝 상대 돌이면 무효). [두 위협을 동시에 막는 바깥 끝 수를 검증](caro-endcap.md). 공식 Rapfi의 해당 규칙 모드 없음. 다른 동명 변형과 구분 | 완료 성적 없음 |
| Pro / Long Pro | [전용 심판](pro-match.md)이 합법 착수만 허용하고 두 엔진이 실제 첫 세 수를 선택. 두 개국은 별도로 평가 | [500ms 첫 시도](../benchmarks/pro-longpro-29a5e9a2-500ms/receipt.json): Pro 흑 대국에서 3수 후 상대 프로토콜 오류로 중단. 해당 시도는 승패 없이 닫음. [새 프로토콜의 별도 대국](pro-game-v2.md): Pro 흑 26수 패·백 25수 패, Long Pro 흑 28수 패·백 51수 패. 양쪽 탐색 지시 최대 420ms/전체 500ms. 20초 성적 없음 |

**상대 엔진의 한계:** 독립 심판이 개국 수순을 받을 수 있는 것과 Rapfi가 스스로 해당 선택을 하는 것은 다릅니다. 고급 렌주 개국이나 Caro에 일반 렌주·표준 규칙을 대신 넣어 승리로 집계하지 않습니다. [고급 개국 소스 검토](renju-offer-support.md) · [공식 상대 배포본과 해시](rapfi.md).

**엔진 연구 결과와 성적도 구분합니다.** 예를 들어 더 깊은 탐색은 [과거 4개 위치](deeper-threats.md)에서 직접 패배로 이어지는 선택을 줄였지만, 별도 합성 자료 17개를 보면 구·신 버전의 착수는 같았습니다. [전체 판 평가함수 후보](../analysis/standard_positional.md) 역시 6개 독립 위치에서 새 이점을 보이지 않아 채택하지 않았습니다. **테스트 통과율이나 국면별 개선을 실전 승률이라고 부르지 않습니다.**

### 후보끼리 둔 8판은 Rapfi 전적이 아닙니다

공격 탐색을 넣은 후보와 최초 후보를 처음 보는 4개 오프닝에서 흑백을 바꿔 200ms씩 대조했습니다. 8판 모두 정상적으로 끝났고 **4승 4패**였습니다. 흑이 전승해 네 쌍 모두 1:1이었으며, 미리 명시한 “6점 이상 및 세 쌍 이상 승리” 조건을 통과하지 못했습니다. 두 후보가 똑같이 강하다는 통계적 결론도 아닙니다. [기보와 무결성 영수증](../benchmarks/ladder-own-vcf-vs-m1-standard-200ms/receipt.json) · [대조 방법](development-ladder.md).

**기보에서 무엇을 고칠 수 있나:** [일반 렌주 두 판의 초기 강제패와 아직 미확정인 대안](../analysis/renju_placement_loss.md) · [표준 네 국면의 20초 단일 착수와 이미 늦은 49수](../analysis/standard_historical_20s.md). 둘 다 새 대국 결과가 아닙니다.

별도의 [정적 정책 후보 대조](policy-only-development-screen.md)는 후보 흑 1승 후, 2번째 판에서 사전 조건과 다른 탐색 기록이 확인돼 중단했습니다. 실제 기보 13수 뒤의 응답은 채택하지 않았고 흑백 한 쌍도 완주하지 못했습니다. 이 결과 역시 Rapfi 성적이나 기력 향상의 근거가 아닙니다.

**Swap2 색 선택:** [동일한 5수 판면에서 같은 색을 고르도록 보정](../analysis/swap2-consistency/README.md)했습니다. 3수의 색 결정·일반 착수 정책은 그대로이며, 색 선택이 일관된 결과를 내는 것과 유리한 색을 선택하는 것은 다릅니다. 이 보정으로 새 대국을 올리거나 이전 성적을 바꾸지 않았습니다.
