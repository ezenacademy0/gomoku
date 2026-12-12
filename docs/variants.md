# 개량 실험 하나만 골라 빌드하기

대국 기록의 기본 후보는 **Lab 1**입니다. 실험 패치를 모두 겹쳐 적용한 엔진이 아닙니다. 한 실험만 비교하려면 [빌드 도구](../tools/build_variant.py)를 사용하세요. 현재 체크아웃의 `Rapfi/` 파일은 고치지 않고 임시 복사본에 적용합니다. Linux x86-64, Python 3.11 이상, Git, GCC/G++ 14 기준입니다. 이 과정에서 가중치를 받거나 대국을 실행하지 않습니다.

```sh
# 실행 파일을 만들지 않고 패치와 최종 소스 지문만 확인
python3 -B tools/build_variant.py --variant tail-oracle --check

# 같은 기계에서 기본판과 종반 실험판을 각각 새 폴더에 빌드
python3 -B tools/build_variant.py --variant lab1 --output build/lab1
python3 -B tools/build_variant.py --variant tail-oracle --output build/tail
```

기본값은 AVX2/FMA입니다. 공개 기록에 사용한 ISA는 `--isa avx512vnni`입니다. 해당 CPU 명령 및 BMI2를 모두 지원할 때만 사용하세요. 양쪽에 같은 옵션을 적용합니다. 스레드 수를 정하는 `--jobs`는 컴파일 병렬도이며 대국용 탐색 스레드 수가 아닙니다. [모델 준비·실행 및 공식 원본 빌드](reproduce.md)는 별도입니다.

| 이름 | 확인하려는 변화 | 해석할 때 주의할 점 |
|---|---|---|
| `lab1` | [기본 개량판](lab1.md) | 원본 개발판이 아님 |
| `lab2-rc1` | [표준 사삼 교정·VNNI·Tail-1·Cert-2 통합](lab2-rc1.md) | 선택한 실험의 통합판. 대국 기록의 Lab 1과 구분 |
| `lab2-preview` | [표준 사삼 판정·VNNI 계산](experiments.md) | 후보 비교 중 교체하지 않음 |
| `tail-oracle` | [표준·자유룰 14칸 이하 완전 탐색](tail-oracle.md) | 전체 경기 속도나 기력 배수가 아님 |
| `standard-proof` | [표준룰의 느린 강제승 증명](standard-proof.md) | 증명 실패는 미확인 |
| `standard-shield` | [강제승 증명과 잠정 선택의 패배 검사](standard-proof.md) | 위 패치 포함, 수비 효과 미확인 |
| `caro-root` | [Caro 명령과 착수 직전 교정](caro-root.md) | 전용 명령 필요, 깊은 탐색은 표준룰 |
| `swap2-ranked` | [Swap2 첫 제안 순위](swap2-native.md) | 빌드만으로 켜지지 않음. 문서의 전용 설정 필요 |
| `renju-fallback` | [흑의 금수 재선택 방지](renju-fallback.md) | 합법 수가 남아 있어도 패배를 피하지 못할 수 있음 |
| `standard-proof-v2` | [표준룰 Cert-2](standard-proof-v2.md) | RC1 전용 시간 조건과 다름 |
| `fast-threat` | [7수 이내 승리 증명](fast-threat.md) | 기본 표준룰 전용. 자유룰 포함 비교 빌드는 [별도 절차](fast-threat-reproduce.md) |
| `commit-vote` | [마지막 완료 깊이 투표](commit-vote-results.md) | 일반 빌드. 두 표의 기록을 출력하려면 별도 컴파일 |
| `swap2-reply` | [Swap2 응답 v1](swap2-reply.md) | 응답 실험, 기본값 꺼짐 |
| `swap2-reply-v2` | [Swap2 응답 v2](swap2-reply-v2.md) | 전용 설정 필요. v1과 중첩하지 않음 |
| `caro-proof` | [Caro 연속 사 증명](caro-proof.md) | `caro-root`에 이어 자동 적용 |
| `caro-search` | [독립 Caro 탐색](caro-search.md) | `caro-root`, `caro-proof`에 이어 자동 적용. 전용 명령 필요 |

Caro의 의존 패치 두 종류만 순서를 정해 결합합니다. 예를 들어
`python3 -B tools/build_variant.py --variant caro-search --check`는 각 단계의
소스 트리를 확인하고, 실행 파일을 만들지 않고도 세 단계의 지문을 출력합니다.
다른 변형은 필요한 경우 각각 하나의 패치만 적용합니다.

도구는 수정 전 전체 `Rapfi/`의 Git 트리, 패치 SHA-256, 패치 적용 뒤 Git 트리를 확인합니다. 그래서 소스 안에 생성물이나 임의 수정이 있으면 실패합니다. 사용하던 파일을 지우거나 초기화하지 말고, 그때는 새 체크아웃에서 검사하세요. 실패한 빌드 폴더도 재사용하지 않습니다.

성공한 출력 폴더에는 `pbrain-rapfi`, 빌드 조건을 적은 `build.json`, 선택한 실험과 원본·패치·최종 소스·실행 파일 지문을 적은 `variant.json`이 있습니다. 소스 지문이 일치해도 다른 컴파일러·설정의 실행 파일까지 같다는 뜻은 아닙니다.

전체 16개 항목은 원본 복사·등록한 단계별 패치 적용·트리 대조를 검사했습니다. 이 도구로 [Tail-1을 새로 컴파일](../analysis/variant-tail-build.json)하여 이전 시험 실행 파일과 같은 SHA-256을 얻었고, [실제 프로토콜에서 설정과 모델 읽기](../analysis/variant-tail-probe.json)를 확인했습니다. 모든 항목을 이 도구로 다시 컴파일한 것은 아닙니다. RC1은 같은 빌드 코드로 전체 컴파일한 뒤 이 도구의 패치 적용 결과와 소스 트리가 같음을 확인했습니다.
