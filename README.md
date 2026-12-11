# Gomoku engine

오목 대회용 C++17 엔진과 독립 Python 대국 심판입니다. **Rapfi에 대한 90% 승률을 달성했다는 주장이 아닙니다.** 목표는 각 규칙별 실전 10판(흑 5·백 5), 착수당 20초, 9승 이상입니다. 무승부는 승리가 아닙니다.

**현재 정식 목표를 통과한 규칙은 0개입니다.** 초기 표준 엔진은 20초 대국에서 완료된 8판 모두 졌고, 새 버전의 9승은 확인되지 않았습니다.

[실행 방법과 남은 목표 한눈에 보기](docs/engine-status.md) · [규칙별 현재 성적과 미검증 항목](docs/rule-scorecard.md) · [한 명령으로 기보 검증하기](docs/offline-scorecard.md) · [렌주 4종 오프닝을 빈 판에서 실행하기](docs/renju-opening-cli.md)

```sh
python3 -B tools/verify_scorecard.py   # 엔진 실행·파일 수정·네트워크 없음
```

## 빌드 및 실행

아래 Linux 빌드 예시는 GNU Make와 C++17 컴파일러를 사용합니다. Windows 사용자는 [소스에서 실행 파일을 만드는 방법](docs/windows-engine.md)을 보세요. Windows 자체에서 실행한 결과는 아직 확인하지 않았습니다. 일반 대국 심판은 POSIX와 Python 3.9+를 사용합니다. 전체 테스트(중단 복구 포함)는 Linux와 Python 3.11+로 실행하세요.

```sh
make -j
make test
printf 'START 15\nINFO rule 1\nINFO timeout_turn 20000\nBEGIN\nEND\n' | ./build/pbrain-gomoku
```

첫 응답은 `OK`, 다음 줄은 0부터 시작하는 `x,y` 착수입니다. 일반 GUI가 아니라 표준 입출력을 쓰는 pbrain 엔진입니다.

## 무엇이 구현됐나요?

- **탐색:** 4방향 위협 패턴으로 후보 정렬, 즉승·필수 방어, 선택적 반복 깊이 알파베타 탐색, 전이표, 시간 예산. 독립 개발한 베이스라인이며 전폭 탐색이나 완전해법이 아닙니다. Rapfi 코드·가중치를 후보 엔진에 포함하지 않습니다.
- **착수 규칙:** 자유(5개 이상), 표준(정확히 5개), 렌주(흑 금수 포함), Gomocup 표준 Caro(정확히 5개, 양끝이 상대 돌이면 제외). 렌주 규칙 코드는 재귀적으로 불법 연장을 거르지만 공식 인증을 받은 심판은 아닙니다.
- **통신:** `START`, `RESTART`, `BEGIN`, `TURN`, `BOARD`, `INFO`, `ABOUT`, `END`. `INFO rule` 0/1/4/9를 구분합니다. `SWAP2BOARD` 결정 인터페이스 지원과 양쪽의 개국 절차 전체가 검증된 대국 성적은 별개입니다.
- **심판:** 상대 프로세스를 실제로 실행하고, 응답의 경과 시간·착수 순서·완성된 기보를 기록합니다. 기본 심판은 자유·표준·렌주·표준 Swap2를 지원하며, Pro·Long Pro에는 [전용 대국 심판](docs/pro-match.md)이 있습니다. 두 모드에서 실제 첫 세 수를 검증했습니다. 초기 프로토콜 시험은 넷째 수에서 멈췄고, [새 대국기에서 두 변형 각각 흑백 1판씩 완주](docs/pro-game-v2.md)했습니다. 네 판 모두 후보 패배입니다. 지원하지 않는 룰, 프로토콜 오류 또는 미완료 대국을 승리로 기록하지 않습니다. `run --help`에서 현재 허용된 룰을 확인하세요.

## 20초 표준 대국에서 더 깊게 탐색하려면

15×15 일반 표준 규칙에서는 `INFO deep_search 1`로 장시간 착수의 깊이 상한을 10에서 16으로 높일 수 있습니다(기본값 꺼짐). `YXSEARCHPROFILE`로 현재 규칙·시간에서 적용되는 상한을 확인하세요. 20초 표준 국면 네 곳에서는 12~15수 깊이까지 탐색했지만 **고른 수는 네 곳 모두 같았습니다**. 더 깊게 읽었다는 결과이지 승률이 올랐다는 뜻은 아닙니다. [사용법과 제한](docs/deep-search.md) · [기보별 소요 시간](analysis/depth-profile/depth-cap.md).

## 실제 대국

[Rapfi 설치·고정 버전·SHA256·NNUE 확인](docs/rapfi.md). 두 경로를 실제 설치 경로로 바꾸세요. 다른 룰이나 다른 테스트 예산의 결과를 합산하지 마세요.

```sh
RF_DIR=/absolute/path/to/extracted/rapfi
RF_BIN="$RF_DIR/pbrain-rapfi-linux-clang-avx512vnni"   # CPU 호환 바이너리로 교체 가능
mkdir -p match-runs
python3 tools/match.py run --candidate ./build/pbrain-gomoku \
  --opponent "$RF_BIN" --opponent-cwd "$RF_DIR" \
  --opponent-info 'strength 100' --opponent-info 'pondering 0' \
  --opponent-info 'thread_num 1' --opponent-hashclear --rule standard --games 10 --turn-ms 20000 \
  --out match-runs/standard.jsonl
python3 tools/match.py audit match-runs/standard.jsonl
```

위 설정은 **단일 스레드 재현 예시**입니다. 최고 강도 주장은 스킬 값만이 아니라 하드웨어, 스레드·메모리 상한, 가중치, 고정된 양색 오프닝, 시간 조건까지 공개해야 합니다. 최종 9승/10판 판정은 이 기보를 재검증한 뒤 내려야 합니다.

일부 항목은 착수 규칙이 아니라 제안·선택·색 교환까지 포함하는 개국 절차입니다. 양 엔진이 실제 선택을 하지 않은 초기 배치에서 시작한 대국을 Taraguchi‑10, Soosõrv‑8, Yamaguchi, RIF 등 공식 개국 대국으로 대신하지 않습니다. Pro와 Long Pro 및 여러 Caro 변형도 구분합니다. [상대 엔진의 규칙별 범위](docs/rapfi.md#native-support-is-not-referee-support).

**새 20초 심화 프로필은 공유 CPU 3개에서 설정을 확인했지만, 이 점검으로 치른 정식 대국은 0판입니다.** 처음에는 Rapfi의 유휴 OS 작업 수를 잘못 가정해 중단했습니다. [별도 설정 검사](analysis/formal-setup-v2/README.md)에서는 후보의 심화 설정, 상대의 표준 가중치 로딩, 스레드 요청을 바꿨을 때 실제 작업 교체를 확인했습니다. [처음 중단된 기록](analysis/formal-preflight/README.md) · [최고 설정이라고 단정하지 않는 이유](docs/rapfi-thread-evidence.md)

[실제 진단 대국 기보](benchmarks/README.md) · [오프닝 규칙 및 지원 범위](docs/openings.md) · [대국 심판과 감사](docs/match-harness.md)

RIF·Yamaguchi·Soosõrv-8·Taraguchi-10의 개국 선택과 Pro/Long Pro 착수는 별도 심판으로 검증할 수 있습니다. 이 심판들이 stock Rapfi를 대신해 개국을 결정하지는 않습니다. Pro·Long Pro 전용 심판은 합법적인 후보만 전달하고 실제 착수는 각 엔진이 고릅니다.

[중단된 검증 복구](docs/series-recovery.md) · [검색 변경의 검증 범위](docs/forced-defense-gate.md) · [20초 표준 대국 8판의 독립 전술 분석](analysis/standard_vcf.md)

[방향별 패턴 캐시와 동등성 확인](docs/ray-cache.md) · [고급 렌주 개국의 상대 엔진 지원 한계](docs/renju-offer-support.md)

[더 깊은 전술 탐색의 실제 효과와 한계](docs/deeper-threats.md) · [미리 고정한 합성 국면 17개](analysis/standard_synthetic_holdout.md)

[공격하는 쪽의 강제승 수읽기와 별도 대조 실험](docs/offensive-vcf.md) · [시간초과 대국을 자동 재개하지 않는 복구 절차](docs/series-recovery-v2.md)

[표준 규칙의 선택적 병렬 탐색](docs/root-split.md): Linux에서 15×15 일반 표준, 200ms 이상인 경우에만 `INFO thread_num 2` 또는 `3`을 요청할 수 있습니다. 기본은 1개이고, CPU 제약에 맞춰 줄이며 다른 규칙·개국에는 적용하지 않습니다. 같은 시간에 일부 시험 국면을 더 깊이 탐색했지만 실전 승률 향상을 입증한 것은 아닙니다.
