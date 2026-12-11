# 오목 엔진 인계: 실행 방법과 남은 목표

**검증된 출고 엔진은 있으나, 지정한 10개 규칙 중 20초·흑백 각 5판·9승 이상을 입증한 규칙은 0개입니다.** [규칙별 실전 전적](rule-scorecard.md)은 판을 실제로 끝낸 경우와 준비·통신 중단을 구분합니다. 엔진은 네이티브 C++17이고 Rapfi의 실행 파일이나 신경망 없이 작동합니다.

| 하고 싶은 일 | 시작점 |
|---|---|
| Linux에서 빌드하고 착수 받기 | 저장소 루트에서 `make -j`. [프로토콜 입력 예시](../README.md#빌드-및-실행) |
| Windows에서 소스 빌드 | [MSVC/PowerShell 안내](windows-engine.md). Windows 실기 검증이나 검증된 Windows 바이너리 제공은 아님 |
| Rapfi 없이 전적 검사 | `python3 -B tools/verify_scorecard.py`. 종료 코드 0은 기보 검증 성공이지 승률 목표 달성이 아님 |
| 렌주 고급 개국을 빈 판부터 확인 | [통합 실행 안내](renju-opening-cli.md). 후보 측 정책의 동작이며 공식 Rapfi 대회 성적이 아님 |

### 무엇이 남았나

1. **기력.** [초기 20초 표준 대국](../benchmarks/standard-20s-interrupted.md)은 8전 8패입니다. 실전에서 져 놓고 마지막 수만 바꾸는 것으로 해결되지 않는 [초기 강제패](../analysis/standard_vcf.md)가 있습니다. 더 깊게 읽는 설정과 [별도 트리 탐색 시제품](../analysis/puct-decision-holdout/README.md)은 일부 국면에서 작동했지만, 공개한 비교에서 Rapfi 상대 승률이 오른 것은 아닙니다.
2. **실제 측정.** 현재 출고 후보의 [2.5초 시험](../benchmarks/standard-deep-08b0e60f-2500ms/README.md)은 흑 한 수 접수 후 멈췄고, [별도의 2.3초 지시/3초 하드 시험](../benchmarks/standard-deep-08b0e60f-margin-3000-2300/README.md)은 첫 판의 설정 중에 멈췄습니다. 둘 모두 미채점으로 닫았습니다. 다음 성능 시험은 실전 프로세스의 설정을 딱 한 번 적용하는 방식과 비경기 검증을 분리하는 편이 낫습니다. 이는 향후 설계 제안이지, 두 사건의 원인을 입증한 것이 아닙니다.
3. **상대의 규칙 지원.** [공식 안정판 250615](https://github.com/dotb1ue/rapfi/releases/tag/250615)는 Taraguchi-10·Soosõrv-8·Yamaguchi·국제 RIF 개국 협상 및 Caro를 자체 수행하지 않습니다. 후보 엔진·심판만 보강해도 이 제약은 사라지지 않습니다. [외부 정책으로 치른 Classic RIF](../analysis/rif-full/README.md) 결과는 별도 진단으로만 공개합니다.

새 후보가 생기면 먼저 **처음 보는 오프닝을 흑백 반전한 대조**로 비용 대비 실전 이점을 확인하세요. 목표 검증에는 최신 상대 버전·규칙·실제 배정 자원·시간·양색을 별도로 고정해야 하며, 이미 닫은 경기나 다른 시간 설정의 기록을 합치지 않습니다.

### 새로 확인한 개선과 한계

[공개 CC0 자유룰 기보](../analysis/freestyle-human-prior/independent/README.md)에서 실제 사람의 다음 수를 후보 순위 1위로 맞힌 게임별 평균은 학습하지 않은 11월 104판에서 39.0%에서 43.2%로 올랐습니다. 비교 대상은 **기존 엔진의 수 정렬 단계**이지, 끝까지 탐색한 엔진의 착수나 Rapfi와의 승률이 아닙니다. 출고 엔진과 공식 성적표는 이 결과로 바꾸지 않았습니다.

[실제 엔진에 넣어 본 별도 시험](../analysis/freestyle-human-engine-gate/README.md)에서는 기존 엔진과 시제품이 같은 흑 승착, 같은 미판정 백 방어를 골랐습니다. 별도의 장목 즉시승도 같았습니다. 해당 두 전략 국면에서는 기존 전술 검사를 통과한 후보가 이미 보호되는 수들이어서 학습 순위가 새 수를 올리지는 못했습니다. 따라서 **예측기는 연구 결과로만 제공하고 기본 엔진은 그대로 둡니다.**

[소스·재현 방법(기본 빌드와 분리)](../analysis/freestyle-human-root/REPLAY.md) · [수순 신뢰 및 복구 확인](../analysis/freestyle-human-wire-v1/README.md).
