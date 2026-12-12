# Cert-1: 표준룰에서 느린 강제승을 증명하는 실험

**현재 기본 엔진에 넣지 않은 선택형 패치입니다.** [5번 대국](standard-quiet-threat.md)의
흑 71수 D12 뒤, 백 I10을 두면 백이 자신의 첫 수를 포함해 29수 이내에
이길 수 있습니다. [기존 독립 검사기](../tests/verify_standard_line.cpp)는
이 한 국면의 증명 수순을 알고 검사합니다. 이번 [엔진 실험](../patches/standard-proof.patch)은
좌표나 기보를 제공받지 않고 같은 수와 상한을 찾아냈습니다. 최단 수순,
다른 백 수의 실패, 다른 국면의 기력 향상을 증명한 것은 아닙니다.

## 같은 시간에 무엇이 달라졌나

15×15 표준룰, 같은 한 국면의 회전·반사 8가지, 매번 새 프로세스,
한 스레드, 일반 강도 100, 동일 가중치, 해시 131072 KiB, 최대 깊이 39입니다.
각 방향에서 실행 순서를 교차했습니다. 아래 시간은 엔진의 `TIMEOUT_TURN`입니다.

| 시간 | Lab 1이 I10을 선택 | Cert-1이 I10을 선택 | 그중 Cert-1 증명 성공 |
| --- | ---: | ---: | ---: |
| 350ms | 4/8 | 6/8 | 4/8 |
| 3000ms | 4/8 | 8/8 | 8/8 |

[각 방향의 실제 선택](../analysis/standard-proof-ab.json)을 보면 **350ms의 원래
방향은 오히려 나빠졌습니다.** Lab 1은 I10, 실험본은 증명에 쓸 시간을 넘겨 일반
탐색으로 돌아간 뒤 D11을 택했습니다. D11이 반드시 지는 수라는 뜻도 아닙니다.
같은 보드를 보고 개발한 뒤 같은 보드에서 측정했습니다. **여덟 판의 대국이나
독립적인 여덟 문제로 집계하지 않습니다.** 제한시간에 따라 결과도 달라질 수
있습니다.

별도 [증명 회귀 검사](../analysis/standard-proof-results.json)의 3초 설정에서
8방향 모두 29수 이내의 증명을 찾았습니다. 탐색 시작 후 19~39ms,
재귀 호출 12,167~15,433회였습니다. 호출 횟수는 알파베타 노드 수나
검사한 모든 착수의 수와 다릅니다. 게임 73수 제한, 노드 3,000개 제한,
깊이 6, 자유룰, I10 금지 다섯 조건에서는 이 증명을 내놓지 않았고 착수가
Lab 1과 같았습니다. [렌주 회귀](../analysis/standard-proof-renju.json)도
기존 두 수순 × 여덟 방향 모두 통과했습니다.

## 어떤 결론만 허용하나

- **후보는 좁게, 수비는 빠짐없이.** 30수 이후의 15×15 일반 표준룰에서,
  바로 활삼을 만들지는 않지만 다음 사삼과 그 뒤의 복수 위협을 준비하는
  공격을 고릅니다. Rapfi의 패턴 정보는 후보를 찾을 때만 씁니다. 가장
  좋은 공격을 놓칠 수 있으므로 증명 실패는 항상 **미확인**입니다.
- **즉시 이기는 점부터 검사합니다.** 현재 오목이 있거나 어느 쪽이든
  당장 이길 수 있으면 전용 절차를 건너뜁니다. 이후에는 둔 돌을 포함하는
  가로·세로·두 대각선에서 빈칸을 채웠을 때 **정확히 다섯**이 되는지
  확인합니다. 여섯 이상은 인정하지 않습니다. 단일 위협은 강제 방어,
  서로 다른 두 승리점은 한 번에 막을 수 없는 승리입니다. 수비측의
  즉시 승리가 없다는 전제가 각 단계에서 유지돼야 합니다.
- **강제 방어가 아니라면 모든 빈점을 봅니다.** 3수 또는 5수의 구체적인
  승리 방법을 먼저 구성합니다. 그 방법에 필요한 칸을 건드리지 않고
  당장 사를 만들지도 않는 수비는 같은 방법으로 이길 수 있습니다.
  단, 공격 도중 강제된 수비가 새로 사를 만드는 경우까지 다시 확인합니다.
  원래 수순이 깨지거나 상대가 사를 만들면 그 수비를 따로 읽습니다.
  하나라도 답을 보이지 못하면 그 공격의 증명은 실패합니다.
- **메모와 시간.** 원래 보드에 새로 놓인 양쪽 돌을 모두 비트로 기록하고
  수비 차례의 성공만 저장합니다. 해시 일치만으로 재사용하지 않습니다.
  최대 8,192개 저장, 65,536회 재귀 호출, 39수와 남은 수·깊이 중 최솟값을
  적용합니다. 루트 증명은 탐색 시작부터 `min(200ms, min(최대시간, 적정시간)/12)`
  이내에서만 시도합니다. 5ms도 없으면 건너뜁니다. 재귀 중 16회마다,
  후보 사이에도 종료를 확인합니다. 중단은 협력 방식이므로 한 번의 내부 처리나
  정리 시간만큼 시계를 넘길 수 있습니다. 외부 대국기의 여유 시간을 남겨야 합니다.
- 데이터베이스, 다중 PV, 약화 강도, 선행 착수 제한, 패스, 별도 개국, 노드
  제한, 무제한 분석, 상대 시간 탐색 등에는 적용하지 않습니다. 성공한 때만
  루트 착수와 승리 상한을 돌려주며 TT에는 증명을 기록하지 않습니다.
  실패하면 원래 탐색을 계속하지만 이미 쓴 시간은 돌아오지 않습니다.

[기하 검사](../analysis/standard-proof-geometry.txt)는 5칸 창을 열거하는
다른 방식과 552,392회 비교했습니다. 한 방향 10칸의 모든 세 가지 상태 조합,
양쪽 색, 네 방향에 더해 가장자리·교차점의 난수 표본도 넣었습니다.
일반 빌드와 ASan/UBSan 빌드에서 각각 통과했습니다. 이는 기하 계산 검사로,
전체 엔진이나 모든 강제승에 대한 형식 검증은 아닙니다.

## 수비용 질의 계약

`Search::AB::StandardProof::prove_after(SearchThread &th, Pos candidate, Pos &reply, Time absoluteCapMs)`

현재 스레드의 루트 보드에서, 탐색 시작 전 또는 한 반복이 완전히 끝난 뒤
종료 신호 전 호출합니다. `absoluteCapMs`는 **탐색 시작부터의 경과 밀리초**
기준 마감입니다. 호출마다 예산을 갱신하지 말고 여러 질의가 같은 마감을
공유하게 하세요. `ScopedMove<STANDARD>`로 후보를 잠시 두고 상대의 모든
빈점을 순회합니다. 상대 공격 후보를 거를 때 이번 루트의 `rootMoves`를
참조하지 않습니다.

양수이면 **후보와 상대 응수까지 포함**한 패배 상한이며 `reply`에 상대
첫 응수를 씁니다. 0이면 시간 초과·대상 외·미증명을 구분하지 않으며
`reply`도 그대로 둡니다. 0을 근거로 안전하다고 판단하지 마세요. 후보
한 수만큼 깊이를 먼저 빼고, 평가기 업데이트 없는 임시 착수를 모두
되돌립니다. 이 패치는 수비 질의 기능을 제공하지만 실제로 어느 수를 거를지는
결정하지 않습니다.

[검사 전용 빌드 결과](../analysis/standard-query-audit.json): 70수까지 둔
보드에서 첫 깊이 탐색을 마친 뒤, 각 방향의 155개 빈점을 모두 질의했습니다.
각 방향에서 102개에 증명을 얻고 나머지 53개는 미확인이었습니다. 흑 D12는
8방향 모두 백 I10으로 **두 수 포함 30수 이내**였습니다. 155개를 모두
질의하면 방향당 약 2.1~4.2초가 걸려 실전에서는 후보를 좁혀야 합니다.
일반 질의 1,240회와 만료 마감 질의 1,240회 후 보드·키·기보·후보·패턴,
루트 수순과 평가값, 노드 수 등 검사한 상태가 모두 같았습니다. 102개 각각을
별도의 외부 검사기로 검증한 것은 아닙니다.

## 재현

기준은 순정 Rapfi가 아니라 [Lab 1 빌드](../analysis/build-lab1.json)의
`Rapfi/` 트리 `4fa323e8b9d04193f994b6a90325d7d33fee9462`입니다.
원본과 구별하려면 `ABOUT`에서 `Gomoku-Lab 1 Cert-1`을 확인하세요.
모든 C++ 번역 단위에 `-DRAPFI_DISABLE_STANDARD_PROOF`를 주면 증명 호출이
빠지고 [식별 문자열도 바뀝니다](../analysis/standard-proof-disabled.json).

이 측정은 GCC 14.2, AVX-512 VNNI로 만든 Lab 1의 변경 없는 오브젝트를
재사용하고 두 번역 단위만 같은 설정으로 다시 컴파일했습니다. 생산용 진단
바이너리 SHA-256은 `47d8ef15ef1a0829332dbc5df308a31eec03a0e9373c29c6e2cd4b59645244c1`입니다.
아래는 분리한 디렉터리에 전체 빌드를 만드는 방법입니다. CPU가 해당 명령을
지원해야 하며, 다른 빌드 경로나 컴파일러에서는 바이너리 해시와 시간이
달라질 수 있습니다. 설정은 [가중치 준비 안내](reproduce.md)에 따라
`message_mode = "normal"`, 좌표 변환 없음으로 준비합니다.

```sh
CONFIG=/absolute/path/to/runtime/config.toml
TMP=$(mktemp -d)
cp -R Rapfi "$TMP/Rapfi"
python3 -B tools/build_rapfi.py --source "$TMP" --output "$TMP/base" --isa avx512vnni
git -C "$TMP" apply --check "$PWD/patches/standard-proof.patch"
git -C "$TMP" apply "$PWD/patches/standard-proof.patch"
python3 -B tools/build_rapfi.py --source "$TMP" --output "$TMP/cert" --isa avx512vnni
c++ -std=c++17 -O2 -I"$TMP/Rapfi/search/ab" tests/verify_standard_geometry.cpp -o "$TMP/geometry"
"$TMP/geometry"
c++ -std=c++17 -O3 tests/verify_standard_line.cpp -o "$TMP/line"
"$TMP/line"
python3 -B tests/verify_standard_proof.py --baseline "$TMP/base/pbrain-rapfi" \
  --engine "$TMP/cert/pbrain-rapfi" --config "$CONFIG"
python3 -B tests/verify_standard_proof_ab.py --baseline "$TMP/base/pbrain-rapfi" \
  --engine "$TMP/cert/pbrain-rapfi" --config "$CONFIG"
python3 -B tools/verify_renju_endpoint.py --candidate "$TMP/cert/pbrain-rapfi" --config "$CONFIG"
```

다음은 **검사용으로만** 별도 복사본에 훅을 넣는 방법입니다. 첫 반복 뒤
멈추는 빌드이므로 대국에 쓰면 안 됩니다. 아래 공개용 질의 드라이버는
검사 당시 사용한 로컬 경로 대신 인수로 빌드와 설정을 받도록 정리했습니다.

```sh
mkdir "$TMP/instrumented"
cp -R "$TMP/Rapfi" "$TMP/instrumented/Rapfi"
python3 -B - "$TMP/instrumented/Rapfi/search/ab/search.cpp" <<'PY'
from pathlib import Path
import sys
s = Path(sys.argv[1])
body = s.read_text()
mark = '            sd.completedDepth = sd.rootDepth;'
assert body.count(mark) == 1
s.write_text(body.replace(mark, mark + '\n' + Path('tests/standard_query_audit.inc').read_text()))
PY
python3 -B tools/build_rapfi.py --source "$TMP/instrumented" --output "$TMP/audit" --isa avx512vnni
python3 -B tests/verify_standard_query.py --engine "$TMP/audit/pbrain-rapfi" --config "$CONFIG"
```

## 상대 수를 증명한 뒤 내 선택을 바꿀 수 있을까

별도 [Shield 통합 실험 패치](../patches/standard-shield.patch)는 Cert-1 전체와 수비 검사를 합쳤습니다. 기본 **Lab 1에 이 통합 패치만** 적용합니다. Cert-1과 겹쳐서 적용하지 마세요. 실전에는 채택하지 않았습니다.

주 스레드가 완전히 끝낸 깊이 8 이상의 예상 수순 중 첫 수가 다른 것들을 기록합니다. 깊이 12부터 최대 다섯 개의 첫 수를 확인합니다. 지정된 총 검사 예산은 200ms와 최적·최대 시간 중 작은 값의 1/12 중 더 짧은 쪽입니다. 시간 확인은 중간 점검 방식입니다. 확정한 패배 증거가 **실제로 반환할 첫 수**에 있고, 별도로 완료한 다른 후보가 있을 때만 그 후보로 교체합니다. 교체 후보가 안전하다고 가정할 수는 없습니다. 부가 검사 때문에 일반 탐색에 쓸 시간도 줄어듭니다.

[별도 원시 기록](../analysis/standard-shield.jsonl)과 [48회 응답 재검사](../analysis/standard-shield-audit.json)에는 흑 71수 직전과 백 72수 직전을 각각 여덟 방향에서 세 빌드로 검사한 내용이 있습니다. 1스레드, 매회 새 프로세스, 엔진 350ms 및 통신 포함 500ms 상한입니다.

- 흑 D12 선택: Lab 1·Cert-1·Shield 모두 0/8. 따라서 실제 수비 교체는 **0회**였습니다.
- 백 I10 선택: Lab 1은 4/8, Cert-1·Shield는 각각 6/8. 두 실험본의 공격 증명 메시지는 각각 4건입니다.
- 검사 전용 호출이 성공해도 실제 탐색에서 교체가 필요할 만큼 같은 수를 고른다는 보장은 없습니다. 이 기록에서는 **수비 보완 효과가 확인되지 않았습니다**. 흑에게 안전한 수나 백에게 새로운 승리를 보장했다는 뜻도 아닙니다.

```sh
git worktree add --detach ../rapfi-shield 4822c4812faaa5c6cfda48d677b050ef4db592d5
git -C ../rapfi-shield apply "$PWD/patches/standard-shield.patch"
python3 -B tools/build_rapfi.py --source ../rapfi-shield --output build/shield --isa avx512vnni
mkdir -p ../rapfi-shield/tests
cp tests/standard_backup.cpp ../rapfi-shield/tests/
g++-14 -std=gnu++17 -O2 ../rapfi-shield/tests/standard_backup.cpp -o build/test-backup
build/test-backup
python3 -B tools/verify_standard_shield.py analysis/standard-shield.jsonl \
  --sha256 2b644f371e99088bde9ca7e9b83384dab67a90f94fa2feccc40580571f25053f
```

새 실행은 [측정 도구](../tools/inspect_standard_shield.py)의 `--lab1`, `--cert`, `--shield`에 각각 별도 실행 파일을 지정하고 `--runtime runtime --output fresh-shield.jsonl`을 붙여 한 CPU에서 실행합니다. [Shield 빌드 명세](../analysis/build-standard-shield.json)와 같이 Lab 1에서 변경된 두 소스 파일만 다시 컴파일해 연결했습니다. 기록 검증은 방향 역변환·응답 한도·실행 파일 식별·검사 횟수를 대조합니다. 엔진 증명 자체를 재구성하지는 않습니다.
