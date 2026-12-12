# Gomoku · Rapfi 개량판

이 브랜치는 자체 엔진이 아닌 [Rapfi](https://github.com/dotb1ue/rapfi) 기반입니다. 2026-12-12에 확인한 개발판의 [수정 전 소스](https://github.com/ezenacademy0/gomoku/commit/8169a47ff88d04ab969d128e21bc51c7ed7c5ee4)를 기준으로 **Gomoku-Lab 1**을 만들었습니다.

[열 가지 목표별 현황](docs/rule-status.md) · [대국 검증표](docs/scorecard.md) · [변경 사항과 실제 검사](docs/lab1.md) · [규칙별 지원 범위](docs/pro-opening.md) · [빌드와 검증](docs/reproduce.md)

렌주에서 놓쳤던 백의 유일한 승착을 복구하고, Pro·Long Pro의 셋째 수 제한을 두 번째 수부터 읽도록 했습니다. 신경망 계산과 여러 탐색 스레드의 수 선택도 수정했습니다.

[**Lab 2 RC1 시험판**](docs/lab2-rc1.md)은 표준룰의 강제승 증명과 표준·자유룰의 종반 완전 탐색을 합쳤습니다. 실전 승률은 아직 검증되지 않았습니다. [빌드 도구](docs/variants.md)에서 `--variant lab2-rc1`을 선택하세요. 별도 패치를 직접 겹쳐 적용할 필요가 없습니다.

[후속 패치별 검사](docs/experiments.md#세-번째-분리-검사) · [표준룰 D1 단축 진단 등록](analysis/lab2-d1/match-registration.md)

**[표준룰 B 20초 비교](docs/standard-b.md): 4승 3패 3무, 무효 0판.** 개량판이 흑일 때 2승 2패 1무, 백일 때 2승 1패 2무입니다. 10판 중 9승 기준에는 미달했습니다. [별도 단축 진단 1승 1패 6무와 흑이 모두 이긴 예비 세트 A 5승 5패](docs/lab1-matches.md)는 합치지 않습니다.

**[자유룰 F1 20초 비교](docs/freestyle-f1-results.md): 3승 3패 4무, 무효 0판.** 개량판 흑 1승 2패 2무, 백 2승 1패 2무입니다. 무승부를 승리로 세지 않으며 기준에 미달했습니다.

| 비교 기준 | 버전 | 식별자 |
|---|---|---|
| 동일 소스 A/B 대조군 | 개발판 0.44.01 | [1387d113](https://github.com/dotb1ue/rapfi/commit/1387d11312190ec66665d361ff07a7c70221b78a) |
| 별도 정식 릴리스 | 0.43.01 | [250615](https://github.com/dotb1ue/rapfi/releases/tag/250615) |
| 평가 모델·설정 | 개발판이 가리키는 Networks | [7eeb19b5](https://github.com/dotb1ue/rapfi-networks/tree/7eeb19b55219a48138756293f92211a1539bab4d) |

- `Rapfi/` 전체 원본의 Git 트리: `5a506c21eda356315d2cfb650db0332dcc760b2f` (225개 파일). 새 브랜치에만 가져왔으며 공식 저장소는 건드리지 않습니다.
- 원본의 CMake 빌드와 기본 대국 프로토콜을 유지합니다. 별도 [Networks](https://github.com/dotb1ue/rapfi-networks/tree/7eeb19b55219a48138756293f92211a1539bab4d) 자료가 필요합니다. 같은 이름의 보조 평가 모델도 정식판과 개발판이 다르므로 섞지 마세요.
- 원본과 동일한 평가 파일·컴파일 조건·스레드·제한시간을 사용하고, 같은 시작 국면의 흑백을 맞바꿉니다. 표준룰 예비 세트 A의 [5개 시작 국면](openings/standard-holdout.json) 파일 해시는 `22dd1c8f1e4968742d5a78c68df3decdc4ea0be8ae92b2c47a61c7064d68d582`입니다. B·F1은 사전 등록한 국면으로 따로 비교합니다.
- [AGENTS.md](AGENTS.md) 기준은 착수당 20초 안에 규칙별 흑 5판·백 5판을 마치고 9승 이상입니다. 무승부나 중단은 승리가 아닙니다. 이 기준은 기력이 수학적으로 열 배라는 뜻이 아닙니다.

이 프로젝트는 Rapfi 개발진의 공식 배포본이 아닙니다. [원저자와 기여자](AUTHORS) · [GNU GPL v3](Copying.txt). 원본에 포함된 개별 제3자 라이브러리의 고지와 라이선스를 유지합니다. 별도로 받는 가중치는 [Networks 저장소의 이용 조건](https://github.com/dotb1ue/rapfi-networks/blob/7eeb19b55219a48138756293f92211a1539bab4d/README.md)을 참조하세요.

## 재현

[빌드와 검증](docs/reproduce.md) · [대국기 사용법](docs/rapfi-match.md) · [자가 대국 4판의 공개 기보](benchmarks/selfplay-500-2t)

Linux와 Python 3.11 이상에서 `python3 -B tools/verify_rapfi.py benchmarks/selfplay-500-2t`로 동봉된 기록을 대조할 수 있습니다. 외부에서 고정한 해시까지 확인하려면 위 검증 문서의 전체 명령을 사용하세요. **이 4판은 수정 전 같은 엔진끼리의 진단**이며 개량판 승패나 정식 점수가 아닙니다.

[표준룰 A 사전 고정 및 흑 편향 주의](docs/standard-a.md) · [기보 독립 검증](docs/audit-and-openings.md) · [공식 배포판과 비교할 때](docs/rapfi-release-diagnostic.md)

[표준룰 B 기보·조건·국면 선별](docs/standard-b.md) · [Lab 1 이후의 분리 실험](docs/experiments.md) · [자유룰 F1 사전 규약](analysis/freestyle-f1/protocol.md)

[공식 250615 상대 단축 진단](docs/rapfi-release-diagnostic.md)은 3승 0패 5무였습니다. 버전·컴파일러·고전 평가 파일이 달라 개량 자체의 효과로 판단하지 않습니다. [자유룰 F1 선별 결과와 사전 조건](docs/freestyle-f1.md)도 공개합니다.

[빈 판 단축 진단](docs/empty-diagnostics.md)은 0.5초 제한으로 Pro 1승 1패, Long Pro 1승 1패, Swap2 0승 2패였습니다. 첫 두 비교는 원본에 외부 개국 제약을 적용했고, Swap2는 후보의 제안 패치를 켰습니다.

[렌주 개국 교섭 4종](docs/renju-negotiation.md)은 좌석을 바꿔 8건 모두 흑 7수까지 확인했습니다. [개국에서 종국까지의 별도 진단](docs/renju-bridge.md)과 구분합니다.

[일반 렌주 R1 선별 전 등록](analysis/renju-r1/README.md) · [착수 대국 방법](docs/renju-moves.md) · [세 가지 판정 대조](docs/ordinary-renju-audit.md). 개국 교섭·패스가 없는 착수 비교로 한정합니다.

[종반 완전 탐색 실험](docs/tail-oracle.md)은 남은 칸이 14개 이하인 표준·자유룰을 다룹니다. 공개 기보의 무승부 종반에서 응답이 빨라졌지만, 수의 우열이나 승률 향상이 확인된 것은 아닙니다.

[개국 교섭부터 종국까지 진행한 단축 대국](docs/renju-bridge.md#별도-단축-대국-결과)은 클래식 RIF·Yamaguchi·Soosõrv-8에서 각각 1승 1패, Taraguchi-10에서 1무 1패였습니다. 양쪽에 같은 외부 개국 어댑터를 붙였고 6수까지 서로 다른 수순은 두 가지뿐입니다.

[표준룰 강제승 증명](docs/standard-proof.md)은 한 국면의 백 승착을 3초 제한에서 여덟 방향 모두 찾았습니다. 짧은 제한에서 퇴행한 방향도 있어 선택 패치로 남겼습니다. [Caro 엔진 실험](docs/caro-root.md)은 13개 국면 중 4개 착수를 교정했지만 깊은 탐색은 여전히 표준룰입니다.

[일반 렌주 R1 매치 조건](analysis/renju-r1/match-registration.md)은 수정 전 엔진으로 608개를 검사하고 5개를 선별한 뒤 고정했습니다. [국면 선별과 모델 확인](analysis/renju-r1/audit.md)은 개량판 상대 승패가 아닙니다.

[규칙별 추가 실험](docs/experiments.md#선택적으로-검증한-규칙별-실험): [Caro 연속 사 검증](docs/caro-proof.md)은 22개 중 4개 국면에서 강제승을 확인했습니다. [합성 종반 C1](analysis/tail-challenge/c1/README.md)은 양쪽 모두 24개 정답, Swap2 응답 실험은 64개 모두 선택이 같았습니다. 셋 다 실전 승률은 아닙니다.
